"""Distributed Redis-backed sliding-window rate limiter with development in-memory fallback."""

import logging
import threading
import time
import uuid
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.redis_client import get_redis_client, is_redis_strict

logger = logging.getLogger("drivex.rate_limit")

_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now_ms = tonumber(ARGV[1])
local cutoff_ms = tonumber(ARGV[2])
local max_req = tonumber(ARGV[3])
local ttl_ms = tonumber(ARGV[4])
local member = ARGV[5]

redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff_ms)
local count = redis.call('ZCARD', key)
if count >= max_req then
  return 0
end
redis.call('ZADD', key, now_ms, member)
redis.call('PEXPIRE', key, ttl_ms)
return 1
"""


class SlidingWindowRateLimiter:
    """Shared Redis sliding-window rate limiter with explicit dev-only in-memory fallback."""

    def __init__(self, max_requests: int = 20, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        route_path = request.url.path

        client = get_redis_client()
        if client is not None:
            settings = get_settings()
            rkey = f"{settings.REDIS_KEY_PREFIX}rl:auth:{client_ip}:{route_path}"
            now_ms = int(time.time() * 1000)
            window_ms = self.window_seconds * 1000
            cutoff_ms = now_ms - window_ms
            member = f"{now_ms}:{uuid.uuid4().hex[:8]}"
            try:
                allowed = client.eval(
                    _SLIDING_WINDOW_LUA,
                    1,
                    rkey,
                    now_ms,
                    cutoff_ms,
                    self.max_requests,
                    window_ms,
                    member,
                )
            except RedisError as exc:
                logger.error("Redis auth rate-limit check failed (%s).", type(exc).__name__)
                if is_redis_strict():
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Authentication rate-limit service is temporarily unavailable.",
                    ) from exc
            else:
                if int(allowed) == 0:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Too many authentication requests. Please wait and try again.",
                    )
                return

        key = (client_ip, route_path)
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            q = self._hits[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many authentication requests. Please wait and try again.",
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
        try:
            client = get_redis_client()
            if client is not None:
                prefix = f"{get_settings().REDIS_KEY_PREFIX}rl:auth:*"
                keys = list(client.scan_iter(match=prefix, count=200))
                if keys:
                    client.delete(*keys)
        except Exception:
            pass


auth_rate_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)


def enforce_auth_rate_limit(request: Request) -> None:
    """FastAPI dependency enforcing rate limits on auth endpoints."""
    auth_rate_limiter.check(request)
