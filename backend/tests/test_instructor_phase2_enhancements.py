"""Tests for Instructor Management Phase 2 enhancements (Gaps 1-5)."""

from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.models.booking import Booking, BookingStatus
from app.models.course import Course, VehicleCategory
from app.models.student import Enrollment, EnrollmentStatus, Student, StudentStatus
from app.models.user import User, UserRole
from app.models.vehicle import FuelType, TransmissionType, Vehicle, VehicleStatus
from app.services.auth_service import hash_password


def _admin_token(client: TestClient, db_session) -> str:
    pw = "AdminPassword!1"
    db_session.add(
        User(
            email="admin.gap@drivex.app",
            full_name="Gap Admin",
            password_hash=hash_password(pw),
            role=UserRole.ADMIN,
            is_active=True,
        )
    )
    db_session.commit()
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "admin.gap@drivex.app", "password": pw},
    )
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_instructor_phase2_gaps_1_to_5(client: TestClient, db_session) -> None:
    tok = _admin_token(client, db_session)
    ah = {"Authorization": f"Bearer {tok}"}

    veh1 = Vehicle(
        vehicle_code="VEH-GAP-01",
        registration_number="MH12GAP001",
        brand="Maruti",
        model="Swift",
        manufacturing_year=2024,
        category=VehicleCategory.CAR,
        transmission_type=TransmissionType.MANUAL,
        fuel_type=FuelType.PETROL,
        seating_capacity=4,
        is_dual_control=True,
        status=VehicleStatus.ACTIVE,
        odometer_km=1200,
    )
    veh2 = Vehicle(
        vehicle_code="VEH-GAP-02",
        registration_number="MH12GAP002",
        brand="Hyundai",
        model="i20",
        manufacturing_year=2024,
        category=VehicleCategory.CAR,
        transmission_type=TransmissionType.MANUAL,
        fuel_type=FuelType.PETROL,
        seating_capacity=4,
        is_dual_control=True,
        status=VehicleStatus.ACTIVE,
        odometer_km=900,
    )
    db_session.add_all([veh1, veh2])
    db_session.commit()
    db_session.refresh(veh1)
    db_session.refresh(veh2)

    future_exp = (date.today() + timedelta(days=365)).isoformat()
    past_exp = (date.today() - timedelta(days=5)).isoformat()

    # Gap 5: Expired licence rejected on creation
    bad_exp = client.post(
        "/api/v1/instructors",
        json={
            "full_name": "Expired Licence Inst",
            "email": "expired.inst@drivex.app",
            "phone": "9811110000",
            "licence_number": "MH12EXP001",
            "licence_expiry": past_exp,
            "qualified_vehicles": ["car"],
            "monthly_salary_inr": 25000,
        },
        headers=ah,
    )
    assert bad_exp.status_code == 400

    # Gap 1 & 2: Register with joining_date, notes, and assigned_vehicle_id
    inst1_resp = client.post(
        "/api/v1/instructors",
        json={
            "full_name": "Instructor Alpha",
            "email": "alpha.inst@drivex.app",
            "phone": "9811110001",
            "licence_number": "MH12ALP001",
            "licence_expiry": future_exp,
            "qualified_vehicles": ["car"],
            "monthly_salary_inr": 30000,
            "joining_date": "2026-01-15",
            "specialization": "Highway Driving",
            "notes": "Senior trainer",
            "assigned_vehicle_id": veh1.id,
        },
        headers=ah,
    )
    assert inst1_resp.status_code == 201, inst1_resp.text
    inst1 = inst1_resp.json()
    assert inst1["joining_date"] == "2026-01-15"
    assert inst1["notes"] == "Senior trainer"
    assert inst1["assigned_vehicle_id"] == veh1.id
    assert "MH12GAP001" in inst1["assigned_vehicle_label"]

    # Gap 2: Conflicting vehicle assignment rejected (409)
    conflict_resp = client.post(
        "/api/v1/instructors",
        json={
            "full_name": "Instructor Beta",
            "email": "beta.inst@drivex.app",
            "phone": "9811110002",
            "licence_number": "MH12BET001",
            "licence_expiry": future_exp,
            "qualified_vehicles": ["car"],
            "monthly_salary_inr": 28000,
            "assigned_vehicle_id": veh1.id,
        },
        headers=ah,
    )
    assert conflict_resp.status_code == 409

    # Create Instructor Beta cleanly with veh2, then test PATCH edit + expired licence check
    inst2_resp = client.post(
        "/api/v1/instructors",
        json={
            "full_name": "Instructor Beta",
            "email": "beta.inst@drivex.app",
            "phone": "9811110002",
            "licence_number": "MH12BET001",
            "licence_expiry": future_exp,
            "qualified_vehicles": ["car"],
            "monthly_salary_inr": 28000,
            "assigned_vehicle_id": veh2.id,
        },
        headers=ah,
    )
    assert inst2_resp.status_code == 201, inst2_resp.text
    inst2 = inst2_resp.json()

    assert (
        client.patch(
            f"/api/v1/instructors/{inst2['id']}",
            json={"licence_expiry": past_exp},
            headers=ah,
        ).status_code
        == 400
    )

    # Gap 4: Student assignment & reassignment history (active_only=true vs false)
    stu = Student(
        student_code="STU-GAP-01",
        qr_token="QR-GAP-01",
        full_name="Gap Test Student",
        email="gap.student@drivex.app",
        phone="9811110099",
        emergency_contact_name="EC",
        emergency_contact_phone="9811110098",
        status=StudentStatus.ACTIVE,
    )
    course = Course(
        code="GAP-CAR",
        name="Gap Car Course",
        vehicle_type=VehicleCategory.CAR,
        base_fee_inr=7500,
        lessons_count=20,
        lesson_duration_minutes=45,
        is_active=True,
    )
    db_session.add_all([stu, course])
    db_session.flush()
    enr = Enrollment(
        student_id=stu.id,
        course_id=course.id,
        status=EnrollmentStatus.ACTIVE,
        total_lessons_allocated=20,
        lessons_completed=2,
        fee_snapshot_inr=7500,
    )
    db_session.add(enr)
    db_session.flush()

    # Assign to inst1, then reassign to inst2
    assert (
        client.post(
            f"/api/v1/instructors/{inst1['id']}/assign-student",
            json={"student_id": stu.id, "vehicle_category": "car"},
            headers=ah,
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/instructors/{inst2['id']}/assign-student",
            json={"student_id": stu.id, "vehicle_category": "car"},
            headers=ah,
        ).status_code
        == 201
    )

    assert len(client.get(f"/api/v1/instructors/{inst1['id']}/students?active_only=true", headers=ah).json()) == 0
    hist = client.get(f"/api/v1/instructors/{inst1['id']}/students?active_only=false", headers=ah).json()
    assert len(hist) == 1
    assert hist[0]["is_active"] is False
    assert hist[0]["unassigned_at"] is not None

    # Gap 3: Teaching hours tracked separately from attendance
    now_utc = datetime.now(timezone.utc)
    month_str = now_utc.strftime("%Y-%m")
    db_session.add_all([
        Booking(
            booking_code="BK-GAP-01",
            student_id=stu.id,
            enrollment_id=enr.id,
            course_id=course.id,
            instructor_id=inst1["id"],
            vehicle_id=veh1.id,
            start_time=now_utc - timedelta(hours=4),
            end_time=now_utc - timedelta(hours=3),
            duration_minutes=60,
            status=BookingStatus.COMPLETED,
        ),
        Booking(
            booking_code="BK-GAP-02",
            student_id=stu.id,
            enrollment_id=enr.id,
            course_id=course.id,
            instructor_id=inst1["id"],
            vehicle_id=veh1.id,
            start_time=now_utc - timedelta(hours=2),
            end_time=now_utc - timedelta(hours=1, minutes=15),
            duration_minutes=45,
            status=BookingStatus.COMPLETED,
        ),
    ])
    db_session.commit()

    att_resp = client.get(f"/api/v1/instructors/{inst1['id']}/attendance?month={month_str}", headers=ah)
    assert att_resp.status_code == 200
    att_data = att_resp.json()
    assert att_data["total_completed_lessons"] == 2
    assert att_data["total_teaching_hours"] == 1.75
    assert att_data["monthly_completed_lessons"] == 2
    assert att_data["monthly_teaching_hours"] == 1.75
    assert att_data["present_days"] == 0  # separate from attendance
