from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
from statistics import median
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import AuthenticatedUser, require_permission
from app.database.session import get_db
from app.models.governance import AgentExecution, AgentToolInvocation, AuditEvent, Notification
from app.models.operations import Hazard, Inspection, RiskAssessment
from app.models.sites import ConstructionSite
from app.models.workflow import CorrectiveAction, VerificationRecord
from app.orchestration.engine import ORCHESTRATOR
from app.reporting.pdf_service import ReportingService
from app.schemas.api import GenerateReportRequest
from app.services.audit_service import record_audit_event
from app.vision.pipeline import VisionPipeline

router = APIRouter(tags=["Agents, Analytics, Notifications & Reports"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    settings = get_settings()
    db_ok = True
    try:
        db.query(ConstructionSite).count()
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "environment": settings.env,
        "demo_login_enabled": settings.env.lower() != "production",
        "database": "connected" if db_ok else "error",
        "vision": VisionPipeline().get_status(),
    }


@router.get("/dashboard/analytics")
def get_dashboard_analytics(
    _current: AuthenticatedUser = Depends(require_permission("site:read")),
    db: Session = Depends(get_db),
):
    sites = db.query(ConstructionSite).all()
    inspections = db.query(Inspection).all()
    hazards = db.query(Hazard).options(joinedload(Hazard.risk_assessment)).all()
    actions = db.query(CorrectiveAction).all()
    verifications = db.query(VerificationRecord).all()
    executions = db.query(AgentExecution).order_by(AgentExecution.created_at.desc()).limit(15).all()
    audits = db.query(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(15).all()

    now = datetime.now(timezone.utc)

    def _utc(dt: datetime) -> datetime:
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    confirmed_hazards = [h for h in hazards if h.review_status == "confirmed"]
    high_priority_unresolved = [
        h
        for h in hazards
        if h.review_status in ("pending_review", "confirmed", "needs_clarification")
        and h.risk_assessment
        and h.risk_assessment.severity_level in ("high", "critical")
        and not any(a.hazard_id == h.id and a.status == "closed_verified" for a in actions)
    ]

    open_actions = [a for a in actions if a.status != "closed_verified"]
    overdue_actions = [a for a in open_actions if _utc(a.due_date) < now or a.status == "overdue"]
    awaiting_verification = [a for a in actions if a.status == "awaiting_verification"]
    verified_closures = [a for a in actions if a.status == "closed_verified"]
    repeat_hazards = [h for h in hazards if h.is_repeat_hazard]

    # Median hours to action creation & verified closure (from real DB timestamps)
    action_hours = []
    hz_map = {h.id: h for h in hazards}
    for a in actions:
        h = hz_map.get(a.hazard_id)
        if h:
            delta_h = (_utc(a.created_at) - _utc(h.created_at)).total_seconds() / 3600.0
            if delta_h >= 0:
                action_hours.append(delta_h)

    closure_hours = []
    for a in verified_closures:
        if a.closed_at:
            delta_h = (_utc(a.closed_at) - _utc(a.created_at)).total_seconds() / 3600.0
            if delta_h >= 0:
                closure_hours.append(delta_h)

    hazard_dist = Counter(h.category for h in hazards)
    severity_dist = Counter(h.risk_assessment.severity_level for h in hazards if h.risk_assessment)
    action_status_dist = Counter(
        ("overdue" if (_utc(a.due_date) < now and a.status in ("assigned", "in_progress")) else a.status)
        for a in actions
    )
    ver_outcome_dist = Counter(v.outcome for v in verifications)
    insp_by_day = Counter(i.inspected_at.strftime("%Y-%m-%d") for i in inspections)
    repeat_by_cat = Counter(h.category for h in repeat_hazards)

    site_perf = []
    for s in sites:
        s_hz = [h for h in hazards if h.site_id == s.id]
        s_act = [a for a in actions if a.site_id == s.id]
        site_perf.append(
            {
                "site_id": s.id,
                "site_name": s.name,
                "inspections": sum(1 for i in inspections if i.site_id == s.id),
                "hazards": len(s_hz),
                "open_actions": sum(1 for a in s_act if a.status != "closed_verified"),
                "verified_closures": sum(1 for a in s_act if a.status == "closed_verified"),
                "is_synthetic_demo": s.is_synthetic_demo,
            }
        )

    synthetic_count = sum(1 for s in sites if s.is_synthetic_demo)
    pilot_count = len(sites) - synthetic_count

    assigned_actions = sum(
        1 for a in actions if a.status in ("assigned", "in_progress", "overdue", "awaiting_verification", "verification_rejected", "inconclusive", "closed_verified", "closure_rejected")
    )
    confirmed_with_deadline = sum(
        1 for h in confirmed_hazards if any(a.hazard_id == h.id and a.due_date is not None for a in actions)
    )
    societal_indicators = {
        "hazard_to_owner_assignment_rate_pct": round((assigned_actions / len(actions) * 100), 1) if actions else 0.0,
        "confirmed_hazards_with_deadlines_pct": (
            round((confirmed_with_deadline / len(confirmed_hazards) * 100), 1) if confirmed_hazards else 0.0
        ),
        "overdue_corrective_actions_count": len(overdue_actions),
        "overdue_action_rate_pct": round((len(overdue_actions) / len(open_actions) * 100), 1) if open_actions else 0.0,
        "verified_closure_rate_pct": round((len(verified_closures) / len(actions) * 100), 1) if actions else 0.0,
        "repeat_hazard_frequency_pct": round((len(repeat_hazards) / len(hazards) * 100), 1) if hazards else 0.0,
        "median_time_to_action_hours": round(median(action_hours), 2) if action_hours else None,
        "median_time_to_closure_hours": round(median(closure_hours), 2) if closure_hours else None,
        "data_scope": "synthetic_demonstration" if synthetic_count > 0 and pilot_count == 0 else ("mixed" if synthetic_count > 0 else "operational_pilot"),
    }

    return {
        "data_provenance": {
            "has_synthetic_demo_data": synthetic_count > 0,
            "synthetic_sites_count": synthetic_count,
            "operational_sites_count": pilot_count,
            "note": (
                "Metrics include synthetic demonstration records clearly marked with DEMO badges."
                if synthetic_count > 0
                else "All metrics reflect operational records."
            ),
        },
        "societal_impact_indicators": societal_indicators,
        "kpis": {
            "total_sites": len(sites),
            "total_inspections": len(inspections),
            "total_potential_hazards": len(hazards),
            "confirmed_findings": len(confirmed_hazards),
            "high_priority_unresolved": len(high_priority_unresolved),
            "open_corrective_actions": len(open_actions),
            "overdue_corrective_actions": len(overdue_actions),
            "actions_awaiting_verification": len(awaiting_verification),
            "verified_closures": len(verified_closures),
            "repeat_hazards": len(repeat_hazards),
            "repeat_hazard_frequency_pct": round((len(repeat_hazards) / len(hazards) * 100), 1) if hazards else 0.0,
            "median_time_to_action_hours": round(median(action_hours), 2) if action_hours else None,
            "median_time_to_closure_hours": round(median(closure_hours), 2) if closure_hours else None,
        },
        "charts": {
            "hazard_distribution": [{"name": k.replace("_", " "), "value": v} for k, v in hazard_dist.items()],
            "severity_distribution": [
                {"name": lvl, "value": severity_dist.get(lvl, 0)} for lvl in ("low", "moderate", "high", "critical")
            ],
            "action_status_distribution": [{"name": k.replace("_", " "), "value": v} for k, v in action_status_dist.items()],
            "inspection_activity": [{"date": d, "count": insp_by_day[d]} for d in sorted(insp_by_day.keys())],
            "repeat_hazard_trends": [{"category": k.replace("_", " "), "count": v} for k, v in repeat_by_cat.items()],
            "site_comparison": site_perf,
            "verification_outcomes": [{"name": k, "value": v} for k, v in ver_outcome_dist.items()],
        },
        "overdue_actions": [
            {
                "id": a.id,
                "action_code": a.action_code,
                "title": a.title,
                "priority": a.priority,
                "due_date": a.due_date,
                "status": a.status,
            }
            for a in overdue_actions[:10]
        ],
        "recent_events": [
            {
                "id": e.id,
                "event_type": e.event_type,
                "entity_type": e.entity_type,
                "entity_id": e.entity_id,
                "action": e.action,
                "actor": e.actor_agent_name or (e.actor_user_id[:8] if e.actor_user_id else "system"),
                "created_at": e.created_at,
            }
            for e in audits
        ],
        "recent_agent_executions": [
            {
                "id": x.id,
                "agent_name": x.agent_name,
                "trigger_type": x.trigger_type,
                "status": x.status,
                "retry_count": x.retry_count,
                "created_at": x.created_at,
            }
            for x in executions
        ],
    }


@router.get("/agents/metrics")
def get_agent_metrics(
    _current: AuthenticatedUser = Depends(require_permission("agent:read")),
    db: Session = Depends(get_db),
):
    execs = db.query(AgentExecution).all()
    tools = db.query(AgentToolInvocation).all()
    successful_execs = sum(1 for x in execs if x.status in ("completed", "awaiting_human_approval"))
    failed_execs = sum(1 for x in execs if x.status == "failed")
    durations = [
        int((x.completed_at - x.started_at).total_seconds() * 1000)
        for x in execs
        if x.started_at and x.completed_at
    ]
    successful_tools = sum(1 for t in tools if t.status == "allowed_success")
    denied_tools = sum(1 for t in tools if t.status == "denied_unauthorized")
    validation_errors = sum(1 for t in tools if t.status == "validation_error")

    return {
        "total_executions": len(execs),
        "successful_executions": successful_execs,
        "failed_executions": failed_execs,
        "execution_success_rate_pct": round((successful_execs / len(execs) * 100), 1) if execs else 0.0,
        "mean_duration_ms": round(sum(durations) / len(durations), 1) if durations else None,
        "total_retries": sum(x.retry_count for x in execs),
        "total_tool_invocations": len(tools),
        "tool_success_rate_pct": round((successful_tools / len(tools) * 100), 1) if tools else 0.0,
        "unauthorized_tool_blocks": denied_tools,
        "validation_errors": validation_errors,
    }


@router.get("/agents/executions")
def list_agent_executions(
    agent_name: str | None = None,
    status_filter: str | None = None,
    _current: AuthenticatedUser = Depends(require_permission("agent:read")),
    db: Session = Depends(get_db),
):
    q = db.query(AgentExecution).options(joinedload(AgentExecution.tool_invocations))
    if agent_name:
        q = q.filter(AgentExecution.agent_name == agent_name)
    if status_filter:
        q = q.filter(AgentExecution.status == status_filter)
    execs = q.order_by(AgentExecution.created_at.desc()).limit(100).all()
    return [
        {
            "id": x.id,
            "workflow_id": x.workflow_id,
            "parent_execution_id": x.parent_execution_id,
            "agent_name": x.agent_name,
            "trigger_type": x.trigger_type,
            "target_entity_type": x.target_entity_type,
            "target_entity_id": x.target_entity_id,
            "status": x.status,
            "retry_count": x.retry_count,
            "error_message": x.error_message,
            "input_payload": x.input_payload_json,
            "output_payload": x.output_payload_json,
            "started_at": x.started_at,
            "completed_at": x.completed_at,
            "duration_ms": (
                int((x.completed_at - x.started_at).total_seconds() * 1000)
                if x.started_at and x.completed_at
                else None
            ),
            "created_at": x.created_at,
            "tool_invocations": [
                {
                    "id": t.id,
                    "tool_name": t.tool_name,
                    "status": t.status,
                    "duration_ms": t.duration_ms,
                    "error_message": t.error_message,
                    "created_at": t.created_at,
                }
                for t in x.tool_invocations
            ],
        }
        for x in execs
    ]


@router.get("/agents/executions/{execution_id}")
def get_agent_execution(
    execution_id: str,
    _current: AuthenticatedUser = Depends(require_permission("agent:read")),
    db: Session = Depends(get_db),
):
    x = (
        db.query(AgentExecution)
        .options(joinedload(AgentExecution.tool_invocations))
        .filter(AgentExecution.id == execution_id)
        .first()
    )
    if not x:
        raise HTTPException(status_code=404, detail="Agent execution not found")
    return x


@router.post("/agents/executions/{execution_id}/retry")
def retry_failed_execution(
    execution_id: str,
    _current: AuthenticatedUser = Depends(require_permission("agent:retry")),
    db: Session = Depends(get_db),
):
    x = db.query(AgentExecution).filter(AgentExecution.id == execution_id).first()
    if not x:
        raise HTTPException(status_code=404, detail="Agent execution not found")
    if x.status != "failed":
        raise HTTPException(status_code=400, detail="Only failed executions can be retried")

    if x.trigger_type in ("process_inspection", "analyze_inspection_evidence") and x.target_entity_type == "inspection":
        res = ORCHESTRATOR.run_inspection_pipeline(db, inspection_id=x.target_entity_id)
        x.status = "cancelled"
        db.commit()
        return {"retried_from": execution_id, "result": res}
    if x.trigger_type == "propose_corrective_action" and x.target_entity_type == "hazard":
        new_ex = ORCHESTRATOR.run_action_proposal(db, hazard_id=x.target_entity_id)
        x.status = "cancelled"
        db.commit()
        return {"retried_from": execution_id, "new_execution_id": new_ex.id}
    raise HTTPException(status_code=400, detail="Unsupported execution trigger for automatic retry")


@router.get("/notifications")
def list_notifications(
    unread_only: bool = False,
    current: AuthenticatedUser = Depends(require_permission("site:read")),
    db: Session = Depends(get_db),
):
    q = db.query(Notification).filter(Notification.recipient_user_id == current.user.id)
    if unread_only:
        q = q.filter(Notification.is_read.is_(False))
    return q.order_by(Notification.created_at.desc()).limit(50).all()


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    current: AuthenticatedUser = Depends(require_permission("site:read")),
    db: Session = Depends(get_db),
):
    n = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.recipient_user_id == current.user.id)
        .first()
    )
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    n.read_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/notifications/read-all")
def mark_all_read(
    current: AuthenticatedUser = Depends(require_permission("site:read")),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    db.query(Notification).filter(
        Notification.recipient_user_id == current.user.id, Notification.is_read.is_(False)
    ).update({"is_read": True, "read_at": now})
    db.commit()
    return {"status": "ok"}


@router.get("/audit-events")
def list_audit_events(
    entity_type: str | None = None,
    limit: int = 100,
    _current: AuthenticatedUser = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    q = db.query(AuditEvent)
    if entity_type:
        q = q.filter(AuditEvent.entity_type == entity_type)
    return q.order_by(AuditEvent.created_at.desc()).limit(min(limit, 200)).all()


@router.get("/reports/types")
def get_report_types(_current: AuthenticatedUser = Depends(require_permission("report:generate"))):
    return {
        "report_types": [
            {"id": "inspection", "label": "Inspection Report", "requires_target": False},
            {"id": "corrective_action", "label": "Corrective Action Report", "requires_target": False},
            {"id": "verification", "label": "Verification Report", "requires_target": False},
            {"id": "site_summary", "label": "Site Safety Summary", "requires_target": False},
            {"id": "audit", "label": "Complete Audit Report", "requires_target": False},
        ]
    }


@router.post("/reports/generate")
def generate_report_pdf(
    payload: GenerateReportRequest,
    current: AuthenticatedUser = Depends(require_permission("report:generate")),
    db: Session = Depends(get_db),
):
    svc = ReportingService()
    try:
        filename, pdf_bytes = svc.generate_pdf(db, report_type=payload.report_type, target_id=payload.target_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    record_audit_event(
        db,
        actor_user_id=current.user.id,
        actor_agent_name="ReportingService",
        event_type="pdf_report_generated",
        entity_type="report",
        entity_id=payload.target_id or payload.report_type,
        action="generate_pdf",
        new_state={"report_type": payload.report_type, "filename": filename},
    )
    db.commit()
    return StreamingResponse(
        BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
