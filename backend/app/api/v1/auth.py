from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import AuthenticatedUser, get_current_user, require_permission
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models.auth import Role, RolePermission, User
from app.schemas.api import (
    CreateUserRequest,
    LoginRequest,
    PreferencesUpdateRequest,
    TokenResponse,
    UpdateUserRequest,
    UserSummary,
)
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Authentication & Users"])


def _to_user_summary(user: User, perms: list[str] | None = None) -> UserSummary:
    role_name = user.role.name if user.role else "Unknown"
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=role_name,
        job_title=user.job_title,
        preferred_language=user.preferred_language,
        is_active=user.is_active,
        permissions=perms if perms is not None else [],
    )


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission))
        .filter(User.email == payload.email.lower().strip())
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled")

    perms = sorted({rp.permission.code for rp in user.role.role_permissions})
    token = create_access_token(subject=user.id, role=user.role.name)
    record_audit_event(
        db,
        actor_user_id=user.id,
        event_type="user_login",
        entity_type="user",
        entity_id=user.id,
        action="login",
    )
    db.commit()
    return TokenResponse(access_token=token, user=_to_user_summary(user, perms))


@router.get("/auth/me", response_model=UserSummary)
def get_me(current: AuthenticatedUser = Depends(get_current_user)):
    return _to_user_summary(current.user, sorted(current.permissions))


@router.patch("/auth/me/preferences", response_model=UserSummary)
def update_my_preferences(
    payload: PreferencesUpdateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current.user.preferred_language = payload.preferred_language
    db.commit()
    db.refresh(current.user)
    return _to_user_summary(current.user, sorted(current.permissions))


@router.get("/roles")
def list_roles(_current: AuthenticatedUser = Depends(get_current_user), db: Session = Depends(get_db)):
    roles = (
        db.query(Role)
        .options(joinedload(Role.role_permissions).joinedload(RolePermission.permission))
        .order_by(Role.name)
        .all()
    )
    return [
        {
            "id": r.id,
            "name": r.name,
            "description": r.description,
            "permissions": sorted(rp.permission.code for rp in r.role_permissions),
        }
        for r in roles
    ]


@router.get("/users")
def list_users(
    role: str | None = None,
    _current: AuthenticatedUser = Depends(require_permission("site:read")),
    db: Session = Depends(get_db),
):
    q = db.query(User).options(joinedload(User.role))
    if role:
        q = q.join(Role, User.role_id == Role.id).filter(Role.name == role)
    users = q.order_by(User.full_name).all()
    return [_to_user_summary(u) for u in users]


@router.post("/users", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: CreateUserRequest,
    current: AuthenticatedUser = Depends(require_permission("user:write")),
    db: Session = Depends(get_db),
):
    email_norm = payload.email.lower().strip()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=400, detail="Email address already registered")
    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail=f"Unknown role '{payload.role_name}'")

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=role.id,
        job_title=payload.job_title,
        preferred_language=payload.preferred_language,
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="user_created",
        entity_type="user",
        entity_id=user.id,
        action="create",
        new_state={"email": user.email, "role": role.name},
    )
    db.commit()
    db.refresh(user)
    return _to_user_summary(user)


@router.patch("/users/{user_id}", response_model=UserSummary)
def update_user(
    user_id: str,
    payload: UpdateUserRequest,
    current: AuthenticatedUser = Depends(require_permission("role:manage")),
    db: Session = Depends(get_db),
):
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    prev = {"role": user.role.name, "is_active": user.is_active}
    if payload.role_name is not None:
        role = db.query(Role).filter(Role.name == payload.role_name).first()
        if not role:
            raise HTTPException(status_code=400, detail=f"Unknown role '{payload.role_name}'")
        user.role_id = role.id
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.job_title is not None:
        user.job_title = payload.job_title
    if payload.preferred_language is not None:
        user.preferred_language = payload.preferred_language

    db.flush()
    db.refresh(user)
    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="user_updated",
        entity_type="user",
        entity_id=user.id,
        action="update",
        previous_state=prev,
        new_state={"role": user.role.name, "is_active": user.is_active},
    )
    db.commit()
    return _to_user_summary(user)
