"""Tests for deterministic DEMO data seeding, idempotency, purge, and production separation."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.student import Student, StudentStatus
from app.models.user import User, UserRole
from app.services.demo_seed_service import (
    DEMO_DEFAULT_PASSWORD,
    DEMO_EMAIL_DOMAIN,
    purge_demo_data,
    seed_demo_data,
)


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_demo_seed_idempotent_and_reversible(db_session: Session, seeded_users) -> None:
    first = seed_demo_data(db_session)
    assert first["instructors_created"] == 8
    assert first["students_created"] == 100
    assert first["payments_created"] == 100
    assert first["bookings_created"] == 390
    assert first["assessments_created"] == 405

    # Second run creates zero duplicates and preserves seeded_users
    second = seed_demo_data(db_session)
    assert second["instructors_created"] == 0
    assert second["students_created"] == 0
    assert second["payments_created"] == 0

    demo_count = db_session.scalar(
        select(func.count(Student.id)).where(Student.student_code.like("DEMO-%"))
    )
    assert demo_count == 100

    # Purge removes only DEMO records and leaves real users intact
    purged = purge_demo_data(db_session)
    assert purged["students_deleted"] == 100
    assert purged["instructors_deleted"] == 8
    assert purged["users_deleted"] == 108

    remaining_users = db_session.scalars(select(User)).all()
    assert len(remaining_users) == 3
    assert all(u.email.endswith("@drivex.app") and not u.email.endswith(DEMO_EMAIL_DOMAIN) for u in remaining_users)


def test_demo_dashboards_rbac_and_prod_separation(
    client: TestClient, db_session: Session, seeded_users, monkeypatch
) -> None:
    seed_demo_data(db_session)

    admin_headers = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_headers = _login(client, f"demo.instructor.01@{DEMO_EMAIL_DOMAIN}", DEMO_DEFAULT_PASSWORD)
    stu_headers = _login(client, f"demo.student.001@{DEMO_EMAIL_DOMAIN}", DEMO_DEFAULT_PASSWORD)

    # Admin sees all 100+ students & analytics when DEMO_MODE is active (default in dev)
    admin_dash = client.get("/api/v1/dashboards/admin", headers=admin_headers)
    assert admin_dash.status_code == 200
    assert admin_dash.json()["metrics"]["registered_students"] == 100

    admin_analytics = client.get("/api/v1/dashboards/admin/analytics?range=6m", headers=admin_headers)
    assert admin_analytics.status_code == 200
    body = admin_analytics.json()
    assert sum(p["count"] for p in body["enrollment_trend"]) == 100
    assert len(body["instructor_performance"]) == 8

    # Instructor 01 sees 34, Instructor 02 sees 33, Instructor 03 sees 33, Instructor 04 sees 0
    instr_analytics = client.get("/api/v1/dashboards/instructor/analytics?range=6m", headers=instr_headers)
    assert instr_analytics.status_code == 200
    instr_data = instr_analytics.json()
    assert instr_data["assigned_students_count"] == 34
    assert sum(h["hours"] for h in instr_data["weekly_driving_hours"]) > 0

    instr2_headers = _login(client, f"demo.instructor.02@{DEMO_EMAIL_DOMAIN}", DEMO_DEFAULT_PASSWORD)
    instr3_headers = _login(client, f"demo.instructor.03@{DEMO_EMAIL_DOMAIN}", DEMO_DEFAULT_PASSWORD)
    instr4_headers = _login(client, f"demo.instructor.04@{DEMO_EMAIL_DOMAIN}", DEMO_DEFAULT_PASSWORD)
    assert client.get("/api/v1/dashboards/instructor/analytics?range=6m", headers=instr2_headers).json()["assigned_students_count"] == 33
    assert client.get("/api/v1/dashboards/instructor/analytics?range=6m", headers=instr3_headers).json()["assigned_students_count"] == 33
    assert client.get("/api/v1/dashboards/instructor/analytics?range=6m", headers=instr4_headers).json()["assigned_students_count"] == 0

    # Student sees own dashboard and is blocked from admin/instructor analytics
    stu_dash = client.get("/api/v1/dashboards/student", headers=stu_headers)
    assert stu_dash.status_code == 200
    assert stu_dash.json()["metrics"]["lessons_completed"] >= 1
    assert client.get("/api/v1/dashboards/admin/analytics", headers=stu_headers).status_code == 403
    assert client.get("/api/v1/dashboards/instructor/analytics", headers=stu_headers).status_code == 403

    # Production separation: when DEMO_MODE=false, demo records are excluded from admin analytics
    monkeypatch.setenv("DEMO_MODE", "false")
    get_settings.cache_clear()
    try:
        prod_dash = client.get("/api/v1/dashboards/admin", headers=admin_headers)
        assert prod_dash.status_code == 200
        assert prod_dash.json()["metrics"]["registered_students"] == 0
        assert prod_dash.json()["metrics"]["total_revenue_inr"] == 0.0

        prod_analytics = client.get("/api/v1/dashboards/admin/analytics?range=6m", headers=admin_headers)
        assert prod_analytics.status_code == 200
        assert sum(p["count"] for p in prod_analytics.json()["enrollment_trend"]) == 0
    finally:
        monkeypatch.delenv("DEMO_MODE", raising=False)
        get_settings.cache_clear()
