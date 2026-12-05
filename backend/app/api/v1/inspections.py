from datetime import datetime, timezone
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedUser, require_permission
from app.database.session import get_db
from app.models.auth import User
from app.models.operations import EvidenceFile, Hazard, Inspection, InspectionObservation
from app.models.sites import ConstructionSite, ConstructionZone
from app.orchestration.engine import ORCHESTRATOR
from app.schemas.api import InspectionCreateRequest, InspectionUpdateRequest, ObservationCreateRequest
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Inspections"])


@router.get("/inspections")
def list_inspections(
    site_id: str | None = None,
    status_filter: str | None = None,
    inspection_type: str | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
    _current: AuthenticatedUser = Depends(require_permission("inspection:read")),
    db: Session = Depends(get_db),
):
    q = db.query(Inspection)
    if site_id:
        q = q.filter(Inspection.site_id == site_id)
    if status_filter:
        q = q.filter(Inspection.status == status_filter)
    if inspection_type:
        q = q.filter(Inspection.inspection_type == inspection_type)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(Inspection.reference_code.ilike(term) | Inspection.summary_notes.ilike(term))
    total = q.count()
    items = q.order_by(Inspection.created_at.desc()).offset(offset).limit(min(limit, 100)).all()

    site_map = {s.id: s.name for s in db.query(ConstructionSite).all()}
    zone_map = {z.id: z.name for z in db.query(ConstructionZone).all()}
    user_map = {u.id: u.full_name for u in db.query(User).all()}

    return {
        "total": total,
        "items": [
            {
                "id": i.id,
                "reference_code": i.reference_code,
                "site_id": i.site_id,
                "site_name": site_map.get(i.site_id, "Unknown"),
                "zone_id": i.zone_id,
                "zone_name": zone_map.get(i.zone_id, "General") if i.zone_id else "General",
                "inspector_id": i.inspector_id,
                "inspector_name": user_map.get(i.inspector_id, "Unknown"),
                "inspection_type": i.inspection_type,
                "status": i.status,
                "inspected_at": i.inspected_at,
                "summary_notes": i.summary_notes,
                "worker_friendly_mode": i.worker_friendly_mode,
                "is_synthetic_demo": i.is_synthetic_demo,
                "evidence_count": db.query(EvidenceFile).filter(EvidenceFile.inspection_id == i.id).count(),
                "hazard_count": db.query(Hazard).filter(Hazard.inspection_id == i.id).count(),
                "created_at": i.created_at,
            }
            for i in items
        ],
    }


@router.post("/inspections", status_code=status.HTTP_201_CREATED)
def create_inspection(
    payload: InspectionCreateRequest,
    current: AuthenticatedUser = Depends(require_permission("inspection:write")),
    db: Session = Depends(get_db),
):
    site = db.query(ConstructionSite).filter(ConstructionSite.id == payload.site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Construction site not found")
    if payload.zone_id:
        zone = db.query(ConstructionZone).filter(ConstructionZone.id == payload.zone_id, ConstructionZone.site_id == site.id).first()
        if not zone:
            raise HTTPException(status_code=400, detail="Zone does not belong to selected site")

    ref_code = f"INSP-{uuid.uuid4().hex[:6].upper()}"
    insp = Inspection(
        reference_code=ref_code,
        site_id=payload.site_id,
        zone_id=payload.zone_id,
        inspector_id=current.user.id,
        inspection_type=payload.inspection_type,
        status=payload.status,
        inspected_at=payload.inspected_at or datetime.now(timezone.utc),
        summary_notes=payload.summary_notes.strip(),
        worker_friendly_mode=payload.worker_friendly_mode,
        is_synthetic_demo=payload.is_synthetic_demo or site.is_synthetic_demo,
    )
    db.add(insp)
    db.flush()

    if payload.initial_observation and payload.initial_observation.strip():
        db.add(
            InspectionObservation(
                inspection_id=insp.id,
                author_id=current.user.id,
                category=payload.inspection_type,
                observation_text=payload.initial_observation.strip(),
            )
        )

    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="inspection_created",
        entity_type="inspection",
        entity_id=insp.id,
        action="create",
        new_state={"reference_code": ref_code, "status": insp.status},
    )
    db.commit()
    db.refresh(insp)

    if insp.status == "submitted":
        ORCHESTRATOR.run_inspection_pipeline(db, inspection_id=insp.id, idempotency_key=f"insp-submit-{insp.id}")
        db.refresh(insp)
    return insp


@router.get("/inspections/{inspection_id}")
def get_inspection(
    inspection_id: str,
    _current: AuthenticatedUser = Depends(require_permission("inspection:read")),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found")
    site = db.query(ConstructionSite).filter(ConstructionSite.id == insp.site_id).first()
    zone = db.query(ConstructionZone).filter(ConstructionZone.id == insp.zone_id).first() if insp.zone_id else None
    inspector = db.query(User).filter(User.id == insp.inspector_id).first()
    observations = db.query(InspectionObservation).filter(InspectionObservation.inspection_id == insp.id).order_by(InspectionObservation.created_at).all()
    evidences = db.query(EvidenceFile).filter(EvidenceFile.inspection_id == insp.id).order_by(EvidenceFile.created_at).all()
    hazards = db.query(Hazard).filter(Hazard.inspection_id == insp.id).order_by(Hazard.created_at).all()
    return {
        "inspection": insp,
        "site": site,
        "zone": zone,
        "inspector_name": inspector.full_name if inspector else "Unknown",
        "observations": observations,
        "evidence_files": evidences,
        "hazards": [
            {
                "id": h.id,
                "hazard_code": h.hazard_code,
                "title": h.title,
                "category": h.category,
                "finding_stage": h.finding_stage,
                "review_status": h.review_status,
                "risk_score": h.risk_assessment.final_score if h.risk_assessment else None,
                "severity_level": h.risk_assessment.severity_level if h.risk_assessment else None,
            }
            for h in hazards
        ],
    }


@router.patch("/inspections/{inspection_id}")
def update_inspection(
    inspection_id: str,
    payload: InspectionUpdateRequest,
    current: AuthenticatedUser = Depends(require_permission("inspection:write")),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found")
    if insp.status != "draft":
        raise HTTPException(status_code=400, detail="Only draft inspections can be edited")
    for field in ("zone_id", "inspection_type", "summary_notes", "worker_friendly_mode"):
        val = getattr(payload, field)
        if val is not None:
            setattr(insp, field, val)
    db.commit()
    db.refresh(insp)
    return insp


@router.post("/inspections/{inspection_id}/observations", status_code=status.HTTP_201_CREATED)
def add_observation(
    inspection_id: str,
    payload: ObservationCreateRequest,
    current: AuthenticatedUser = Depends(require_permission("inspection:write")),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found")
    obs = InspectionObservation(
        inspection_id=insp.id,
        author_id=current.user.id,
        category=payload.category,
        observation_text=payload.observation_text.strip(),
        location_detail=payload.location_detail.strip(),
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)
    return obs


@router.post("/inspections/{inspection_id}/submit")
def submit_inspection(
    inspection_id: str,
    current: AuthenticatedUser = Depends(require_permission("inspection:submit")),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found")
    if insp.status == "draft":
        insp.status = "submitted"
        record_audit_event(
            db,
            actor_user_id=current.user.id,
            event_type="inspection_submitted",
            entity_type="inspection",
            entity_id=insp.id,
            action="submit",
        )
        db.commit()

    orchestration = ORCHESTRATOR.run_inspection_pipeline(
        db, inspection_id=insp.id, idempotency_key=f"insp-submit-{insp.id}"
    )
    return {"inspection_id": insp.id, "status": "analyzed", "orchestration": orchestration}
