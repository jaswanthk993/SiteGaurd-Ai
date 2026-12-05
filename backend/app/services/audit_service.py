from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models.governance import AuditEvent, Notification
from app.models.auth import Role, User


def record_audit_event(
    db: Session,
    *,
    event_type: str,
    entity_type: str,
    entity_id: str,
    action: str,
    actor_user_id: Optional[str] = None,
    actor_agent_name: Optional[str] = None,
    previous_state: Optional[Dict[str, Any]] = None,
    new_state: Optional[Dict[str, Any]] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> AuditEvent:
    event = AuditEvent(
        actor_user_id=actor_user_id,
        actor_agent_name=actor_agent_name,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=str(entity_id),
        action=action,
        previous_state_json=previous_state or {},
        new_state_json=new_state or {},
        metadata_json=metadata or {},
    )
    db.add(event)
    db.flush()
    return event


def create_notification(
    db: Session,
    *,
    recipient_user_id: str,
    event_type: str,
    title: str,
    message: str,
    entity_type: str = "",
    entity_id: str = "",
) -> Notification:
    notif = Notification(
        recipient_user_id=recipient_user_id,
        event_type=event_type,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id else "",
    )
    db.add(notif)
    db.flush()
    return notif


def notify_roles(
    db: Session,
    *,
    role_names: list[str],
    event_type: str,
    title: str,
    message: str,
    entity_type: str = "",
    entity_id: str = "",
) -> int:
    users = (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .filter(Role.name.in_(role_names), User.is_active.is_(True))
        .all()
    )
    count = 0
    for user in users:
        create_notification(
            db,
            recipient_user_id=user.id,
            event_type=event_type,
            title=title,
            message=message,
            entity_type=entity_type,
            entity_id=entity_id,
        )
        count += 1
    return count
