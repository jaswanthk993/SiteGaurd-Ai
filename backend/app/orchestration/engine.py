from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
import uuid
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.schemas import (
    CorrectiveActionAgentOutput,
    HazardIntelligenceOutput,
    InspectionAgentOutput,
    RiskAssessmentAgentOutput,
    VerificationAgentOutput,
)
from app.models.governance import AgentExecution
from app.models.operations import EvidenceFile, Hazard, Inspection, InspectionObservation
from app.orchestration.registry import TOOL_REGISTRY
from app.services.audit_service import record_audit_event


def _now() -> datetime:
    return datetime.now(timezone.utc)


class AgentOrchestrator:
    """
    Central multi-agent orchestration engine with persistent execution state,
    idempotency, retry policy, timeout checking, and controlled tool execution.
    """

    def __init__(self) -> None:
        self.registry = TOOL_REGISTRY

    def _run_step(
        self,
        db: Session,
        *,
        workflow_id: str,
        agent_name: str,
        trigger_type: str,
        target_entity_type: str,
        target_entity_id: str,
        input_payload: Dict[str, Any],
        fn: Callable[[AgentExecution], tuple[BaseModel, str]],
        parent_execution_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        max_retries: int = 2,
        timeout_seconds: int = 30,
        simulate_failure: bool = False,
    ) -> AgentExecution:
        if idempotency_key:
            existing = (
                db.query(AgentExecution)
                .filter(AgentExecution.idempotency_key == idempotency_key)
                .first()
            )
            if existing and existing.status in ("completed", "awaiting_human_approval"):
                return existing

        execution = AgentExecution(
            workflow_id=workflow_id,
            idempotency_key=idempotency_key,
            parent_execution_id=parent_execution_id,
            agent_name=agent_name,
            trigger_type=trigger_type,
            target_entity_type=target_entity_type,
            target_entity_id=target_entity_id,
            status="running",
            max_retries=max_retries,
            timeout_seconds=timeout_seconds,
            input_payload_json=input_payload,
            started_at=_now(),
        )
        db.add(execution)
        db.flush()

        attempts = 0
        last_error: Optional[str] = None
        while attempts <= max_retries:
            try:
                if simulate_failure and attempts == 0:
                    raise RuntimeError("Simulated transient agent tool error for recovery validation")
                output_model, final_status = fn(execution)
                elapsed = (_now() - execution.started_at).total_seconds()
                if elapsed > timeout_seconds:
                    raise TimeoutError(f"Agent execution exceeded timeout ({timeout_seconds}s)")
                execution.output_payload_json = output_model.model_dump(mode="json")
                execution.status = final_status
                execution.completed_at = _now()
                execution.retry_count = attempts
                db.flush()
                return execution
            except Exception as exc:
                attempts += 1
                last_error = str(exc)
                execution.retry_count = attempts
                if attempts > max_retries:
                    execution.status = "failed"
                    execution.error_message = last_error
                    execution.completed_at = _now()
                    db.flush()
                    record_audit_event(
                        db,
                        actor_agent_name=agent_name,
                        event_type="agent_execution_failed",
                        entity_type="agent_execution",
                        entity_id=execution.id,
                        action="fail",
                        new_state={"error": last_error, "retries": attempts - 1},
                    )
                    return execution
        return execution

    def run_inspection_pipeline(
        self,
        db: Session,
        *,
        inspection_id: str,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Coordinator workflow: InspectionAgent -> HazardIntelligenceAgent -> RiskAssessmentAgent -> Human Review gate."""
        workflow_id = str(uuid.uuid4())
        insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
        if not insp:
            raise ValueError(f"Inspection {inspection_id} not found")

        coord_exec = AgentExecution(
            workflow_id=workflow_id,
            idempotency_key=idempotency_key,
            agent_name="CoordinatorAgent",
            trigger_type="process_inspection",
            target_entity_type="inspection",
            target_entity_id=inspection_id,
            status="running",
            input_payload_json={"inspection_id": inspection_id},
            started_at=_now(),
        )
        if idempotency_key:
            existing = db.query(AgentExecution).filter(AgentExecution.idempotency_key == idempotency_key).first()
            if existing and existing.status in ("completed", "awaiting_human_approval"):
                return {"workflow_id": existing.workflow_id, "coordinator_execution_id": existing.id, "reused": True, **existing.output_payload_json}

        db.add(coord_exec)
        db.flush()

        # 1. InspectionAgent
        def _insp_step(_ex: AgentExecution):
            ev_count = db.query(EvidenceFile).filter(EvidenceFile.inspection_id == insp.id).count()
            obs_count = db.query(InspectionObservation).filter(InspectionObservation.inspection_id == insp.id).count()
            missing: List[str] = []
            if ev_count == 0 and obs_count == 0 and not insp.summary_notes.strip():
                missing.append("At least one observation note or evidence file is required for hazard intelligence.")
            out = InspectionAgentOutput(
                inspection_id=insp.id,
                reference_code=insp.reference_code,
                evidence_count=ev_count,
                observation_count=obs_count,
                missing_information=missing,
                ready_for_hazard_analysis=len(missing) == 0,
            )
            return out, "completed"

        insp_exec = self._run_step(
            db,
            workflow_id=workflow_id,
            parent_execution_id=coord_exec.id,
            agent_name="InspectionAgent",
            trigger_type="validate_inspection",
            target_entity_type="inspection",
            target_entity_id=insp.id,
            input_payload={"inspection_id": insp.id},
            fn=_insp_step,
        )

        created_hazards: List[str] = []
        risk_ids: List[str] = []

        # 2. HazardIntelligenceAgent
        def _hazard_step(ex: AgentExecution):
            evidences = (
                db.query(EvidenceFile)
                .filter(EvidenceFile.inspection_id == insp.id, EvidenceFile.purpose == "inspection_original")
                .all()
            )
            observations = db.query(InspectionObservation).filter(InspectionObservation.inspection_id == insp.id).all()
            obs_text = " ".join(o.observation_text for o in observations).strip() or insp.summary_notes

            if evidences:
                for ev in evidences:
                    existing_hz = db.query(Hazard).filter(Hazard.primary_evidence_id == ev.id).first()
                    if existing_hz:
                        created_hazards.append(existing_hz.id)
                        continue
                    vis = self.registry.invoke(
                        db,
                        execution_id=ex.id,
                        agent_name="HazardIntelligenceAgent",
                        tool_name="analyze_evidence_vision",
                        raw_input={
                            "evidence_id": ev.id,
                            "observation_text": obs_text,
                            "inspection_type": insp.inspection_type,
                        },
                    )
                    hist = self.registry.invoke(
                        db,
                        execution_id=ex.id,
                        agent_name="HazardIntelligenceAgent",
                        tool_name="analyze_repeat_hazard_history",
                        raw_input={
                            "site_id": insp.site_id,
                            "zone_id": insp.zone_id,
                            "category": vis.hazard_category,
                        },
                    )
                    uncertainty_merged = {
                        **vis.uncertainty_info,
                        "historical_context": hist.model_dump(mode="json"),
                    }
                    created = self.registry.invoke(
                        db,
                        execution_id=ex.id,
                        agent_name="HazardIntelligenceAgent",
                        tool_name="create_hazard_record",
                        raw_input={
                            "inspection_id": insp.id,
                            "site_id": insp.site_id,
                            "zone_id": insp.zone_id,
                            "primary_evidence_id": ev.id,
                            "category": vis.hazard_category,
                            "title": vis.title,
                            "observation_description": vis.observation_description,
                            "finding_stage": vis.finding_stage,
                            "detection_model_name": vis.model_name,
                            "detection_model_version": vis.model_version,
                            "model_confidence": vis.model_confidence,
                            "bounding_box": vis.bounding_box,
                            "image_quality": vis.image_quality,
                            "uncertainty_info": uncertainty_merged,
                            "is_synthetic_demo": insp.is_synthetic_demo,
                        },
                    )
                    created_hazards.append(created.hazard_id)
            elif obs_text.strip():
                # Observation-only fallback hazard
                from app.vision.pipeline import VisionPipeline

                cand = VisionPipeline().analyze_evidence(
                    image_path=None, observation_text=obs_text, inspection_type=insp.inspection_type
                )
                created = self.registry.invoke(
                    db,
                    execution_id=ex.id,
                    agent_name="HazardIntelligenceAgent",
                    tool_name="create_hazard_record",
                    raw_input={
                        "inspection_id": insp.id,
                        "site_id": insp.site_id,
                        "zone_id": insp.zone_id,
                        "primary_evidence_id": None,
                        "category": cand.hazard_category,
                        "title": cand.title,
                        "observation_description": cand.observation_description,
                        "finding_stage": cand.finding_stage,
                        "detection_model_name": cand.model_name,
                        "detection_model_version": cand.model_version,
                        "model_confidence": None,
                        "bounding_box": None,
                        "image_quality": cand.image_quality,
                        "uncertainty_info": cand.uncertainty_info,
                        "is_synthetic_demo": insp.is_synthetic_demo,
                    },
                )
                created_hazards.append(created.hazard_id)

            if created_hazards:
                self.registry.invoke(
                    db,
                    execution_id=ex.id,
                    agent_name="HazardIntelligenceAgent",
                    tool_name="notify_roles",
                    raw_input={
                        "role_names": ["Reviewer", "Safety Manager"],
                        "event_type": "finding_awaiting_review",
                        "title": f"Potential Hazard(s) Awaiting Review ({insp.reference_code})",
                        "message": f"{len(created_hazards)} potential safety finding(s) from inspection {insp.reference_code} require human review.",
                        "entity_type": "inspection",
                        "entity_id": insp.id,
                    },
                )

            out = HazardIntelligenceOutput(
                inspection_id=insp.id,
                hazards_created=created_hazards,
                requires_human_review=True,
                summary=f"Processed inspection {insp.reference_code}; identified {len(created_hazards)} potential concern(s).",
            )
            return out, "awaiting_human_approval" if created_hazards else "completed"

        hz_exec = self._run_step(
            db,
            workflow_id=workflow_id,
            parent_execution_id=coord_exec.id,
            agent_name="HazardIntelligenceAgent",
            trigger_type="analyze_inspection_evidence",
            target_entity_type="inspection",
            target_entity_id=insp.id,
            input_payload={"inspection_id": insp.id},
            fn=_hazard_step,
        )

        # 3. RiskAssessmentAgent for each hazard
        for hid in created_hazards:
            def _risk_step(ex: AgentExecution, target_hid=hid):
                r_out = self.registry.invoke(
                    db,
                    execution_id=ex.id,
                    agent_name="RiskAssessmentAgent",
                    tool_name="compute_deterministic_risk",
                    raw_input={"hazard_id": target_hid},
                )
                risk_ids.append(r_out.risk_assessment_id)
                out = RiskAssessmentAgentOutput(
                    hazard_id=target_hid,
                    risk_assessment_id=r_out.risk_assessment_id,
                    final_score=r_out.final_score,
                    severity_level=r_out.severity_level,
                    sla_hours=r_out.sla_hours,
                )
                return out, "completed"

            self._run_step(
                db,
                workflow_id=workflow_id,
                parent_execution_id=coord_exec.id,
                agent_name="RiskAssessmentAgent",
                trigger_type="evaluate_hazard_risk",
                target_entity_type="hazard",
                target_entity_id=hid,
                input_payload={"hazard_id": hid},
                fn=_risk_step,
            )

        insp.status = "analyzed"
        coord_payload = {
            "inspection_id": insp.id,
            "inspection_execution_id": insp_exec.id,
            "hazard_execution_id": hz_exec.id,
            "hazards_created": created_hazards,
            "risk_assessments_created": risk_ids,
            "next_gate": "human_review_required" if created_hazards else "none",
        }
        coord_exec.output_payload_json = coord_payload
        coord_exec.status = "awaiting_human_approval" if created_hazards else "completed"
        coord_exec.completed_at = _now()
        db.commit()
        return {"workflow_id": workflow_id, "coordinator_execution_id": coord_exec.id, **coord_payload}

    def run_action_proposal(
        self,
        db: Session,
        *,
        hazard_id: str,
        custom_description: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> AgentExecution:
        workflow_id = str(uuid.uuid4())

        def _act_step(ex: AgentExecution):
            res = self.registry.invoke(
                db,
                execution_id=ex.id,
                agent_name="CorrectiveActionAgent",
                tool_name="propose_corrective_action",
                raw_input={"hazard_id": hazard_id, "custom_description": custom_description},
            )
            self.registry.invoke(
                db,
                execution_id=ex.id,
                agent_name="CorrectiveActionAgent",
                tool_name="notify_roles",
                raw_input={
                    "role_names": ["Safety Manager", "Administrator"],
                    "event_type": "action_proposed",
                    "title": f"Corrective Action Proposed ({res.action_code})",
                    "message": f"Action {res.action_code} ({res.priority.upper()}) proposed and awaiting supervisor assignment approval.",
                    "entity_type": "corrective_action",
                    "entity_id": res.action_id,
                },
            )
            out = CorrectiveActionAgentOutput(
                hazard_id=hazard_id,
                action_id=res.action_id,
                action_code=res.action_code,
                status=res.status,
                requires_human_assignment=True,
            )
            return out, "awaiting_human_approval"

        execution = self._run_step(
            db,
            workflow_id=workflow_id,
            agent_name="CorrectiveActionAgent",
            trigger_type="propose_corrective_action",
            target_entity_type="hazard",
            target_entity_id=hazard_id,
            input_payload={"hazard_id": hazard_id, "custom_description": custom_description},
            fn=_act_step,
            idempotency_key=idempotency_key,
        )
        db.commit()
        return execution

    def run_verification(
        self,
        db: Session,
        *,
        action_id: str,
        corrective_evidence_id: str,
        supervisor_notes: str = "",
    ) -> AgentExecution:
        workflow_id = str(uuid.uuid4())

        def _verify_step(ex: AgentExecution):
            cmp_out = self.registry.invoke(
                db,
                execution_id=ex.id,
                agent_name="VerificationAgent",
                tool_name="compare_before_after_evidence",
                raw_input={
                    "action_id": action_id,
                    "corrective_evidence_id": corrective_evidence_id,
                    "supervisor_notes": supervisor_notes,
                    "agent_execution_id": ex.id,
                },
            )
            self.registry.invoke(
                db,
                execution_id=ex.id,
                agent_name="VerificationAgent",
                tool_name="notify_roles",
                raw_input={
                    "role_names": ["Safety Manager", "Reviewer", "Supervisor"],
                    "event_type": "verification_completed",
                    "title": f"Verification Result: {cmp_out.outcome}",
                    "message": f"Verification Agent returned {cmp_out.outcome} for action {action_id[:8]}. Human closure decision required.",
                    "entity_type": "corrective_action",
                    "entity_id": action_id,
                },
            )
            out = VerificationAgentOutput(
                action_id=action_id,
                verification_record_id=cmp_out.verification_record_id,
                outcome=cmp_out.outcome,
                requires_human_closure_approval=True,
                explanation=cmp_out.explanation,
            )
            final_state = "awaiting_human_approval" if cmp_out.outcome == "VERIFIED" else "completed"
            return out, final_state

        execution = self._run_step(
            db,
            workflow_id=workflow_id,
            agent_name="VerificationAgent",
            trigger_type="verify_corrective_evidence",
            target_entity_type="corrective_action",
            target_entity_id=action_id,
            input_payload={
                "action_id": action_id,
                "corrective_evidence_id": corrective_evidence_id,
                "supervisor_notes": supervisor_notes,
            },
            fn=_verify_step,
        )
        db.commit()
        return execution


ORCHESTRATOR = AgentOrchestrator()
