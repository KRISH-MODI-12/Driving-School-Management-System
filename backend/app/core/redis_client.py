"""Shared Redis client management with fail-closed production semantics."""

import logging
import threading

import redis
from fastapi import HTTPException, status

from app.core.config import get_settings

logger = logging.getLogger("drivex.redis")

_REDIS_LOCK = threading.Lock()
_CACHED_URL: str | None = None
_CACHED_CLIENT: redis.Redis | None = None


def reset_redis_client_cache() -> None:
    """Clear cached Redis client (used when settings change in tests)."""
    global _CACHED_URL, _CACHED_CLIENT
    with _REDIS_LOCK:
        if _CACHED_CLIENT is not None:
            try:
                _CACHED_CLIENT.close()
            except Exception:
                pass
        _CACHED_URL = None
        _CACHED_CLIENT = None


def is_redis_strict() -> bool:
    settings = get_settings()
    return bool(settings.REDIS_REQUIRED or settings.APP_ENV != "development")


def get_redis_client() -> redis.Redis | None:
    """
    Return a configured Redis client, or None in development when REDIS_URL is unset.
    In production or when REDIS_REQUIRED=True, missing REDIS_URL fails closed with HTTP 503.
    """
    global _CACHED_URL, _CACHED_CLIENT
    settings = get_settings()
    url = settings.REDIS_URL.strip()
    if not url:
        if is_redis_strict():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Security state service is not configured.",
            )
        return None

    with _REDIS_LOCK:
        if _CACHED_CLIENT is not None and _CACHED_URL == url:
            return _CACHED_CLIENT
        client = redis.Redis.from_url(
            url,
            socket_connect_timeout=settings.REDIS_CONNECTION_TIMEOUT,
            socket_timeout=settings.REDIS_CONNECTION_TIMEOUT,
            decode_responses=True,
        )
        _CACHED_URL = url
        _CACHED_CLIENT = client
        return client


def verify_redis_startup() -> None:
    """Validate Redis connectivity at startup when required."""
    if not is_redis_strict():
        return
    client = get_redis_client()
    if client is None:
        raise RuntimeError("REDIS_URL must be configured when Redis is required.")
    try:
        if not client.ping():
            raise RuntimeError("Redis ping failed.")
    except Exception as exc:
        # Never log REDIS_URL or credentials
        logger.error("Redis startup verification failed (%s).", type(exc).__name__)
        raise RuntimeError(f"Redis startup verification failed: {type(exc).__name__}") from exc
