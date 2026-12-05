from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional
import uuid
import bcrypt
import jwt

from app.core.config import get_settings


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(
    subject: str,
    role: str,
    extra_claims: Optional[Dict[str, Any]] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role,
        "iat": now,
        "exp": expire,
        "jti": str(uuid.uuid4()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_access_token(token: str) -> Dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.secret_key, algorithms=["HS256"])


def safe_resolve_storage_file(base_dir: Path, stored_filename: str) -> Path:
    """Resolve a stored filename strictly inside base_dir, blocking path traversal."""
    if not stored_filename or "/" in stored_filename or "\\" in stored_filename or ".." in stored_filename:
        raise ValueError("Invalid stored filename")
    base_resolved = base_dir.resolve()
    target = (base_resolved / stored_filename).resolve()
    if target.parent != base_resolved:
        raise ValueError("Path traversal attempt blocked")
    return target
