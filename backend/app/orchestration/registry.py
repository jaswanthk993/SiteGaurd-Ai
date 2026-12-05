from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid
from sqlalchemy.orm import Session

from app.agents.schemas import (
    AnalyzeEvidenceVisionInput,
    AnalyzeEvidenceVisionOutput,
    AnalyzeRepeatHazardInput,
    AnalyzeRepeatHazardOutput,
    CompareEvidenceInput,
    CompareEvidenceOutput,
    ComputeDeterministicRiskInput,
    ComputeDeterministicRiskOutput,
    CreateHazardRecordInput,
    CreateHazardRecordOutput,
    NotifyRolesInput,
    NotifyRolesOutput,
    ProposeCorrectiveActionInput,
    ProposeCorrectiveActionOutput,
    RecordFollowUpInput,
    RecordFollowUpOutput,
)
from app.core.config import get_settings
from app.core.security import safe_resolve_storage_file
from app.models.operations import EvidenceFile, Hazard, RiskAssessment
from app.models.sites import ConstructionZone, SafetyRuleConfiguration
from app.models.workflow import CorrectiveAction, FollowUpEvent, VerificationRecord
from app.orchestration.tools import RegisteredTool, ToolRegistry
from app.risk.engine import calculate_risk, suggest_baseline_factors
from app.services.audit_service import notify_roles, record_audit_event
from app.verification.comparator import compare_evidence
from app.vision.pipeline import VisionPipeline


def _tool_analyze_evidence_vision(_db: Session, payload: AnalyzeEvidenceVisionInput) -> AnalyzeEvidenceVisionOutput:
    ev = _db.query(EvidenceFile).filter(EvidenceFile.id == payload.evidence_id).first()
    if not ev:
        raise ValueError(f"Evidence {payload.evidence_id} not found")
    img_path: Path | None = None
    if ev.mime_type.startswith("image/"):
        img_path = safe_resolve_storage_file(get_settings().evidence_dir, ev.stored_filename)
    pipeline = VisionPipeline()
    candidate = pipeline.analyze_evidence(
        image_path=img_path,
        observation_text=payload.observation_text,
        inspection_type=payload.inspection_type,
        evidence_id=ev.id,
    )
    return AnalyzeEvidenceVisionOutput(
        hazard_category=candidate.hazard_category,
        title=candidate.title,
        observation_description=candidate.observation_description,
        finding_stage=candidate.finding_stage,
        model_name=candidate.model_name,
        model_version=candidate.model_version,
        model_confidence=candidate.model_confidence,
        bounding_box=candidate.bounding_box,
        image_quality=candidate.image_quality,
        uncertainty_info=candidate.uncertainty_info,
    )


def _tool_create_hazard_record(db: Session, payload: CreateHazardRecordInput) -> CreateHazardRecordOutput:
    # Detect repeat hazards in the same site & category
    prior_count = (
        db.query(Hazard)
        .filter(Hazard.site_id == payload.site_id, Hazard.category == payload.category)
        .count()
    )
    is_repeat = prior_count >= 1
    code = f"HZ-{uuid.uuid4().hex[:6].upper()}"
    hazard = Hazard(
        hazard_code=code,
        inspection_id=payload.inspection_id,
        site_id=payload.site_id,
        zone_id=payload.zone_id,
        primary_evidence_id=payload.primary_evidence_id,
        category=payload.category,
        title=payload.title,
        observation_description=payload.observation_description,
        finding_stage=payload.finding_stage,
        review_status="pending_review",
        human_verification_status="unreviewed",
        detection_model_name=payload.detection_model_name,
        detection_model_version=payload.detection_model_version,
        model_confidence=payload.model_confidence,
        bounding_box_json=payload.bounding_box,
        image_quality_json=payload.image_quality,
        uncertainty_json=payload.uncertainty_info,
        is_repeat_hazard=is_repeat,
        repeat_count=prior_count + 1,
        is_synthetic_demo=payload.is_synthetic_demo,
    )
    db.add(hazard)
    db.flush()

    if payload.primary_evidence_id:
        ev = db.query(EvidenceFile).filter(EvidenceFile.id == payload.primary_evidence_id).first()
        if ev and not ev.hazard_id:
            ev.hazard_id = hazard.id

    record_audit_event(
        db,
        actor_agent_name="HazardIntelligenceAgent",
        event_type="hazard_identified",
        entity_type="hazard",
        entity_id=hazard.id,
        action="create",
        new_state={"hazard_code": code, "finding_stage": hazard.finding_stage, "is_repeat": is_repeat},
    )
    return CreateHazardRecordOutput(
        hazard_id=hazard.id,
        hazard_code=code,
        is_repeat_hazard=is_repeat,
        repeat_count=prior_count + 1,
    )


def _tool_compute_deterministic_risk(db: Session, payload: ComputeDeterministicRiskInput) -> ComputeDeterministicRiskOutput:
    hazard = db.query(Hazard).filter(Hazard.id == payload.hazard_id).first()
    if not hazard:
        raise ValueError(f"Hazard {payload.hazard_id} not found")

    rule = (
        db.query(SafetyRuleConfiguration)
        .filter(SafetyRuleConfiguration.site_id == hazard.site_id, SafetyRuleConfiguration.is_active.is_(True))
        .first()
    )
    if not rule:
        rule = (
            db.query(SafetyRuleConfiguration)
            .filter(SafetyRuleConfiguration.site_id.is_(None), SafetyRuleConfiguration.is_active.is_(True))
            .first()
        )

    zone = db.query(ConstructionZone).filter(ConstructionZone.id == hazard.zone_id).first() if hazard.zone_id else None
    zone_profile = zone.risk_profile if zone else "moderate"

    b_like, b_cons, b_exp, b_ctrl = suggest_baseline_factors(
        hazard.category, zone_risk_profile=zone_profile, is_repeat=hazard.is_repeat_hazard
    )
    res = calculate_risk(
        likelihood=payload.likelihood or b_like,
        consequence=payload.consequence or b_cons,
        exposure=payload.exposure or b_exp,
        existing_controls_factor=payload.existing_controls_factor or b_ctrl,
        matrix_config=rule.risk_matrix_json if rule else None,
        category=hazard.category,
    )

    existing = db.query(RiskAssessment).filter(RiskAssessment.hazard_id == hazard.id).first()
    if existing:
        existing.rule_config_id = rule.id if rule else None
        existing.likelihood = res.likelihood
        existing.consequence = res.consequence
        existing.exposure = res.exposure
        existing.existing_controls_factor = res.existing_controls_factor
        existing.raw_score = res.raw_score
        existing.final_score = res.final_score
        existing.severity_level = res.severity_level
        existing.explanation = res.explanation
        existing.recommended_response = res.recommended_response
        existing.factors_json = res.factors
        ra = existing
    else:
        ra = RiskAssessment(
            hazard_id=hazard.id,
            rule_config_id=rule.id if rule else None,
            assessed_by_agent="RiskAssessmentAgent",
            likelihood=res.likelihood,
            consequence=res.consequence,
            exposure=res.exposure,
            existing_controls_factor=res.existing_controls_factor,
            raw_score=res.raw_score,
            final_score=res.final_score,
            severity_level=res.severity_level,
            explanation=res.explanation,
            recommended_response=res.recommended_response,
            factors_json=res.factors,
            is_demonstration_matrix=True,
        )
        db.add(ra)
    db.flush()

    record_audit_event(
        db,
        actor_agent_name="RiskAssessmentAgent",
        event_type="risk_assessed",
        entity_type="risk_assessment",
        entity_id=ra.id,
        action="calculate",
        new_state={"final_score": ra.final_score, "severity_level": ra.severity_level},
    )
    return ComputeDeterministicRiskOutput(
        risk_assessment_id=ra.id,
        hazard_id=hazard.id,
        likelihood=ra.likelihood,
        consequence=ra.consequence,
        exposure=ra.exposure,
        existing_controls_factor=ra.existing_controls_factor,
        raw_score=ra.raw_score,
        final_score=ra.final_score,
        severity_level=ra.severity_level,
        sla_hours=res.sla_hours,
        explanation=ra.explanation,
        recommended_response=ra.recommended_response,
    )


def _tool_propose_corrective_action(db: Session, payload: ProposeCorrectiveActionInput) -> ProposeCorrectiveActionOutput:
    hazard = db.query(Hazard).filter(Hazard.id == payload.hazard_id).first()
    if not hazard:
        raise ValueError(f"Hazard {payload.hazard_id} not found")
    if hazard.review_status != "confirmed":
        raise ValueError("Corrective actions can only be proposed for human-confirmed hazards")

    existing = db.query(CorrectiveAction).filter(CorrectiveAction.hazard_id == hazard.id).first()
    if existing:
        return ProposeCorrectiveActionOutput(
            action_id=existing.id,
            action_code=existing.action_code,
            priority=existing.priority,
            responsible_role=existing.responsible_role,
            due_date=existing.due_date,
            status=existing.status,
        )

    history = _tool_analyze_repeat_hazard_history(
        db,
        AnalyzeRepeatHazardInput(
            site_id=hazard.site_id,
            zone_id=hazard.zone_id,
            category=hazard.category,
            exclude_hazard_id=hazard.id,
        ),
    )

    ra = hazard.risk_assessment
    priority = ra.severity_level if ra else "high"
    sla_hours = int(ra.factors_json.get("sla_hours", 24)) if ra else 24
    if history.recurrence_pattern in ("zone_recurring", "site_wide_chronic") and priority in ("low", "moderate"):
        priority = "high"
        sla_hours = min(sla_hours, 24)
    due = datetime.now(timezone.utc) + timedelta(hours=sla_hours)

    systemic_note = (
        f" Historical Alert ({history.recurrence_pattern.replace('_', ' ')}): {history.historical_summary} "
        "Include root-cause check & crew toolbox talk."
        if history.total_prior_occurrences >= 1
        else ""
    )
    action_desc = payload.custom_description or (
        f"Corrective remediation for {hazard.category.replace('_', ' ')}: "
        f"Provide compliant PPE/controls in the affected zone, brief site crew, and capture clear photographic proof. "
        f"Recommended measure: {ra.recommended_response if ra else 'Immediate supervisor intervention.'}{systemic_note}"
    )

    code = f"CA-{uuid.uuid4().hex[:6].upper()}"
    action = CorrectiveAction(
        action_code=code,
        hazard_id=hazard.id,
        site_id=hazard.site_id,
        zone_id=hazard.zone_id,
        title=f"Remediate: {hazard.title}",
        description=action_desc,
        responsible_role="Supervisor",
        priority=priority,
        status="proposed",
        proposed_deadline=due,
        due_date=due,
        required_evidence_description=(
            "Upload a clear, well-lit photograph of the remediated work area/worker PPE compliance "
            "showing the corrective measure in place, plus supervisor remediation notes."
        ),
        escalation_conditions=(
            f"Escalate to Safety Manager if unaddressed after {sla_hours}h SLA or if repeat hazard recurs."
        ),
        is_synthetic_demo=hazard.is_synthetic_demo,
    )
    db.add(action)
    db.flush()

    if history.total_prior_occurrences >= 1:
        db.add(
            FollowUpEvent(
                action_id=action.id,
                event_type="repeat_warning",
                message=f"CorrectiveActionAgent historical analysis: {history.historical_summary}",
                triggered_by="agent",
            )
        )
        db.flush()

    record_audit_event(
        db,
        actor_agent_name="CorrectiveActionAgent",
        event_type="corrective_action_proposed",
        entity_type="corrective_action",
        entity_id=action.id,
        action="propose",
        new_state={"action_code": code, "priority": priority, "status": "proposed"},
    )
    return ProposeCorrectiveActionOutput(
        action_id=action.id,
        action_code=code,
        priority=priority,
        responsible_role="Supervisor",
        due_date=due,
        status="proposed",
    )


def _tool_compare_before_after_evidence(db: Session, payload: CompareEvidenceInput) -> CompareEvidenceOutput:
    action = db.query(CorrectiveAction).filter(CorrectiveAction.id == payload.action_id).first()
    if not action:
        raise ValueError(f"CorrectiveAction {payload.action_id} not found")
    hazard = db.query(Hazard).filter(Hazard.id == action.hazard_id).first()
    corr_ev = db.query(EvidenceFile).filter(EvidenceFile.id == payload.corrective_evidence_id).first()
    if not corr_ev:
        raise ValueError(f"Corrective evidence {payload.corrective_evidence_id} not found")

    orig_ev = (
        db.query(EvidenceFile).filter(EvidenceFile.id == hazard.primary_evidence_id).first()
        if hazard and hazard.primary_evidence_id
        else None
    )
    ev_dir = get_settings().evidence_dir
    orig_path = safe_resolve_storage_file(ev_dir, orig_ev.stored_filename) if orig_ev else None
    corr_path = safe_resolve_storage_file(ev_dir, corr_ev.stored_filename)

    cmp_res = compare_evidence(
        original_path=orig_path,
        original_sha256=orig_ev.sha256_hash if orig_ev else None,
        corrective_path=corr_path,
        corrective_sha256=corr_ev.sha256_hash,
        action_description=action.description,
        supervisor_notes=payload.supervisor_notes,
        hazard_category=hazard.category if hazard else "general_hazard",
        required_evidence=action.required_evidence_description,
    )

    vr = VerificationRecord(
        action_id=action.id,
        original_evidence_id=orig_ev.id if orig_ev else None,
        corrective_evidence_id=corr_ev.id,
        outcome=cmp_res.outcome,
        comparison_metrics_json=cmp_res.metrics,
        explanation=cmp_res.explanation,
        agent_execution_id=payload.agent_execution_id,
        reviewer_decision="pending",
    )
    db.add(vr)

    # IMPORTANT: Never auto-close safety-critical findings!
    if cmp_res.outcome == "VERIFIED":
        action.status = "awaiting_verification"
    elif cmp_res.outcome == "REJECTED":
        action.status = "verification_rejected"
    else:
        action.status = "inconclusive"
    db.flush()

    record_audit_event(
        db,
        actor_agent_name="VerificationAgent",
        event_type="evidence_verified",
        entity_type="verification_record",
        entity_id=vr.id,
        action="verify",
        new_state={"outcome": cmp_res.outcome, "action_status": action.status},
    )
    return CompareEvidenceOutput(
        verification_record_id=vr.id,
        outcome=cmp_res.outcome,
        explanation=cmp_res.explanation,
        metrics=cmp_res.metrics,
        new_action_status=action.status,
    )


def _tool_notify_roles(db: Session, payload: NotifyRolesInput) -> NotifyRolesOutput:
    count = notify_roles(
        db,
        role_names=payload.role_names,
        event_type=payload.event_type,
        title=payload.title,
        message=payload.message,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
    )
    return NotifyRolesOutput(notifications_sent=count)


def _tool_record_followup(db: Session, payload: RecordFollowUpInput) -> RecordFollowUpOutput:
    ev = FollowUpEvent(
        action_id=payload.action_id,
        event_type=payload.event_type,
        message=payload.message,
        triggered_by=payload.triggered_by,
    )
    db.add(ev)
    db.flush()
    return RecordFollowUpOutput(follow_up_id=ev.id)


def _tool_analyze_repeat_hazard_history(db: Session, payload: AnalyzeRepeatHazardInput) -> AnalyzeRepeatHazardOutput:
    q = db.query(Hazard).filter(
        Hazard.site_id == payload.site_id,
        Hazard.category == payload.category,
        Hazard.review_status != "rejected",
    )
    if payload.exclude_hazard_id:
        q = q.filter(Hazard.id != payload.exclude_hazard_id)
    prior_hazards = q.all()

    zone_occ = sum(1 for h in prior_hazards if payload.zone_id and h.zone_id == payload.zone_id)
    confirmed_cnt = sum(1 for h in prior_hazards if h.review_status == "confirmed")
    prior_ids = [h.id for h in prior_hazards]
    unresolved_cnt = (
        db.query(CorrectiveAction)
        .filter(CorrectiveAction.hazard_id.in_(prior_ids), CorrectiveAction.status != "closed_verified")
        .count()
        if prior_ids
        else 0
    )

    if zone_occ >= 2:
        pattern = "zone_recurring"
    elif len(prior_hazards) >= 2:
        pattern = "site_wide_chronic"
    else:
        pattern = "isolated"

    if not prior_hazards:
        summary = f"No prior non-rejected '{payload.category}' hazards recorded at this site."
    else:
        summary = (
            f"Found {len(prior_hazards)} prior '{payload.category}' occurrence(s) at this site "
            f"({zone_occ} in same zone, {confirmed_cnt} confirmed, {unresolved_cnt} with unresolved actions)."
        )

    return AnalyzeRepeatHazardOutput(
        total_prior_occurrences=len(prior_hazards),
        zone_occurrences=zone_occ,
        prior_confirmed_count=confirmed_cnt,
        unresolved_actions_count=unresolved_cnt,
        recurrence_pattern=pattern,
        historical_summary=summary,
    )


def build_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        RegisteredTool(
            name="analyze_evidence_vision",
            description="Run modular CV quality + PPE adapter on uploaded evidence.",
            allowed_agents={"HazardIntelligenceAgent"},
            input_schema=AnalyzeEvidenceVisionInput,
            output_schema=AnalyzeEvidenceVisionOutput,
            handler=_tool_analyze_evidence_vision,
        )
    )
    registry.register(
        RegisteredTool(
            name="create_hazard_record",
            description="Persist a potential safety hazard linked to inspection and evidence.",
            allowed_agents={"HazardIntelligenceAgent"},
            input_schema=CreateHazardRecordInput,
            output_schema=CreateHazardRecordOutput,
            handler=_tool_create_hazard_record,
        )
    )
    registry.register(
        RegisteredTool(
            name="compute_deterministic_risk",
            description="Evaluate hazard risk deterministically using configured matrix.",
            allowed_agents={"RiskAssessmentAgent"},
            input_schema=ComputeDeterministicRiskInput,
            output_schema=ComputeDeterministicRiskOutput,
            handler=_tool_compute_deterministic_risk,
        )
    )
    registry.register(
        RegisteredTool(
            name="propose_corrective_action",
            description="Create a proposed corrective action record for a confirmed hazard.",
            allowed_agents={"CorrectiveActionAgent"},
            input_schema=ProposeCorrectiveActionInput,
            output_schema=ProposeCorrectiveActionOutput,
            handler=_tool_propose_corrective_action,
        )
    )
    registry.register(
        RegisteredTool(
            name="compare_before_after_evidence",
            description="Compare original and corrective evidence and create verification record.",
            allowed_agents={"VerificationAgent"},
            input_schema=CompareEvidenceInput,
            output_schema=CompareEvidenceOutput,
            handler=_tool_compare_before_after_evidence,
        )
    )
    registry.register(
        RegisteredTool(
            name="notify_roles",
            description="Send in-app safety notifications to authorized user roles.",
            allowed_agents={
                "CoordinatorAgent",
                "HazardIntelligenceAgent",
                "CorrectiveActionAgent",
                "VerificationAgent",
            },
            input_schema=NotifyRolesInput,
            output_schema=NotifyRolesOutput,
            handler=_tool_notify_roles,
        )
    )
    registry.register(
        RegisteredTool(
            name="record_followup",
            description="Record an automated follow-up or escalation event on a corrective action.",
            allowed_agents={"CorrectiveActionAgent", "CoordinatorAgent"},
            input_schema=RecordFollowUpInput,
            output_schema=RecordFollowUpOutput,
            handler=_tool_record_followup,
        )
    )
    registry.register(
        RegisteredTool(
            name="analyze_repeat_hazard_history",
            description="Analyze historical site/zone repeat occurrences and unresolved actions for a hazard category.",
            allowed_agents={"HazardIntelligenceAgent", "CorrectiveActionAgent"},
            input_schema=AnalyzeRepeatHazardInput,
            output_schema=AnalyzeRepeatHazardOutput,
            handler=_tool_analyze_repeat_hazard_history,
        )
    )
    return registry


TOOL_REGISTRY = build_tool_registry()
