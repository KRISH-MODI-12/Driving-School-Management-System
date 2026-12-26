"""Phase 3 Security & Production Readiness Audit regression tests."""

from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.models.student import Student, StudentStatus


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def test_security_headers_present(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"


def test_expired_and_tampered_jwt_rejected(client: TestClient, seeded_users) -> None:
    settings = get_settings()
    expired_token = jwt.encode(
        {
            "sub": str(seeded_users["student"].id),
            "role": "student",
            "type": "access",
            "jti": "expired-jti",
            "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    r_exp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert r_exp.status_code == 401

    r_bad = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert r_bad.status_code == 401


def test_student_self_update_rejects_privileged_fields_and_idor(
    client: TestClient, db_session, seeded_users
) -> None:
    student_user = seeded_users["student"]
    st = Student(
        user_id=student_user.id,
        student_code="SEC-STU-1",
        qr_token="sec-qr-1",
        full_name="Sec Student",
        email=student_user.email,
        phone="9800000001",
        emergency_contact_name="Guardian",
        emergency_contact_phone="9800000002",
        status=StudentStatus.ACTIVE,
    )
    other_st = Student(
        student_code="SEC-STU-2",
        qr_token="sec-qr-2",
        full_name="Other Student",
        email="other.sec@drivex.app",
        phone="9800000003",
        emergency_contact_name="Guardian",
        emergency_contact_phone="9800000004",
        status=StudentStatus.ACTIVE,
    )
    db_session.add_all([st, other_st])
    db_session.commit()
    db_session.refresh(other_st)

    tokens = _login(client, "student.test@drivex.app", "StudentPass!123")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Mass assignment attempt on /students/me must be rejected (422)
    r_mass = client.patch(
        "/api/v1/students/me",
        json={"status": "completed", "email": "hacked@drivex.app"},
        headers=headers,
    )
    assert r_mass.status_code == 422

    # Permitted self-update succeeds
    r_ok = client.patch("/api/v1/students/me", json={"address": "Updated Safe Address"}, headers=headers)
    assert r_ok.status_code == 200
    assert r_ok.json()["address"] == "Updated Safe Address"

    # Student cannot read another student's profile (IDOR -> 403)
    r_idor = client.get(f"/api/v1/students/{other_st.id}", headers=headers)
    assert r_idor.status_code == 403


def test_production_settings_enforce_security_invariants() -> None:
    prod = Settings(
        APP_ENV="production",
        DEBUG=False,
        SECRET_KEY="A_VERY_LONG_RANDOM_PRODUCTION_SECRET_KEY_FOR_TESTING_ONLY_123456",
        REDIS_REQUIRED=True,
        REDIS_URL="redis://:pass@localhost:6379/0",
        DEMO_MODE=True,  # Must still be forced False in production
    )
    assert prod.is_demo_mode_enabled is False
