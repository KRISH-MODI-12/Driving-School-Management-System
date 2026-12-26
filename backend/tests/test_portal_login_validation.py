"""Regression tests for strict portal role validation on /api/v1/auth/login."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.models.user import RefreshToken, User, UserRole
from app.services.auth_service import hash_password


def _seed_portal_users(db_session) -> dict[str, tuple[str, str]]:
    accounts = {
        "admin": ("portal.admin@drivex.app", "PortalAdmin!2026", UserRole.ADMIN),
        "instructor": ("portal.instructor@drivex.app", "PortalInst!2026", UserRole.INSTRUCTOR),
        "student": ("portal.student@drivex.app", "PortalStu!2026", UserRole.STUDENT),
    }
    for _key, (email, pw, role) in accounts.items():
        if db_session.scalar(select(User).where(User.email == email)) is None:
            db_session.add(
                User(
                    email=email,
                    full_name=f"Portal {role.value.title()}",
                    password_hash=hash_password(pw),
                    role=role,
                    is_active=True,
                )
            )
    db_session.commit()
    return {k: (v[0], v[1]) for k, v in accounts.items()}


def test_matching_portal_logins_succeed(client: TestClient, db_session) -> None:
    accounts = _seed_portal_users(db_session)
    for role in ("admin", "instructor", "student"):
        email, pw = accounts[role]
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": pw, "portal_role": role},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["user"]["role"] == role
        assert "access_token" in data
        assert "refresh_token" in data


def test_mismatched_portal_logins_rejected_without_issuing_tokens(client: TestClient, db_session) -> None:
    accounts = _seed_portal_users(db_session)
    mismatches = [
        ("instructor", "admin"),
        ("student", "admin"),
        ("student", "instructor"),
        ("admin", "instructor"),
        ("admin", "student"),
        ("instructor", "student"),
    ]

    before_rt_count = db_session.scalar(select(func.count(RefreshToken.id))) or 0

    for actual_role, selected_portal in mismatches:
        email, pw = accounts[actual_role]
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": pw, "portal_role": selected_portal},
        )
        assert resp.status_code == 403, f"Expected 403 for {actual_role} on {selected_portal}, got {resp.status_code}"
        body = resp.json()
        assert body["detail"] == "This account does not belong to the selected portal."
        assert "access_token" not in body
        assert "refresh_token" not in body
        assert actual_role not in body["detail"].lower()

    after_rt_count = db_session.scalar(select(func.count(RefreshToken.id))) or 0
    assert after_rt_count == before_rt_count


def test_invalid_password_rejected_on_portal_login(client: TestClient, db_session) -> None:
    accounts = _seed_portal_users(db_session)
    email, _ = accounts["admin"]
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPassword!999", "portal_role": "admin"},
    )
    assert resp.status_code == 401


def test_invalid_portal_role_value_rejected(client: TestClient, db_session) -> None:
    accounts = _seed_portal_users(db_session)
    email, pw = accounts["student"]
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": pw, "portal_role": "superadmin"},
    )
    assert resp.status_code == 422


def test_refresh_token_unaffected_by_subsequent_mismatched_portal_attempt(client: TestClient, db_session) -> None:
    accounts = _seed_portal_users(db_session)
    inst_email, inst_pw = accounts["instructor"]

    # Valid instructor portal login issues a working refresh token
    ok_resp = client.post(
        "/api/v1/auth/login",
        json={"email": inst_email, "password": inst_pw, "portal_role": "instructor"},
    )
    assert ok_resp.status_code == 200
    rt = ok_resp.json()["refresh_token"]

    # Mismatched attempt on admin portal fails with 403 and creates no new refresh token
    bad_resp = client.post(
        "/api/v1/auth/login",
        json={"email": inst_email, "password": inst_pw, "portal_role": "admin"},
    )
    assert bad_resp.status_code == 403

    # Original valid instructor refresh token still rotates cleanly
    rot_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
    assert rot_resp.status_code == 200
    assert rot_resp.json()["user"]["role"] == "instructor"
