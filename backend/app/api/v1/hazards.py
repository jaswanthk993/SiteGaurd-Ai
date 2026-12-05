from datetime import datetime, timezone
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import AuthenticatedUser, require_permission
from app.database.session import get_db
from app.models.operations import EvidenceFile, Hazard, Inspection, RiskAssessment
from app.models.sites import ConstructionSite, ConstructionZone, SafetyRuleConfiguration
from app.models.workflow import CorrectiveAction
from app.orchestration.engine import ORCHESTRATOR
from app.risk.engine import calculate_risk
from app.schemas.api import (
    AnalyzeEvidenceRequest,
    HazardReviewRequest,
    ManualHazardCreateRequest,
    RiskReassessRequest,
)
from app.services.audit_service import notify_roles, record_audit_event

router = APIRouter(tags=["Hazards & Risk Assessment"])


def _serialize_hazard(h: Hazard, site_map: dict, zone_map: dict) -> dict:
    ra = h.risk_assessment
    return {
        "id": h.id,
        "hazard_code": h.hazard_code,
        "inspection_id": h.inspection_id,
        "site_id": h.site_id,
        "site_name": site_map.get(h.site_id, "Unknown"),
        "zone_id": h.zone_id,
        "zone_name": zone_map.get(h.zone_id, "General") if h.zone_id else "General",
        "primary_evidence_id": h.primary_evidence_id,
        "category": h.category,
        "title": h.title,
        "observation_description": h.observation_description,
        "finding_stage": h.finding_stage,
        "review_status": h.review_status,
        "human_verification_status": h.human_verification_status,
        "reviewed_by": h.reviewed_by,
        "reviewed_at": h.reviewed_at,
        "review_notes": h.review_notes,
        "detection_model_name": h.detection_model_name,
        "detection_model_version": h.detection_model_version,
        "model_confidence": h.model_confidence,
        "bounding_box": h.bounding_box_json,
        "image_quality": h.image_quality_json,
        "uncertainty": h.uncertainty_json,
        "is_repeat_hazard": h.is_repeat_hazard,
        "repeat_count": h.repeat_count,
        "is_synthetic_demo": h.is_synthetic_demo,
        "created_at": h.created_at,
        "risk_assessment": (
            {
                "id": ra.id,
                "likelihood": ra.likelihood,
                "consequence": ra.consequence,
                "exposure": ra.exposure,
                "existing_controls_factor": ra.existing_controls_factor,
                "raw_score": ra.raw_score,
                "final_score": ra.final_score,
                "severity_level": ra.severity_level,
                "explanation": ra.explanation,
                "recommended_response": ra.recommended_response,
                "factors": ra.factors_json,
                "is_demonstration_matrix": ra.is_demonstration_matrix,
            }
            if ra
            else None
        ),
    }


@router.get("/hazards")
def list_hazards(
    site_id: str | None = None,
    review_status: str | None = None,
    severity: str | None = None,
    category: str | None = None,
    search: str | None = None,
    _current: AuthenticatedUser = Depends(require_permission("hazard:read")),
    db: Session = Depends(get_db),
):
    q = db.query(Hazard).options(joinedload(Hazard.risk_assessment))
    if site_id:
        q = q.filter(Hazard.site_id == site_id)
    if review_status:
        q = q.filter(Hazard.review_status == review_status)
    if category:
        q = q.filter(Hazard.category == category)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(Hazard.title.ilike(term) | Hazard.hazard_code.ilike(term) | Hazard.observation_description.ilike(term))
    hazards = q.order_by(Hazard.created_at.desc()).all()
    if severity:
        hazards = [h for h in hazards if h.risk_assessment and h.risk_assessment.severity_level == severity]
    site_map = {s.id: s.name for s in db.query(ConstructionSite).all()}
    zone_map = {z.id: z.name for z in db.query(ConstructionZone).all()}
    return [_serialize_hazard(h, site_map, zone_map) for h in hazards]


@router.post("/hazards/manual", status_code=status.HTTP_201_CREATED)
def create_manual_hazard(
    payload: ManualHazardCreateRequest,
    current: AuthenticatedUser = Depends(require_permission("hazard:write")),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == payload.inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found")

    prior_count = db.query(Hazard).filter(Hazard.site_id == insp.site_id, Hazard.category == payload.category).count()
    hz = Hazard(
        hazard_code=f"HZ-{uuid.uuid4().hex[:6].upper()}",
        inspection_id=insp.id,
        site_id=insp.site_id,
        zone_id=insp.zone_id,
        primary_evidence_id=payload.primary_evidence_id,
        category=payload.category,
        title=payload.title.strip(),
        observation_description=payload.observation_description.strip(),
        finding_stage="potential_concern",
        review_status="pending_review",
        human_verification_status="unreviewed",
        detection_model_name="human-manual-observation",
        detection_model_version="1.0.0",
        model_confidence=None,
        uncertainty_json={
            "confidence_available": False,
            "requires_human_review": True,
            "limitations": ["Recorded manually by site personnel; awaiting independent reviewer confirmation."],
        },
        is_repeat_hazard=prior_count >= 1,
        repeat_count=prior_count + 1,
        is_synthetic_demo=insp.is_synthetic_demo,
    )
    db.add(hz)
    db.flush()

    from app.agents.schemas import ComputeDeterministicRiskInput
    from app.orchestration.registry import _tool_compute_deterministic_risk

    _tool_compute_deterministic_risk(db, ComputeDeterministicRiskInput(hazard_id=hz.id))
    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="manual_hazard_recorded",
        entity_type="hazard",
        entity_id=hz.id,
        action="create",
    )
    notify_roles(
        db,
        role_names=["Reviewer", "Safety Manager"],
        event_type="new_potential_hazard",
        title=f"New Manual Hazard ({hz.hazard_code})",
        message=f"Inspector recorded '{hz.title}' requiring human review.",
        entity_type="hazard",
        entity_id=hz.id,
    )
    db.commit()
    db.refresh(hz)
    site_map = {s.id: s.name for s in db.query(ConstructionSite).all()}
    zone_map = {z.id: z.name for z in db.query(ConstructionZone).all()}
    return _serialize_hazard(hz, site_map, zone_map)


@router.post("/hazards/analyze-evidence")
def analyze_evidence_via_agents(
    payload: AnalyzeEvidenceRequest,
    _current: AuthenticatedUser = Depends(require_permission("hazard:write")),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == payload.inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found")
    ev = db.query(EvidenceFile).filter(EvidenceFile.id == payload.evidence_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence file not found")
    if not ev.inspection_id:
        ev.inspection_id = insp.id
        db.flush()
    if payload.observation_text.strip():
        insp.summary_notes = (insp.summary_notes + "\n" + payload.observation_text.strip()).strip()
        db.flush()
    return ORCHESTRATOR.run_inspection_pipeline(db, inspection_id=insp.id)


@router.get("/hazards/{hazard_id}")
def get_hazard_detail(
    hazard_id: str,
    _current: AuthenticatedUser = Depends(require_permission("hazard:read")),
    db: Session = Depends(get_db),
):
    hz = db.query(Hazard).options(joinedload(Hazard.risk_assessment)).filter(Hazard.id == hazard_id).first()
    if not hz:
        raise HTTPException(status_code=404, detail="Hazard not found")
    site_map = {s.id: s.name for s in db.query(ConstructionSite).all()}
    zone_map = {z.id: z.name for z in db.query(ConstructionZone).all()}
    actions = db.query(CorrectiveAction).filter(CorrectiveAction.hazard_id == hz.id).all()
    evidence = (
        db.query(EvidenceFile).filter(EvidenceFile.id == hz.primary_evidence_id).first()
        if hz.primary_evidence_id
        else None
    )
    from app.core.config import get_settings
    from app.core.security import safe_resolve_storage_file

    annotated_url = None
    if evidence:
        preview_p = safe_resolve_storage_file(get_settings().previews_dir, f"{evidence.id}_annotated.png")
        if preview_p.exists():
            annotated_url = f"/api/v1/evidence/{evidence.id}/annotated"

    return {
        "hazard": _serialize_hazard(hz, site_map, zone_map),
        "primary_evidence": (
            {
                "id": evidence.id,
                "evidence_code": evidence.evidence_code,
                "original_filename": evidence.original_filename,
                "mime_type": evidence.mime_type,
                "sha256_hash": evidence.sha256_hash,
                "file_url": f"/api/v1/evidence/{evidence.id}/file",
                "annotated_preview_url": annotated_url,
            }
            if evidence
            else None
        ),
        "corrective_actions": actions,
    }


@router.post("/hazards/{hazard_id}/review")
def review_hazard(
    hazard_id: str,
    payload: HazardReviewRequest,
    current: AuthenticatedUser = Depends(require_permission("hazard:review")),
    db: Session = Depends(get_db),
):
    hz = db.query(Hazard).filter(Hazard.id == hazard_id).first()
    if not hz:
        raise HTTPException(status_code=404, detail="Hazard not found")
    closed_action = (
        db.query(CorrectiveAction)
        .filter(CorrectiveAction.hazard_id == hz.id, CorrectiveAction.status == "closed_verified")
        .first()
    )
    if closed_action:
        raise HTTPException(status_code=400, detail="Cannot modify review status of a hazard with a closed verified action")

    prev = {"review_status": hz.review_status, "finding_stage": hz.finding_stage}
    hz.review_status = payload.decision
    hz.reviewed_by = current.user.id
    hz.reviewed_at = datetime.now(timezone.utc)
    hz.review_notes = payload.review_notes.strip()

    if payload.decision == "confirmed":
        hz.finding_stage = "confirmed_finding"
        hz.human_verification_status = "approved"
    elif payload.decision == "rejected":
        hz.human_verification_status = "rejected"
    else:
        hz.human_verification_status = "clarification_requested"

    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="hazard_reviewed",
        entity_type="hazard",
        entity_id=hz.id,
        action="review",
        previous_state=prev,
        new_state={"review_status": hz.review_status, "finding_stage": hz.finding_stage},
    )
    db.commit()

    # If confirmed, automatically invoke CorrectiveActionAgent to propose an action
    proposed_exec = None
    if payload.decision == "confirmed":
        proposed_exec = ORCHESTRATOR.run_action_proposal(
            db, hazard_id=hz.id, idempotency_key=f"propose-action-{hz.id}"
        )

    db.refresh(hz)
    return {
        "hazard_id": hz.id,
        "review_status": hz.review_status,
        "finding_stage": hz.finding_stage,
        "action_proposal_execution_id": proposed_exec.id if proposed_exec else None,
    }


@router.post("/hazards/{hazard_id}/reassess")
def reassess_hazard_risk(
    hazard_id: str,
    payload: RiskReassessRequest,
    current: AuthenticatedUser = Depends(require_permission("hazard:review")),
    db: Session = Depends(get_db),
):
    hz = db.query(Hazard).filter(Hazard.id == hazard_id).first()
    if not hz:
        raise HTTPException(status_code=404, detail="Hazard not found")
    closed_action = (
        db.query(CorrectiveAction)
        .filter(CorrectiveAction.hazard_id == hz.id, CorrectiveAction.status == "closed_verified")
        .first()
    )
    if closed_action:
        raise HTTPException(status_code=400, detail="Cannot modify review status of a hazard with a closed verified action")
    rule = (
        db.query(SafetyRuleConfiguration)
        .filter(SafetyRuleConfiguration.site_id == hz.site_id, SafetyRuleConfiguration.is_active.is_(True))
        .first()
    ) or (
        db.query(SafetyRuleConfiguration)
        .filter(SafetyRuleConfiguration.site_id.is_(None), SafetyRuleConfiguration.is_active.is_(True))
        .first()
    )

    res = calculate_risk(
        likelihood=payload.likelihood,
        consequence=payload.consequence,
        exposure=payload.exposure,
        existing_controls_factor=payload.existing_controls_factor,
        matrix_config=rule.risk_matrix_json if rule else None,
        category=hz.category,
    )
    ra = db.query(RiskAssessment).filter(RiskAssessment.hazard_id == hz.id).first()
    if not ra:
        ra = RiskAssessment(hazard_id=hz.id, rule_config_id=rule.id if rule else None, likelihood=res.likelihood, consequence=res.consequence, exposure=res.exposure, existing_controls_factor=res.existing_controls_factor, raw_score=res.raw_score, final_score=res.final_score, severity_level=res.severity_level, explanation=res.explanation, recommended_response=res.recommended_response, factors_json=res.factors)
        db.add(ra)
    else:
        ra.likelihood = res.likelihood
        ra.consequence = res.consequence
        ra.exposure = res.exposure
        ra.existing_controls_factor = res.existing_controls_factor
        ra.raw_score = res.raw_score
        ra.final_score = res.final_score
        ra.severity_level = res.severity_level
        ra.explanation = res.explanation
        ra.recommended_response = res.recommended_response
        ra.factors_json = res.factors

    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="risk_reassessed",
        entity_type="hazard",
        entity_id=hz.id,
        action="reassess",
        new_state={"final_score": res.final_score, "severity_level": res.severity_level},
    )
    db.commit()
    db.refresh(ra)
    return ra
