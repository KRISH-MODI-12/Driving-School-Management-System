"""Phase 12.5 live PostgreSQL 16 integration and concurrency tests (isolated DB)."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.database import get_db
from app.main import app
from app.models.instructor import (
    EmploymentStatus,
    Instructor,
    InstructorAvailability,
)
from app.models.user import User, UserRole
from app.models.vehicle import FuelType, TransmissionType, Vehicle, VehicleCategory, VehicleStatus
from app.services.auth_service import hash_password

PG_URL = os.environ.get("DRIVEX_PG_E2E_URL", "")

pytestmark = pytest.mark.skipif(
    not PG_URL,
    reason="Set DRIVEX_PG_E2E_URL to run live PostgreSQL 16 integration tests.",
)


@pytest.fixture()
def pg_client(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("DATABASE_URL", PG_URL)
    get_settings.cache_clear()
    engine = create_engine(PG_URL, pool_pre_ping=True)
    SessionPG = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    # Clean all tables in isolated PostgreSQL DB while keeping Alembic schema intact
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename != 'alembic_version'"
            )
        ).fetchall()
        if rows:
            tbls = ", ".join(f'"{r[0]}"' for r in rows)
            conn.execute(text(f"TRUNCATE TABLE {tbls} RESTART IDENTITY CASCADE"))

    def _override_db():
        db = SessionPG()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    try:
        with TestClient(app) as c:
            yield c, SessionPG
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def _login(client: TestClient, email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def test_postgresql_end_to_end_workflows_and_concurrent_bookings(pg_client) -> None:
    client, SessionPG = pg_client

    # 1. Seed Admin + Instructor + Vehicle + Availability directly in PostgreSQL
    with SessionPG() as db:
        adm = User(
            email="pg.admin@drivex.app",
            full_name="PG Admin",
            password_hash=hash_password("AdminPass!123"),
            role=UserRole.ADMIN,
            is_active=True,
        )
        ins_u = User(
            email="pg.inst@drivex.app",
            full_name="PG Instructor",
            password_hash=hash_password("InstrPass!123"),
            role=UserRole.INSTRUCTOR,
            is_active=True,
        )
        db.add_all([adm, ins_u])
        db.flush()
        ins = Instructor(
            instructor_code="INS-PG-01",
            user_id=ins_u.id,
            full_name="PG Instructor",
            email="pg.inst@drivex.app",
            phone="9876500555",
            licence_number="GJ01-PG-5555",
            licence_expiry=date(2030, 1, 1),
            qualified_vehicles=["car", "two_wheeler"],
            employment_status=EmploymentStatus.ACTIVE,
        )
        db.add(ins)
        db.flush()
        for wd in range(7):
            db.add(
                InstructorAvailability(
                    instructor_id=ins.id,
                    day_of_week=wd,
                    start_time=time(7, 0),
                    end_time=time(20, 0),
                    is_working_day=True,
                )
            )
        veh = Vehicle(
            vehicle_code="VEH-PG-01",
            registration_number="GJ01PG0001",
            brand="Maruti",
            model="Swift",
            manufacturing_year=2024,
            category=VehicleCategory.CAR,
            transmission_type=TransmissionType.MANUAL,
            fuel_type=FuelType.PETROL,
            seating_capacity=5,
            status=VehicleStatus.ACTIVE,
        )
        db.add(veh)
        db.commit()
        ins_id, veh_id = ins.id, veh.id

    # 2. Student self-registration + profile linking + JWT refresh rotation
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "pg.student@drivex.app",
            "full_name": "PG Student",
            "phone": "9876543999",
            "password": "StudentPass!123",
        },
    )
    assert reg.status_code == 201, reg.text

    adm_tokens = _login(client, "pg.admin@drivex.app", "AdminPass!123")
    ins_tokens = _login(client, "pg.inst@drivex.app", "InstrPass!123")
    stud_tokens = _login(client, "pg.student@drivex.app", "StudentPass!123")
    adm_h = {"Authorization": f"Bearer {adm_tokens['access_token']}"}
    ins_h = {"Authorization": f"Bearer {ins_tokens['access_token']}"}
    stud_h = {"Authorization": f"Bearer {stud_tokens['access_token']}"}

    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": stud_tokens["refresh_token"]})
    assert ref.status_code == 200
    assert client.get("/api/v1/dashboards/admin", headers=stud_h).status_code == 403

    # 3. Course CRUD, enrollment, renewal, upgrade
    c_new = client.post(
        "/api/v1/courses",
        headers=adm_h,
        json={
            "code": "PG_PRO",
            "name": "PG Pro Car",
            "vehicle_type": "car",
            "base_fee_inr": 11500,
            "lessons_count": 22,
            "lesson_duration_minutes": 45,
            "includes_rto": True,
            "validity_days": 120,
        },
    )
    assert c_new.status_code == 201, c_new.text
    pro_id = c_new.json()["id"]

    courses = client.get("/api/v1/courses", headers=stud_h).json()
    car_learner = next(c for c in courses if c["code"] == "CAR_LEARNER")
    enr = client.post(f"/api/v1/courses/{car_learner['id']}/enroll", headers=stud_h)
    assert enr.status_code == 201, enr.text
    enr_id = enr.json()["id"]
    assert client.post(f"/api/v1/courses/enrollments/{enr_id}/renew", headers=stud_h).status_code == 200
    upg = client.post(
        f"/api/v1/courses/enrollments/{enr_id}/upgrade",
        headers=stud_h,
        json={"target_course_id": pro_id},
    )
    assert upg.status_code == 200
    assert upg.json()["course_code"] == "PG_PRO"

    # 4. Instructor assignment, practical assessment, announcements & AI report
    stu_list = client.get("/api/v1/students", headers=adm_h).json()["items"]
    stu_id = stu_list[0]["id"]
    assert (
        client.post(
            f"/api/v1/instructors/{ins_id}/assign-student",
            headers=adm_h,
            json={"student_id": stu_id, "vehicle_category": "car"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/progress/assessments",
            headers=ins_h,
            json={
                "student_id": stu_id,
                "skill_name": "Clutch & Lane Control",
                "rating": "competent",
                "notes": "Verified on PostgreSQL 16.",
            },
        ).status_code
        == 201
    )
    rep = client.get("/api/v1/learning/ai-report", headers=stud_h)
    assert rep.status_code == 200
    assert rep.json()["overall_driving_score"] == 88.0
    assert rep.json()["ai_vs_instructor"]["latest_instructor_remarks"] == "Verified on PostgreSQL 16."

    # 5. Concurrent Booking Requests (PostgreSQL SELECT ... FOR UPDATE)
    start_iso = (
        (datetime.now(timezone.utc) + timedelta(days=2))
        .replace(hour=10, minute=0, second=0, microsecond=0)
        .isoformat()
    )

    def _try_book(_i: int) -> int:
        r = client.post(
            "/api/v1/bookings",
            headers=adm_h,
            json={
                "student_id": stu_id,
                "enrollment_id": enr_id,
                "instructor_id": ins_id,
                "vehicle_id": veh_id,
                "start_time": start_iso,
            },
        )
        return r.status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(_try_book, range(4)))

    assert statuses.count(201) == 1, f"Expected exactly 1 booking win under concurrency, got {statuses}"
    assert all(s in (201, 409) for s in statuses), f"Unexpected status codes: {statuses}"

    # 6. SQLite backup endpoint cleanly rejects PostgreSQL (does not touch SQLite)
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        client.post("/api/v1/admin/backups", headers=adm_h)
