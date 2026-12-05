from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedUser, require_permission
from app.database.session import get_db
from app.models.operations import Hazard, Inspection
from app.models.sites import ConstructionSite, ConstructionZone, Contractor, SafetyRuleConfiguration
from app.models.workflow import CorrectiveAction
from app.schemas.api import (
    ContractorCreateRequest,
    SafetyRuleCreateRequest,
    SiteCreateRequest,
    SiteUpdateRequest,
    ZoneCreateRequest,
)
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Construction Sites & Safety Rules"])


@router.get("/sites")
def list_sites(
    search: str | None = None,
    status_filter: str | None = None,
    _current: AuthenticatedUser = Depends(require_permission("site:read")),
    db: Session = Depends(get_db),
):
    q = db.query(ConstructionSite)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(ConstructionSite.name.ilike(term) | ConstructionSite.location.ilike(term) | ConstructionSite.code.ilike(term))
    if status_filter:
        q = q.filter(ConstructionSite.status == status_filter)
    sites = q.order_by(ConstructionSite.created_at.desc()).all()

    result = []
    for s in sites:
        zones_count = db.query(ConstructionZone).filter(ConstructionZone.site_id == s.id).count()
        inspections_count = db.query(Inspection).filter(Inspection.site_id == s.id).count()
        unresolved_hazards = (
            db.query(Hazard)
            .filter(Hazard.site_id == s.id, Hazard.review_status.in_(["pending_review", "confirmed", "needs_clarification"]))
            .count()
        )
        open_actions = (
            db.query(CorrectiveAction)
            .filter(CorrectiveAction.site_id == s.id, CorrectiveAction.status != "closed_verified")
            .count()
        )
        result.append(
            {
                "id": s.id,
                "name": s.name,
                "code": s.code,
                "location": s.location,
                "country": s.country,
                "description": s.description,
                "status": s.status,
                "is_synthetic_demo": s.is_synthetic_demo,
                "created_at": s.created_at,
                "zones_count": zones_count,
                "inspections_count": inspections_count,
                "unresolved_hazards_count": unresolved_hazards,
                "open_actions_count": open_actions,
            }
        )
    return result


@router.post("/sites", status_code=status.HTTP_201_CREATED)
def create_site(
    payload: SiteCreateRequest,
    current: AuthenticatedUser = Depends(require_permission("site:write")),
    db: Session = Depends(get_db),
):
    code_norm = payload.code.strip().upper()
    if db.query(ConstructionSite).filter(ConstructionSite.code == code_norm).first():
        raise HTTPException(status_code=400, detail=f"Site code '{code_norm}' already exists")

    site = ConstructionSite(
        name=payload.name.strip(),
        code=code_norm,
        location=payload.location.strip(),
        country=payload.country.strip(),
        description=payload.description.strip(),
        status=payload.status,
        is_synthetic_demo=payload.is_synthetic_demo,
        created_by=current.user.id,
    )
    db.add(site)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="site_created",
        entity_type="construction_site",
        entity_id=site.id,
        action="create",
        new_state={"name": site.name, "code": site.code},
    )
    db.commit()
    db.refresh(site)
    return site


@router.get("/sites/{site_id}")
def get_site_detail(
    site_id: str,
    _current: AuthenticatedUser = Depends(require_permission("site:read")),
    db: Session = Depends(get_db),
):
    site = db.query(ConstructionSite).filter(ConstructionSite.id == site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Construction site not found")
    zones = db.query(ConstructionZone).filter(ConstructionZone.site_id == site.id).order_by(ConstructionZone.name).all()
    contractors = db.query(Contractor).filter(Contractor.site_id == site.id).order_by(Contractor.company_name).all()
    rules = db.query(SafetyRuleConfiguration).filter(SafetyRuleConfiguration.site_id == site.id).all()
    inspections = (
        db.query(Inspection).filter(Inspection.site_id == site.id).order_by(Inspection.created_at.desc()).limit(25).all()
    )
    hazards = db.query(Hazard).filter(Hazard.site_id == site.id).order_by(Hazard.created_at.desc()).limit(25).all()
    actions = (
        db.query(CorrectiveAction).filter(CorrectiveAction.site_id == site.id).order_by(CorrectiveAction.created_at.desc()).limit(25).all()
    )
    return {
        "site": site,
        "zones": zones,
        "contractors": contractors,
        "safety_rules": rules,
        "inspections": inspections,
        "hazards": hazards,
        "corrective_actions": actions,
    }


@router.patch("/sites/{site_id}")
def update_site(
    site_id: str,
    payload: SiteUpdateRequest,
    current: AuthenticatedUser = Depends(require_permission("site:write")),
    db: Session = Depends(get_db),
):
    site = db.query(ConstructionSite).filter(ConstructionSite.id == site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Construction site not found")
    for field in ("name", "location", "country", "description", "status"):
        val = getattr(payload, field)
        if val is not None:
            setattr(site, field, val)
    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="site_updated",
        entity_type="construction_site",
        entity_id=site.id,
        action="update",
    )
    db.commit()
    db.refresh(site)
    return site


@router.post("/sites/{site_id}/zones", status_code=status.HTTP_201_CREATED)
def create_zone(
    site_id: str,
    payload: ZoneCreateRequest,
    current: AuthenticatedUser = Depends(require_permission("site:write")),
    db: Session = Depends(get_db),
):
    if not db.query(ConstructionSite).filter(ConstructionSite.id == site_id).first():
        raise HTTPException(status_code=404, detail="Construction site not found")
    zone = ConstructionZone(
        site_id=site_id,
        name=payload.name.strip(),
        level_or_area=payload.level_or_area.strip(),
        ppe_required=payload.ppe_required.strip(),
        risk_profile=payload.risk_profile,
        supervisor_id=payload.supervisor_id,
    )
    db.add(zone)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="zone_created",
        entity_type="construction_zone",
        entity_id=zone.id,
        action="create",
        new_state={"site_id": site_id, "name": zone.name},
    )
    db.commit()
    db.refresh(zone)
    return zone


@router.post("/sites/{site_id}/contractors", status_code=status.HTTP_201_CREATED)
def create_contractor(
    site_id: str,
    payload: ContractorCreateRequest,
    current: AuthenticatedUser = Depends(require_permission("site:write")),
    db: Session = Depends(get_db),
):
    if not db.query(ConstructionSite).filter(ConstructionSite.id == site_id).first():
        raise HTTPException(status_code=404, detail="Construction site not found")
    contractor = Contractor(
        site_id=site_id,
        company_name=payload.company_name.strip(),
        trade_specialty=payload.trade_specialty.strip(),
        contact_name=payload.contact_name.strip(),
        contact_phone=payload.contact_phone.strip(),
        contact_email=payload.contact_email.strip(),
    )
    db.add(contractor)
    db.commit()
    db.refresh(contractor)
    return contractor


@router.get("/rules")
def list_safety_rules(
    site_id: str | None = None,
    _current: AuthenticatedUser = Depends(require_permission("site:read")),
    db: Session = Depends(get_db),
):
    q = db.query(SafetyRuleConfiguration)
    if site_id:
        q = q.filter((SafetyRuleConfiguration.site_id == site_id) | (SafetyRuleConfiguration.site_id.is_(None)))
    return q.order_by(SafetyRuleConfiguration.created_at.desc()).all()


@router.post("/rules", status_code=status.HTTP_201_CREATED)
def create_safety_rule(
    payload: SafetyRuleCreateRequest,
    current: AuthenticatedUser = Depends(require_permission("rule:write")),
    db: Session = Depends(get_db),
):
    if payload.site_id and not db.query(ConstructionSite).filter(ConstructionSite.id == payload.site_id).first():
        raise HTTPException(status_code=404, detail="Target site not found")

    rule = SafetyRuleConfiguration(
        site_id=payload.site_id,
        name=payload.name.strip(),
        version=payload.version,
        is_active=True,
        risk_matrix_json=payload.risk_matrix_json,
        inspection_categories_json=payload.inspection_categories_json,
        disclaimer_text=payload.disclaimer_text
        or "Configurable demonstration risk matrix for decision support only. Not an officially certified safety standard.",
    )
    db.add(rule)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="safety_rule_created",
        entity_type="safety_rule",
        entity_id=rule.id,
        action="create",
        new_state={"name": rule.name, "site_id": payload.site_id},
    )
    db.commit()
    db.refresh(rule)
    return rule
