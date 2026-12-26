"""Phase 5 tests: atomic booking, conflict prevention, cutoff, rescheduling, completion, RBAC, and concurrency."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models.user import User, UserRole


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _future_local_iso(days_ahead: int = 2, hour: int = 10, minute: int = 0) -> str:
    tz = ZoneInfo("Asia/Kolkata")
    target_date = datetime.now(tz).date() + timedelta(days=days_ahead)
    # Avoid Sunday (day 6) since default weekly schedule has Sunday off
    if target_date.weekday() == 6:
        target_date += timedelta(days=1)
    dt = datetime(target_date.year, target_date.month, target_date.day, hour, minute, tzinfo=tz)
    return dt.isoformat()


def _setup_booking_fixtures(client: TestClient, admin_tok: str) -> dict:
    courses = {
        c["code"]: c
        for c in client.get("/api/v1/courses", headers={"Authorization": f"Bearer {admin_tok}"}).json()
    }
    st1 = client.post(
        "/api/v1/students",
        json={
            "full_name": "Student One",
            "email": "student.test@drivex.app",
            "phone": "+919876501111",
            "emergency_contact_name": "Parent One",
            "emergency_contact_phone": "+919876501112",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    st2 = client.post(
        "/api/v1/students",
        json={
            "full_name": "Student Two",
            "email": "student2@drivex.app",
            "phone": "+919876502222",
            "emergency_contact_name": "Parent Two",
            "emergency_contact_phone": "+919876502223",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    enr1 = client.post(
        f"/api/v1/students/{st1['id']}/enrollments",
        json={"course_id": courses["CAR_LEARNER"]["id"]},
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    enr2 = client.post(
        f"/api/v1/students/{st2['id']}/enrollments",
        json={"course_id": courses["CAR_LEARNER"]["id"]},
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    inst1 = client.post(
        "/api/v1/instructors",
        json={
            "full_name": "Instructor One",
            "email": "instructor.test@drivex.app",
            "phone": "+919876503333",
            "licence_number": "GJ01-2020-111111",
            "licence_expiry": (date.today() + timedelta(days=365)).isoformat(),
            "qualified_vehicles": ["car"],
            "monthly_salary_inr": 30000,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    inst2 = client.post(
        "/api/v1/instructors",
        json={
            "full_name": "Instructor Two",
            "email": "inst2.book@drivex.app",
            "phone": "+919876504444",
            "licence_number": "GJ01-2020-222222",
            "licence_expiry": (date.today() + timedelta(days=365)).isoformat(),
            "qualified_vehicles": ["car"],
            "monthly_salary_inr": 30000,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    car1 = client.post(
        "/api/v1/vehicles",
        json={
            "registration_number": "GJ01BK0001",
            "brand": "Maruti",
            "model": "Swift",
            "manufacturing_year": 2024,
            "category": "car",
            "transmission_type": "manual",
            "fuel_type": "petrol",
            "seating_capacity": 4,
            "is_dual_control": True,
            "odometer_km": 1000,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    car2 = client.post(
        "/api/v1/vehicles",
        json={
            "registration_number": "GJ01BK0002",
            "brand": "Hyundai",
            "model": "i20",
            "manufacturing_year": 2024,
            "category": "car",
            "transmission_type": "manual",
            "fuel_type": "petrol",
            "seating_capacity": 4,
            "is_dual_control": True,
            "odometer_km": 1000,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    scooter = client.post(
        "/api/v1/vehicles",
        json={
            "registration_number": "GJ01SC9001",
            "brand": "Honda",
            "model": "Activa",
            "manufacturing_year": 2024,
            "category": "two_wheeler",
            "transmission_type": "automatic",
            "fuel_type": "petrol",
            "seating_capacity": 2,
            "is_dual_control": False,
            "odometer_km": 500,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    return {
        "st1": st1,
        "st2": st2,
        "enr1": enr1,
        "enr2": enr2,
        "inst1": inst1,
        "inst2": inst2,
        "car1": car1,
        "car2": car2,
        "scooter": scooter,
    }


def test_booking_creation_conflicts_leave_maintenance_and_rollback(
    client: TestClient, seeded_users: dict
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")
    fx = _setup_booking_fixtures(client, admin_tok)

    slot = _future_local_iso(days_ahead=3, hour=10, minute=0)

    # RBAC: Student cannot create booking
    assert (
        client.post(
            "/api/v1/bookings",
            json={
                "student_id": fx["st1"]["id"],
                "enrollment_id": fx["enr1"]["id"],
                "instructor_id": fx["inst1"]["id"],
                "vehicle_id": fx["car1"]["id"],
                "start_time": slot,
            },
            headers={"Authorization": f"Bearer {stud_tok}"},
        ).status_code
        == 403
    )

    # Category mismatch (scooter for car course) rejected & atomic rollback (0 bookings)
    assert (
        client.post(
            "/api/v1/bookings",
            json={
                "student_id": fx["st1"]["id"],
                "enrollment_id": fx["enr1"]["id"],
                "instructor_id": fx["inst1"]["id"],
                "vehicle_id": fx["scooter"]["id"],
                "start_time": slot,
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 400
    )
    assert (
        client.get("/api/v1/bookings", headers={"Authorization": f"Bearer {admin_tok}"}).json()[
            "total"
        ]
        == 0
    )

    # Break-time overlap (13:00-14:00) rejected
    break_slot = _future_local_iso(days_ahead=3, hour=13, minute=15)
    assert (
        client.post(
            "/api/v1/bookings",
            json={
                "student_id": fx["st1"]["id"],
                "enrollment_id": fx["enr1"]["id"],
                "instructor_id": fx["inst1"]["id"],
                "vehicle_id": fx["car1"]["id"],
                "start_time": break_slot,
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 400
    )

    # Valid booking succeeds (45 min from Car Learner)
    bk1 = client.post(
        "/api/v1/bookings",
        json={
            "student_id": fx["st1"]["id"],
            "enrollment_id": fx["enr1"]["id"],
            "instructor_id": fx["inst1"]["id"],
            "vehicle_id": fx["car1"]["id"],
            "start_time": slot,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert bk1.status_code == 201, bk1.text
    assert bk1.json()["duration_minutes"] == 45
    assert bk1.json()["booking_code"].startswith("BK-")

    # Student double booking rejected (409)
    assert (
        client.post(
            "/api/v1/bookings",
            json={
                "student_id": fx["st1"]["id"],
                "enrollment_id": fx["enr1"]["id"],
                "instructor_id": fx["inst2"]["id"],
                "vehicle_id": fx["car2"]["id"],
                "start_time": slot,
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 409
    )

    # Instructor double booking rejected (409)
    assert (
        client.post(
            "/api/v1/bookings",
            json={
                "student_id": fx["st2"]["id"],
                "enrollment_id": fx["enr2"]["id"],
                "instructor_id": fx["inst1"]["id"],
                "vehicle_id": fx["car2"]["id"],
                "start_time": slot,
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 409
    )

    # Vehicle double booking rejected (409)
    assert (
        client.post(
            "/api/v1/bookings",
            json={
                "student_id": fx["st2"]["id"],
                "enrollment_id": fx["enr2"]["id"],
                "instructor_id": fx["inst2"]["id"],
                "vehicle_id": fx["car1"]["id"],
                "start_time": slot,
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 409
    )

    # Approved instructor leave blocks booking on leave day
    leave_dt = datetime.fromisoformat(_future_local_iso(days_ahead=5, hour=10, minute=0))
    lv = client.post(
        f"/api/v1/instructors/{fx['inst2']['id']}/leaves",
        json={
            "start_date": leave_dt.date().isoformat(),
            "end_date": leave_dt.date().isoformat(),
            "reason": "Leave",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    client.patch(
        f"/api/v1/instructors/leaves/{lv['id']}/review",
        json={"status": "approved"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert (
        client.post(
            "/api/v1/bookings",
            json={
                "student_id": fx["st2"]["id"],
                "enrollment_id": fx["enr2"]["id"],
                "instructor_id": fx["inst2"]["id"],
                "vehicle_id": fx["car2"]["id"],
                "start_time": leave_dt.isoformat(),
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 400
    )

    # Vehicle under maintenance blocks booking
    client.patch(
        f"/api/v1/vehicles/{fx['car2']['id']}",
        json={"status": "maintenance"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert (
        client.post(
            "/api/v1/bookings",
            json={
                "student_id": fx["st2"]["id"],
                "enrollment_id": fx["enr2"]["id"],
                "instructor_id": fx["inst1"]["id"],
                "vehicle_id": fx["car2"]["id"],
                "start_time": _future_local_iso(days_ahead=4, hour=10, minute=0),
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 400
    )


def test_cancellation_cutoff_reschedule_and_lesson_completion(
    client: TestClient, seeded_users: dict, monkeypatch
) -> None:
    import app.services.booking_service as booking_service_mod

    # Pin booking_service "now" to Monday 10:00 IST (04:30 UTC) so near-term (+1h = 11:00 IST)
    # is always inside 09:00-18:00 working hours regardless of when the test suite runs.
    fixed_now = datetime(2026, 12, 28, 4, 30, tzinfo=timezone.utc)

    class _FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now.astimezone(tz) if tz else fixed_now.replace(tzinfo=None)

    monkeypatch.setattr(booking_service_mod, "datetime", _FixedDateTime)

    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")
    fx = _setup_booking_fixtures(client, admin_tok)

    # 1. Near-term booking (1 hour from pinned now -> inside 3-hour cutoff & 09:00-18:00 IST)
    near_start = (fixed_now + timedelta(hours=1)).isoformat()
    near_bk = client.post(
        "/api/v1/bookings",
        json={
            "student_id": fx["st1"]["id"],
            "enrollment_id": fx["enr1"]["id"],
            "instructor_id": fx["inst1"]["id"],
            "vehicle_id": fx["car1"]["id"],
            "start_time": near_start,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert near_bk.status_code == 201, near_bk.text
    near_id = near_bk.json()["id"]

    # Student cannot cancel within 3-hour cutoff
    assert (
        client.post(
            f"/api/v1/bookings/{near_id}/cancel",
            json={"reason": "Last minute change"},
            headers={"Authorization": f"Bearer {stud_tok}"},
        ).status_code
        == 400
    )

    # Admin can cancel and records cancelled_within_cutoff = False
    adm_cancel = client.post(
        f"/api/v1/bookings/{near_id}/cancel",
        json={"reason": "Emergency"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert adm_cancel.status_code == 200
    assert adm_cancel.json()["cancelled_within_cutoff"] is False

    # 2. Far-future booking -> reschedule -> start -> complete -> increments lessons_completed
    far_slot = _future_local_iso(days_ahead=3, hour=10, minute=0)
    bk = client.post(
        "/api/v1/bookings",
        json={
            "student_id": fx["st1"]["id"],
            "enrollment_id": fx["enr1"]["id"],
            "instructor_id": fx["inst1"]["id"],
            "vehicle_id": fx["car1"]["id"],
            "start_time": far_slot,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    new_slot = _future_local_iso(days_ahead=3, hour=15, minute=0)
    resched = client.post(
        f"/api/v1/bookings/{bk['id']}/reschedule",
        json={"start_time": new_slot},
        headers={"Authorization": f"Bearer {stud_tok}"},
    )
    assert resched.status_code == 200

    # Status transition: scheduled -> in_progress -> completed
    started = client.patch(
        f"/api/v1/bookings/{bk['id']}/status",
        json={"status": "in_progress"},
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"

    completed = client.post(
        f"/api/v1/bookings/{bk['id']}/complete",
        json={
            "attendance_marked": True,
            "lesson_outcome": "excellent",
            "instructor_notes": "Smooth clutch control",
        },
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["session"]["lesson_outcome"] == "excellent"

    # Student profile reflects lessons_completed == 1
    prof = client.get(
        f"/api/v1/students/{fx['st1']['id']}",
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    assert prof["attendance_summary"]["lessons_completed"] == 1


def test_concurrent_booking_attempts_prevent_double_booking(tmp_path: Path) -> None:
    db_file = tmp_path / "concurrent_bookings.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 15},
    )

    @event.listens_for(engine, "connect")
    def _pragmas(conn, _rec) -> None:
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()

    Base.metadata.create_all(bind=engine)
    SessionMaker = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with SessionMaker() as s:
        s.add(
            User(
                email="admin.conc@drivex.app",
                full_name="Admin Conc",
                password_hash=hash_password("AdminPass!123"),
                role=UserRole.ADMIN,
                is_active=True,
            )
        )
        s.commit()

    def _override_db():
        db = SessionMaker()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    try:
        with TestClient(app) as c1:
            tok = _login(c1, "admin.conc@drivex.app", "AdminPass!123")
            fx = _setup_booking_fixtures(c1, tok)
            slot = _future_local_iso(days_ahead=4, hour=11, minute=0)

            def _attempt(student_id: int, enrollment_id: int, instructor_id: int) -> int:
                with TestClient(app) as tc:
                    resp = tc.post(
                        "/api/v1/bookings",
                        json={
                            "student_id": student_id,
                            "enrollment_id": enrollment_id,
                            "instructor_id": instructor_id,
                            "vehicle_id": fx["car1"]["id"],
                            "start_time": slot,
                        },
                        headers={"Authorization": f"Bearer {tok}"},
                    )
                    return resp.status_code

            with ThreadPoolExecutor(max_workers=2) as pool:
                f1 = pool.submit(_attempt, fx["st1"]["id"], fx["enr1"]["id"], fx["inst1"]["id"])
                f2 = pool.submit(_attempt, fx["st2"]["id"], fx["enr2"]["id"], fx["inst2"]["id"])
                codes = sorted([f1.result(), f2.result()])

            assert codes == [201, 409]
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
