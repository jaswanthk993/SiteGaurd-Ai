from dataclasses import dataclass
from typing import Set
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.auth import Role, RolePermission, User


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthenticatedUser:
    user: User
    role_name: str
    permissions: Set[str]


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials missing",
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")

    user = (
        db.query(User)
        .options(joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission))
        .filter(User.id == user_id)
        .first()
    )
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account inactive or missing")

    perms = {rp.permission.code for rp in user.role.role_permissions}
    return AuthenticatedUser(user=user, role_name=user.role.name, permissions=perms)


def require_permission(permission_code: str):
    def _guard(current: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if permission_code not in current.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission_code}",
            )
        return current

    return _guard


def require_roles(*role_names: str):
    allowed = set(role_names)

    def _guard(current: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if current.role_name not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current.role_name}' is not authorized for this operation",
            )
        return current

    return _guard
