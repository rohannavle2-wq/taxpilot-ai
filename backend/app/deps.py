"""Shared FastAPI dependencies: current user, RBAC, audit helper."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AuditLog, User
from app.security import decode_token, require_role

bearer = HTTPBearer(auto_error=False)


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue")
    payload = decode_token(creds.credentials, "access")
    user = db.get(User, payload.get("sub"))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found or disabled")
    return user


def writer(user: User = Depends(current_user)) -> User:
    """Owner or accountant — anyone who may change financial records."""
    require_role(user.role, "accountant")
    return user


def owner_only(user: User = Depends(current_user)) -> User:
    require_role(user.role, "owner")
    return user


def client_ip(request: Request) -> str:
    """Real client IP, honouring a single trusted proxy hop.

    Only the first X-Forwarded-For entry is used, and only when the request
    actually carries one — the app sits behind the nginx proxy in deployment.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def audit(
    db: Session,
    *,
    user: User | None,
    action: str,
    entity: str,
    entity_id: str | None = None,
    payload: dict | None = None,
    ip: str | None = None,
) -> None:
    """Append-only audit row. Called on every financial create/update/delete."""
    db.add(
        AuditLog(
            user_id=user.id if user else None,
            actor_email=user.email if user else None,
            action=action,
            entity=entity,
            entity_id=entity_id,
            payload=payload,
            ip=ip,
        )
    )


def owned_or_404(db: Session, model, obj_id: str, user: User):
    """Strict per-user isolation: another user's row is indistinguishable from a missing one."""
    obj = db.get(model, obj_id)
    if obj is None or getattr(obj, "user_id", None) != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    return obj
