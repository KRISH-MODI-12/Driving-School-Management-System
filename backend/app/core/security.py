"""Password hashing and JWT access/refresh token utilities."""

import logging
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import HTTPException, status
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.redis_client import get_redis_client, is_redis_strict

logger = logging.getLogger("drivex.security")

_REVOKED_ACCESS_JTIS: dict[str, int] = {}
_REVOKED_LOCK = threading.Lock()


def revoke_access_token_jti(jti: str, exp_timestamp: int | None = None) -> None:
    """Record a logged-out access token JTI until its natural expiration."""
    now_ts = int(datetime.now(timezone.utc).timestamp())
    exp_ts = exp_timestamp if exp_timestamp is not None else now_ts + 3600
    ttl_seconds = max(1, exp_ts - now_ts)

    client = get_redis_client()
    if client is not None:
        key = f"{get_settings().REDIS_KEY_PREFIX}revoked:jti:{jti}"
        try:
            client.set(key, "1", ex=ttl_seconds)
            return
        except RedisError as exc:
            logger.error("Redis JWT revocation write failed (%s).", type(exc).__name__)
            if is_redis_strict():
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Authentication security store is temporarily unavailable.",
                ) from exc

    with _REVOKED_LOCK:
        expired = [k for k, v in _REVOKED_ACCESS_JTIS.items() if v <= now_ts]
        for k in expired:
            del _REVOKED_ACCESS_JTIS[k]
        _REVOKED_ACCESS_JTIS[jti] = exp_ts


def is_access_token_revoked(jti: str | None) -> bool:
    if not jti:
        return False

    client = get_redis_client()
    if client is not None:
        key = f"{get_settings().REDIS_KEY_PREFIX}revoked:jti:{jti}"
        try:
            return bool(client.exists(key))
        except RedisError as exc:
            logger.error("Redis JWT revocation check failed (%s).", type(exc).__name__)
            if is_redis_strict():
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Authentication security store is temporarily unavailable.",
                ) from exc

    now_ts = int(datetime.now(timezone.utc).timestamp())
    with _REVOKED_LOCK:
        exp_ts = _REVOKED_ACCESS_JTIS.get(jti)
        if exp_ts is None:
            return False
        if exp_ts <= now_ts:
            del _REVOKED_ACCESS_JTIS[jti]
            return False
        return True


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def create_access_token(subject: str, role: str, extra_claims: dict[str, Any] | None = None) -> tuple[str, datetime]:
    """Create a short-lived JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return token, expires_at


def create_refresh_token(subject: str) -> tuple[str, str, datetime]:
    """Create a long-lived JWT refresh token and return (token, jti, expires_at)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    jti = str(uuid.uuid4())
    payload: dict[str, Any] = {
        "sub": subject,
        "type": "refresh",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return token, jti, expires_at


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT token."""
    settings = get_settings()
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
