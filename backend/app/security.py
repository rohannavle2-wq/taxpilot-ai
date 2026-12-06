"""Password hashing, JWT issue/verify, RBAC helpers, rate limiting."""
from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Literal

import bcrypt
from fastapi import HTTPException, status
from jose import JWTError, jwt

from app.config import settings

Role = Literal["owner", "accountant", "viewer"]
ROLE_ORDER: dict[str, int] = {"viewer": 1, "accountant": 2, "owner": 3}


# --- passwords ---------------------------------------------------------------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def password_problems(password: str) -> list[str]:
    problems: list[str] = []
    if len(password) < 10:
        problems.append("at least 10 characters")
    if not any(c.isdigit() for c in password):
        problems.append("a digit")
    if not any(c.isalpha() for c in password):
        problems.append("a letter")
    return problems


# --- tokens ------------------------------------------------------------------
def _encode(sub: str, kind: str, ttl: timedelta, extra: dict | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,
        "typ": kind,
        "iat": int(now.timestamp()),
        "exp": int((now + ttl).timestamp()),
        "jti": uuid.uuid4().hex,
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: str, role: str) -> str:
    return _encode(user_id, "access", timedelta(minutes=settings.access_token_minutes), {"role": role})


def create_refresh_token(user_id: str) -> str:
    return _encode(user_id, "refresh", timedelta(days=settings.refresh_token_days))


def decode_token(token: str, expected: str = "access") -> dict:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc
    if payload.get("typ") != expected:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong token type")
    return payload


# --- RBAC --------------------------------------------------------------------
def require_role(user_role: str, minimum: str) -> None:
    if ROLE_ORDER.get(user_role, 0) < ROLE_ORDER.get(minimum, 99):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"Your role ({user_role}) cannot perform this action; needs {minimum}.",
        )


# --- in-process rate limiting -------------------------------------------------
# Single-process token bucket. For multi-worker deployments point this at Redis;
# noted in docs/architecture.md.
_buckets: dict[str, deque[float]] = defaultdict(deque)


def rate_limit(key: str, limit: int, window_seconds: int = 60) -> None:
    now = time.monotonic()
    bucket = _buckets[key]
    while bucket and now - bucket[0] > window_seconds:
        bucket.popleft()
    if len(bucket) >= limit:
        retry = max(1, int(window_seconds - (now - bucket[0])))
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many requests — please wait a moment and try again.",
            headers={"Retry-After": str(retry)},
        )
    bucket.append(now)


def reset_rate_limits() -> None:  # test helper
    _buckets.clear()
