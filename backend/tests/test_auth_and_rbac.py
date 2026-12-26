"""Phase 1 tests: authentication, refresh-token rotation, logout, and RBAC."""

from fastapi.testclient import TestClient


def _login(client: TestClient, email: str, password: str) -> dict:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_student_registration_forces_student_role(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newlearner@drivex.app",
            "full_name": "New Learner",
            "phone": "9876543210",
            "password": "StrongPassword!1",
            "role": "admin",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["email"] == "newlearner@drivex.app"
    assert data["role"] == "student"
    assert "password_hash" not in data


def test_oversized_password_rejected_cleanly(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "longpass@drivex.app",
            "full_name": "Long Pass",
            "password": "A" * 80,
        },
    )
    assert resp.status_code == 422


def test_login_refresh_rotation_reuse_detection_and_logout(
    client: TestClient, seeded_users: dict
) -> None:
    tokens = _login(client, "student.test@drivex.app", "StudentPass!123")
    access_1 = tokens["access_token"]
    refresh_1 = tokens["refresh_token"]

    # /auth/me works with access token
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_1}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "student"

    # Refresh token rotation returns new pair
    ref_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert ref_resp.status_code == 200, ref_resp.text
    rotated = ref_resp.json()
    refresh_2 = rotated["refresh_token"]
    assert refresh_2 != refresh_1

    # Reusing the old refresh_1 must fail AND revoke refresh_2 (reuse detection)
    reuse_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reuse_resp.status_code == 401

    after_reuse_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert after_reuse_resp.status_code == 401

    # Re-login and logout revokes refresh token
    tokens_2 = _login(client, "student.test@drivex.app", "StudentPass!123")
    logout_resp = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": tokens_2["refresh_token"]},
        headers={"Authorization": f"Bearer {tokens_2['access_token']}"},
    )
    assert logout_resp.status_code == 204

    post_logout_ref = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens_2["refresh_token"]}
    )
    assert post_logout_ref.status_code == 401


def test_rbac_enforcement_across_roles(client: TestClient, seeded_users: dict) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")["access_token"]
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")["access_token"]
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")["access_token"]

    # Unauthenticated blocked
    assert client.get("/api/v1/dashboards/admin").status_code == 401
    assert client.get("/api/v1/admin/users").status_code == 401

    # Student can access student dashboard, blocked from instructor & admin
    assert client.get("/api/v1/dashboards/student", headers={"Authorization": f"Bearer {stud_tok}"}).status_code == 200
    assert client.get("/api/v1/dashboards/instructor", headers={"Authorization": f"Bearer {stud_tok}"}).status_code == 403
    assert client.get("/api/v1/dashboards/admin", headers={"Authorization": f"Bearer {stud_tok}"}).status_code == 403
    assert client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {stud_tok}"}).status_code == 403

    # Instructor can access instructor dashboard, blocked from admin
    assert client.get("/api/v1/dashboards/instructor", headers={"Authorization": f"Bearer {instr_tok}"}).status_code == 200
    assert client.get("/api/v1/dashboards/admin", headers={"Authorization": f"Bearer {instr_tok}"}).status_code == 403

    # Admin can access all dashboards, user management, and audit logs
    assert client.get("/api/v1/dashboards/admin", headers={"Authorization": f"Bearer {admin_tok}"}).status_code == 200
    users_resp = client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {admin_tok}"})
    assert users_resp.status_code == 200
    assert len(users_resp.json()) == 3

    audit_resp = client.get("/api/v1/admin/audit-logs", headers={"Authorization": f"Bearer {admin_tok}"})
    assert audit_resp.status_code == 200
    assert len(audit_resp.json()) >= 3

    # Backup endpoints must be admin-only
    assert client.get("/api/v1/admin/backups", headers={"Authorization": f"Bearer {stud_tok}"}).status_code == 403
    assert client.post("/api/v1/admin/backups", headers={"Authorization": f"Bearer {stud_tok}"}).status_code == 403
    assert client.get("/api/v1/admin/backups", headers={"Authorization": f"Bearer {instr_tok}"}).status_code == 403
    assert client.post("/api/v1/admin/backups", headers={"Authorization": f"Bearer {instr_tok}"}).status_code == 403
    assert client.get("/api/v1/admin/backups", headers={"Authorization": f"Bearer {admin_tok}"}).status_code == 200
