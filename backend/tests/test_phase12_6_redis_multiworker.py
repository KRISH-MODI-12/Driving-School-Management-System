"""Phase 12.6 tests: Multi-worker Redis JWT revocation, distributed rate limits, and fail-closed security."""

import os
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
import redis
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from redis.exceptions import ConnectionError as RedisConnectionError

from app.ai.mcq_provider import check_and_record_ai_rate_limit
from app.core.config import Settings, get_settings
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.redis_client import get_redis_client, reset_redis_client_cache
from app.core.security import _REVOKED_ACCESS_JTIS, is_access_token_revoked, revoke_access_token_jti
from app.models.user import User

REDIS_E2E_URL = os.environ.get("DRIVEX_REDIS_E2E_URL", "")

pytestmark = pytest.mark.skipif(
    not REDIS_E2E_URL,
    reason="Set DRIVEX_REDIS_E2E_URL to run live Redis multi-worker integration tests.",
)


@pytest.fixture()
def redis_env(monkeypatch):
    prefix = f"drivex_test_{int(time.time() * 1000)}:"
    monkeypatch.setenv("REDIS_URL", REDIS_E2E_URL)
    monkeypatch.setenv("REDIS_REQUIRED", "true")
    monkeypatch.setenv("REDIS_KEY_PREFIX", prefix)
    get_settings.cache_clear()
    reset_redis_client_cache()
    r = redis.from_url(REDIS_E2E_URL, decode_responses=True)
    try:
        yield r, prefix
    finally:
        keys = list(r.scan_iter(match=f"{prefix}*", count=500))
        if keys:
            r.delete(*keys)
        r.close()
        get_settings.cache_clear()
        reset_redis_client_cache()


def test_production_requires_redis_url() -> None:
    with pytest.raises(ValidationError):
        Settings(APP_ENV="production", SECRET_KEY="x" * 48, REDIS_URL="")


def test_multiworker_jwt_revocation_and_ttl(
    client: TestClient, seeded_users: dict[str, User], redis_env
) -> None:
    r, prefix = redis_env
    # Worker A logs in and logs out (revoking access JTI in Redis)
    login_a = client.post(
        "/api/v1/auth/login",
        json={"email": "student.test@drivex.app", "password": "StudentPass!123"},
    )
    assert login_a.status_code == 200
    tokens_a = login_a.json()

    logout_a = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {tokens_a['access_token']}"},
        json={"refresh_token": tokens_a["refresh_token"]},
    )
    assert logout_a.status_code == 204

    # Simulate Worker B with empty process-local revocation dict
    _REVOKED_ACCESS_JTIS.clear()
    me_b = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens_a['access_token']}"},
    )
    assert me_b.status_code == 401

    # Verify Redis TTL expiration behaviour
    revoke_access_token_jti("ttl-check-jti", int(time.time()) + 1)
    assert is_access_token_revoked("ttl-check-jti") is True
    assert r.ttl(f"{prefix}revoked:jti:ttl-check-jti") >= 0
    time.sleep(1.3)
    assert is_access_token_revoked("ttl-check-jti") is False


def test_refresh_token_reuse_detection_across_workers(
    client: TestClient, seeded_users: dict[str, User], redis_env
) -> None:
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "student.test@drivex.app", "password": "StudentPass!123"},
    ).json()
    old_refresh = login["refresh_token"]

    # Worker A rotates refresh token
    ref_a = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert ref_a.status_code == 200

    # Worker B attempts to reuse old refresh token -> rejected 401
    ref_b = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert ref_b.status_code == 401


def test_distributed_auth_and_ai_rate_limits_and_concurrency(redis_env) -> None:
    _r, _prefix = redis_env
    # Simulate Worker A and Worker B with two separate SlidingWindowRateLimiter instances sharing Redis
    worker_a = SlidingWindowRateLimiter(max_requests=3, window_seconds=30)
    worker_b = SlidingWindowRateLimiter(max_requests=3, window_seconds=30)

    class _FakeReq:
        class client:
            host = "10.0.0.5"

        class url:
            path = "/api/v1/auth/login"

    req = _FakeReq()
    worker_a.check(req)  # type: ignore[arg-type]
    worker_b.check(req)  # type: ignore[arg-type]
    worker_a.check(req)  # type: ignore[arg-type]
    with pytest.raises(HTTPException) as exc:
        worker_b.check(req)  # type: ignore[arg-type]
    assert exc.value.status_code == 429

    # Concurrent AI rate limit checks across threads -> exactly 5 allowed for max_per_hour=5
    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(lambda _i: check_and_record_ai_rate_limit(999, 5), range(10)))
    assert outcomes.count(True) == 5
    assert outcomes.count(False) == 5


def test_redis_disconnection_fails_closed_and_recovers(
    client: TestClient, seeded_users: dict[str, User], redis_env, monkeypatch
) -> None:
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "student.test@drivex.app", "password": "StudentPass!123"},
    ).json()

    # Simulate Redis disconnection while REDIS_REQUIRED=true
    class _BrokenRedis:
        @staticmethod
        def exists(_k):
            raise RedisConnectionError("Simulated Redis outage")

        @staticmethod
        def eval(*_args):
            raise RedisConnectionError("Simulated Redis outage")

    monkeypatch.setattr("app.core.security.get_redis_client", lambda: _BrokenRedis())
    monkeypatch.setattr("app.core.rate_limit.get_redis_client", lambda: _BrokenRedis())

    # Protected endpoint fails closed with 503 (never silently allows potentially revoked JWT)
    r_me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )
    assert r_me.status_code == 503

    # Auth rate-limited endpoint fails closed with 503
    r_login = client.post(
        "/api/v1/auth/login",
        json={"email": "student.test@drivex.app", "password": "StudentPass!123"},
    )
    assert r_login.status_code == 503

    # Recovery: restore real Redis client -> works again
    monkeypatch.setattr("app.core.security.get_redis_client", get_redis_client)
    monkeypatch.setattr("app.core.rate_limit.get_redis_client", get_redis_client)
    r_ok = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )
    assert r_ok.status_code == 200
