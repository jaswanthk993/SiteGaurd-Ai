from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.v1.evidence import store_evidence_bytes
from app.core.deps import AuthenticatedUser, require_permission
from app.database.session import get_db
from app.models.auth import User
from app.models.operations import EvidenceFile, Hazard
from app.models.sites import ConstructionSite, ConstructionZone
from app.models.workflow import ActionAssignment, CorrectiveAction, FollowUpEvent, VerificationRecord
from app.orchestration.engine import ORCHESTRATOR
from app.schemas.api import (
    AssignActionRequest,
    CloseActionRequest,
    ProposeActionRequest,
    UpdateActionStatusRequest,
)
from app.services.audit_service import create_notification, notify_roles, record_audit_event

router = APIRouter(tags=["Corrective Actions & Verification"])


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _serialize_action(a: CorrectiveAction, db: Session, site_map: dict, zone_map: dict, user_map: dict) -> dict:
    assignment = (
        db.query(ActionAssignment)
        .filter(ActionAssignment.action_id == a.id, ActionAssignment.is_active.is_(True))
        .first()
    )
    latest_ver = (
        db.query(VerificationRecord)
        .filter(VerificationRecord.action_id == a.id)
        .order_by(VerificationRecord.created_at.desc())
        .first()
    )
    now = datetime.now(timezone.utc)
    is_overdue = a.status not in ("closed_verified",) and _ensure_utc(a.due_date) < now
    return {
        "id": a.id,
        "action_code": a.action_code,
        "hazard_id": a.hazard_id,
        "site_id": a.site_id,
        "site_name": site_map.get(a.site_id, "Unknown"),
        "zone_id": a.zone_id,
        "zone_name": zone_map.get(a.zone_id, "General") if a.zone_id else "General",
        "title": a.title,
        "description": a.description,
        "responsible_role": a.responsible_role,
        "priority": a.priority,
        "status": "overdue" if (is_overdue and a.status in ("assigned", "in_progress")) else a.status,
        "is_overdue": is_overdue,
        "due_date": a.due_date,
        "assigned_to_user_id": assignment.assigned_to_user_id if assignment else None,
        "assigned_to_name": user_map.get(assignment.assigned_to_user_id) if assignment else None,
        "latest_verification_outcome": latest_ver.outcome if latest_ver else None,
        "latest_reviewer_decision": latest_ver.reviewer_decision if latest_ver else None,
        "is_synthetic_demo": a.is_synthetic_demo,
        "created_at": a.created_at,
        "closed_at": a.closed_at,
    }


@router.get("/actions")
def list_actions(
    site_id: str | None = None,
    status_filter: str | None = None,
    priority: str | None = None,
    overdue_only: bool = False,
    _current: AuthenticatedUser = Depends(require_permission("action:read")),
    db: Session = Depends(get_db),
):
    q = db.query(CorrectiveAction)
    if site_id:
        q = q.filter(CorrectiveAction.site_id == site_id)
    if priority:
        q = q.filter(CorrectiveAction.priority == priority)
    actions = q.order_by(CorrectiveAction.created_at.desc()).all()
    site_map = {s.id: s.name for s in db.query(ConstructionSite).all()}
    zone_map = {z.id: z.name for z in db.query(ConstructionZone).all()}
    user_map = {u.id: u.full_name for u in db.query(User).all()}
    items = [_serialize_action(a, db, site_map, zone_map, user_map) for a in actions]
    if status_filter:
        items = [i for i in items if i["status"] == status_filter]
    if overdue_only:
        items = [i for i in items if i["is_overdue"]]
    return items


@router.post("/actions/propose/{hazard_id}")
def propose_action_for_hazard(
    hazard_id: str,
    payload: ProposeActionRequest | None = None,
    _current: AuthenticatedUser = Depends(require_permission("action:propose")),
    db: Session = Depends(get_db),
):
    hz = db.query(Hazard).filter(Hazard.id == hazard_id).first()
    if not hz:
        raise HTTPException(status_code=404, detail="Hazard not found")
    if hz.review_status != "confirmed":
        raise HTTPException(status_code=400, detail="Hazard must be human-confirmed before proposing a corrective action")
    ex = ORCHESTRATOR.run_action_proposal(
        db,
        hazard_id=hazard_id,
        custom_description=payload.custom_description if payload else None,
        idempotency_key=f"propose-action-{hazard_id}",
    )
    return {"execution_id": ex.id, "status": ex.status, "output": ex.output_payload_json}


@router.get("/actions/{action_id}")
def get_action_detail(
    action_id: str,
    _current: AuthenticatedUser = Depends(require_permission("action:read")),
    db: Session = Depends(get_db),
):
    action = db.query(CorrectiveAction).filter(CorrectiveAction.id == action_id).first()
    if not action:
        raise HTTPException(status_code=404, detail="Corrective action not found")
    hazard = db.query(Hazard).filter(Hazard.id == action.hazard_id).first()
    orig_ev = (
        db.query(EvidenceFile).filter(EvidenceFile.id == hazard.primary_evidence_id).first()
        if hazard and hazard.primary_evidence_id
        else None
    )
    corr_evs = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.corrective_action_id == action.id)
        .order_by(EvidenceFile.created_at.desc())
        .all()
    )
    assignments = db.query(ActionAssignment).filter(ActionAssignment.action_id == action.id).order_by(ActionAssignment.assigned_at.desc()).all()
    followups = db.query(FollowUpEvent).filter(FollowUpEvent.action_id == action.id).order_by(FollowUpEvent.created_at.desc()).all()
    verifications = (
        db.query(VerificationRecord)
        .filter(VerificationRecord.action_id == action.id)
        .order_by(VerificationRecord.created_at.desc())
        .all()
    )
    site_map = {s.id: s.name for s in db.query(ConstructionSite).all()}
    zone_map = {z.id: z.name for z in db.query(ConstructionZone).all()}
    user_map = {u.id: u.full_name for u in db.query(User).all()}

    return {
        "action": _serialize_action(action, db, site_map, zone_map, user_map),
        "raw_action": action,
        "hazard": hazard,
        "original_evidence": (
            {
                "id": orig_ev.id,
                "evidence_code": orig_ev.evidence_code,
                "original_filename": orig_ev.original_filename,
                "mime_type": orig_ev.mime_type,
                "file_url": f"/api/v1/evidence/{orig_ev.id}/file",
            }
            if orig_ev
            else None
        ),
        "corrective_evidence_files": [
            {
                "id": e.id,
                "evidence_code": e.evidence_code,
                "original_filename": e.original_filename,
                "mime_type": e.mime_type,
                "created_at": e.created_at,
                "file_url": f"/api/v1/evidence/{e.id}/file",
            }
            for e in corr_evs
        ],
        "assignments": [
            {
                "id": a.id,
                "assigned_to_user_id": a.assigned_to_user_id,
                "assigned_to_name": user_map.get(a.assigned_to_user_id, "Unknown"),
                "assigned_by_name": user_map.get(a.assigned_by_user_id, "Unknown"),
                "assigned_at": a.assigned_at,
                "is_active": a.is_active,
                "notes": a.notes,
            }
            for a in assignments
        ],
        "follow_ups": followups,
        "verifications": verifications,
    }


@router.post("/actions/{action_id}/assign")
def assign_action(
    action_id: str,
    payload: AssignActionRequest,
    current: AuthenticatedUser = Depends(require_permission("action:assign")),
    db: Session = Depends(get_db),
):
    action = db.query(CorrectiveAction).filter(CorrectiveAction.id == action_id).first()
    if not action:
        raise HTTPException(status_code=404, detail="Corrective action not found")
    if action.status == "closed_verified":
        raise HTTPException(status_code=400, detail="Closed actions cannot be reassigned")
    assignee = db.query(User).filter(User.id == payload.assigned_to_user_id, User.is_active.is_(True)).first()
    if not assignee:
        raise HTTPException(status_code=404, detail="Target supervisor user not found or inactive")
    if assignee.role and assignee.role.name not in ("Supervisor", "Safety Manager", "Administrator"):
        raise HTTPException(status_code=400, detail=f"Role '{assignee.role.name}' cannot be assigned corrective actions")

    for old in db.query(ActionAssignment).filter(ActionAssignment.action_id == action.id, ActionAssignment.is_active.is_(True)).all():
        old.is_active = False

    db.add(
        ActionAssignment(
            action_id=action.id,
            assigned_to_user_id=assignee.id,
            assigned_by_user_id=current.user.id,
            is_active=True,
            notes=payload.notes.strip(),
        )
    )
    if payload.due_date:
        action.due_date = payload.due_date
    action.approved_by = current.user.id
    action.approved_at = datetime.now(timezone.utc)
    action.status = "assigned"

    db.add(
        FollowUpEvent(
            action_id=action.id,
            event_type="status_update",
            message=f"Action approved and assigned to {assignee.full_name}.",
            triggered_by="user",
            created_by_user_id=current.user.id,
        )
    )
    create_notification(
        db,
        recipient_user_id=assignee.id,
        event_type="corrective_action_assigned",
        title=f"Action Assigned: {action.action_code}",
        message=f"You have been assigned '{action.title}' (Priority: {action.priority.upper()}, Due: {action.due_date.strftime('%Y-%m-%d %H:%M UTC')}).",
        entity_type="corrective_action",
        entity_id=action.id,
    )
    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="action_assigned",
        entity_type="corrective_action",
        entity_id=action.id,
        action="assign",
        new_state={"assigned_to": assignee.id, "status": "assigned"},
    )
    db.commit()
    return {"action_id": action.id, "status": action.status, "assigned_to": assignee.full_name}


@router.patch("/actions/{action_id}/status")
def update_action_progress(
    action_id: str,
    payload: UpdateActionStatusRequest,
    current: AuthenticatedUser = Depends(require_permission("action:execute")),
    db: Session = Depends(get_db),
):
    action = db.query(CorrectiveAction).filter(CorrectiveAction.id == action_id).first()
    if not action:
        raise HTTPException(status_code=404, detail="Corrective action not found")
    if action.status in ("closed_verified",):
        raise HTTPException(status_code=400, detail="Closed actions cannot be reopened via status update")
    if action.status == "proposed":
        raise HTTPException(status_code=400, detail="Action must be approved and assigned before starting progress")
    action.status = payload.status
    db.add(
        FollowUpEvent(
            action_id=action.id,
            event_type="status_update",
            message=f"{current.user.full_name}: {payload.progress_note.strip()}",
            triggered_by="user",
            created_by_user_id=current.user.id,
        )
    )
    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="action_status_updated",
        entity_type="corrective_action",
        entity_id=action.id,
        action="update_status",
        new_state={"status": action.status},
    )
    db.commit()
    return {"action_id": action.id, "status": action.status}


@router.post("/actions/follow-up-sweep")
def run_followup_sweep(
    current: AuthenticatedUser = Depends(require_permission("action:read")),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    soon = now + timedelta(hours=12)
    open_actions = (
        db.query(CorrectiveAction)
        .filter(CorrectiveAction.status.in_(["assigned", "in_progress", "overdue", "verification_rejected", "inconclusive"]))
        .all()
    )
    overdue_count = 0
    approaching_count = 0
    for a in open_actions:
        due = _ensure_utc(a.due_date)
        if due < now:
            overdue_count += 1
            if a.status != "overdue":
                a.status = "overdue"
            recent_alert = (
                db.query(FollowUpEvent)
                .filter(
                    FollowUpEvent.action_id == a.id,
                    FollowUpEvent.event_type == "overdue_alert",
                    FollowUpEvent.created_at >= now - timedelta(hours=6),
                )
                .first()
            )
            if not recent_alert:
                db.add(
                    FollowUpEvent(
                        action_id=a.id,
                        event_type="overdue_alert",
                        message=f"SLA exceeded (due {due.strftime('%Y-%m-%d %H:%M UTC')}). Escalation required.",
                        triggered_by="agent",
                    )
                )
                notify_roles(
                    db,
                    role_names=["Safety Manager", "Supervisor"],
                    event_type="corrective_action_overdue",
                    title=f"Overdue Action: {a.action_code}",
                    message=f"Corrective action '{a.title}' is overdue and lacks verified closure.",
                    entity_type="corrective_action",
                    entity_id=a.id,
                )
        elif due <= soon:
            approaching_count += 1
            notify_roles(
                db,
                role_names=["Supervisor"],
                event_type="corrective_action_approaching_deadline",
                title=f"Deadline Approaching: {a.action_code}",
                message=f"Action '{a.title}' is due within 12 hours.",
                entity_type="corrective_action",
                entity_id=a.id,
            )

    record_audit_event(
        db,
        actor_user_id=current.user.id,
        actor_agent_name="CorrectiveActionAgent",
        event_type="followup_sweep_completed",
        entity_type="system",
        entity_id="followup-sweep",
        action="sweep",
        new_state={"overdue_flagged": overdue_count, "approaching_flagged": approaching_count},
    )
    db.commit()
    return {"overdue_flagged": overdue_count, "approaching_deadline_flagged": approaching_count}


@router.post("/actions/{action_id}/submit-evidence")
async def submit_corrective_evidence(
    action_id: str,
    file: UploadFile = File(...),
    supervisor_notes: str = Form(""),
    current: AuthenticatedUser = Depends(require_permission("evidence:write")),
    db: Session = Depends(get_db),
):
    if current.role_name not in ("Supervisor", "Safety Manager", "Administrator"):
        raise HTTPException(
            status_code=403,
            detail="Only Supervisors or Safety Managers may submit corrective remediation evidence",
        )
    action = db.query(CorrectiveAction).filter(CorrectiveAction.id == action_id).first()
    if not action:
        raise HTTPException(status_code=404, detail="Corrective action not found")
    if action.status == "proposed":
        raise HTTPException(status_code=400, detail="Action must be approved and assigned before corrective evidence can be verified")
    if action.status == "closed_verified":
        raise HTTPException(status_code=400, detail="Action is already closed and verified")

    raw = await file.read()
    corr_ev = store_evidence_bytes(
        db,
        raw_bytes=raw,
        original_filename=file.filename or "corrective_proof.jpg",
        uploaded_by=current.user.id,
        purpose="corrective_proof",
        hazard_id=action.hazard_id,
        corrective_action_id=action.id,
        provenance_notes=f"Corrective evidence submitted by {current.user.full_name}. Notes: {supervisor_notes}",
    )
    db.add(
        FollowUpEvent(
            action_id=action.id,
            event_type="status_update",
            message=f"Corrective evidence {corr_ev.evidence_code} uploaded by {current.user.full_name}.",
            triggered_by="user",
            created_by_user_id=current.user.id,
        )
    )
    notify_roles(
        db,
        role_names=["Safety Manager", "Reviewer"],
        event_type="new_evidence_submitted",
        title=f"Corrective Evidence Submitted ({action.action_code})",
        message=f"{current.user.full_name} uploaded corrective evidence {corr_ev.evidence_code}.",
        entity_type="corrective_action",
        entity_id=action.id,
    )
    db.commit()

    ver_exec = ORCHESTRATOR.run_verification(
        db,
        action_id=action.id,
        corrective_evidence_id=corr_ev.id,
        supervisor_notes=supervisor_notes,
    )
    return {
        "action_id": action.id,
        "corrective_evidence_id": corr_ev.id,
        "verification_execution_id": ver_exec.id,
        "verification_output": ver_exec.output_payload_json,
    }


@router.post("/actions/{action_id}/close")
def close_action_human_gate(
    action_id: str,
    payload: CloseActionRequest,
    current: AuthenticatedUser = Depends(require_permission("action:close")),
    db: Session = Depends(get_db),
):
    action = db.query(CorrectiveAction).filter(CorrectiveAction.id == action_id).first()
    if not action:
        raise HTTPException(status_code=404, detail="Corrective action not found")

    latest_ver = (
        db.query(VerificationRecord)
        .filter(VerificationRecord.action_id == action.id)
        .order_by(VerificationRecord.created_at.desc())
        .first()
    )
    if not latest_ver:
        raise HTTPException(
            status_code=400,
            detail="Cannot close action without submitted corrective evidence and a verification record.",
        )

    if payload.decision == "closure_approved":
        if latest_ver.outcome == "REJECTED":
            raise HTTPException(
                status_code=400,
                detail="Cannot approve closure when latest verification outcome is REJECTED. Request new evidence.",
            )
        if latest_ver.outcome == "INCONCLUSIVE" and not payload.override_inconclusive:
            raise HTTPException(
                status_code=400,
                detail="Verification outcome is INCONCLUSIVE. Request clearer evidence or supply explicit safety-officer override.",
            )
        action.status = "closed_verified"
        action.closed_by = current.user.id
        action.closed_at = datetime.now(timezone.utc)
        action.closure_notes = payload.closure_notes.strip()
        latest_ver.reviewer_decision = "closure_approved"
        notif_event = "closure_approved"
    else:
        action.status = "closure_rejected"
        action.closure_notes = payload.closure_notes.strip()
        latest_ver.reviewer_decision = "closure_rejected"
        notif_event = "closure_rejected"

    latest_ver.reviewer_id = current.user.id
    latest_ver.reviewer_comments = payload.closure_notes.strip()
    latest_ver.decided_at = datetime.now(timezone.utc)

    db.add(
        FollowUpEvent(
            action_id=action.id,
            event_type="status_update",
            message=f"{current.user.full_name} decided {payload.decision}: {payload.closure_notes.strip()}",
            triggered_by="user",
            created_by_user_id=current.user.id,
        )
    )
    notify_roles(
        db,
        role_names=["Supervisor", "Site Inspector"],
        event_type=notif_event,
        title=f"Action {action.action_code}: {payload.decision.replace('_', ' ').title()}",
        message=payload.closure_notes.strip(),
        entity_type="corrective_action",
        entity_id=action.id,
    )
    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type=notif_event,
        entity_type="corrective_action",
        entity_id=action.id,
        action="close",
        new_state={"status": action.status, "decision": payload.decision},
    )
    db.commit()
    return {"action_id": action.id, "status": action.status, "reviewer_decision": latest_ver.reviewer_decision}
