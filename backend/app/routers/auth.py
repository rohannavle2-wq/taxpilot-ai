"""Auth routes: register, login, refresh, me, profile update, demo session."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.deps import audit, client_ip, current_user
from app.models import User
from app.schemas import LoginIn, RefreshIn, RegisterIn, TokenOut, UserOut, UserUpdate
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    password_problems,
    rate_limit,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _issue(user: User) -> TokenOut:
    return TokenOut(
        access_token=create_access_token(user.id, user.role),
        refresh_token=create_refresh_token(user.id),
        expires_in=settings.access_token_minutes * 60,
    )


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    ip = client_ip(request)
    rate_limit(f"register:{ip}", 5)
    problems = password_problems(payload.password)
    if problems:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Password needs {', '.join(problems)}.",
        )
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with that email already exists")

    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        business_name=(payload.business_name or "").strip() or None,
        gstin=payload.gstin or None,
        state_code=payload.state_code,
        role="owner",
    )
    db.add(user)
    db.flush()
    audit(db, user=user, action="create", entity="user", entity_id=user.id, ip=ip)
    db.commit()
    db.refresh(user)
    return _issue(user)


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    ip = client_ip(request)
    rate_limit(f"login:{ip}", settings.rate_limit_auth_per_minute)
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        # Same message either way — no account enumeration.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is disabled")
    audit(db, user=user, action="login", entity="user", entity_id=user.id, ip=ip)
    db.commit()
    return _issue(user)


@router.post("/refresh", response_model=TokenOut)
def refresh(payload: RefreshIn, db: Session = Depends(get_db)) -> TokenOut:
    claims = decode_token(payload.refresh_token, "refresh")
    user = db.get(User, claims.get("sub"))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session is no longer valid")
    return _issue(user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)) -> User:
    return user


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: UserUpdate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> User:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    audit(db, user=user, action="update", entity="user", entity_id=user.id, payload=payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(user)
    return user


@router.post("/demo", response_model=TokenOut)
def demo_session(request: Request, db: Session = Depends(get_db)) -> TokenOut:
    """Sign in to the read/write demo workspace seeded with realistic data.

    Exists so a preview can be explored without registering. It is a normal
    account row (role owner) and is clearly labelled DEMO in the UI.
    """
    from app.seed import ensure_demo_user

    rate_limit(f"demo:{client_ip(request)}", 10)
    user = ensure_demo_user(db)
    return _issue(user)
