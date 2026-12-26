"""Tests for GET /api/v1/dashboards/admin/analytics."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.booking import Booking, BookingStatus
from app.models.course import VehicleCategory, ensure_default_courses
from app.models.finance import Invoice, InvoiceStatus, Payment, PaymentMethod, PaymentStatus
from app.models.instructor import EmploymentStatus, Instructor, StudentInstructorAssignment
from app.models.progress import DrivingSkillAssessment, SkillRating
from app.models.student import Enrollment, EnrollmentStatus, Student, StudentStatus
from app.models.vehicle import FuelType, TransmissionType, Vehicle, VehicleStatus


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_admin_analytics_requires_admin_role(client: TestClient, seeded_users) -> None:
    student_headers = _login(client, "student.test@drivex.app", "StudentPass!123")
    resp = client.get("/api/v1/dashboards/admin/analytics?range=6m", headers=student_headers)
    assert resp.status_code == 403

    instructor_headers = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    resp = client.get("/api/v1/dashboards/admin/analytics?range=6m", headers=instructor_headers)
    assert resp.status_code == 403


def test_admin_analytics_invalid_range_rejected(client: TestClient, seeded_users) -> None:
    admin_headers = _login(client, "admin.test@drivex.app", "AdminPass!123")
    resp = client.get("/api/v1/dashboards/admin/analytics?range=2y", headers=admin_headers)
    assert resp.status_code == 422


def test_admin_analytics_live_aggregations_and_ranges(
    client: TestClient, db_session: Session, seeded_users
) -> None:
    courses = ensure_default_courses(db_session)
    course_by_code = {c.code: c for c in courses}
    now = datetime.now(timezone.utc)
    today = now.date()

    # Create 5 students representing all 5 learning stages
    students_spec = [
        ("STU-A1", "notstarted@example.com", "9000000001", StudentStatus.ACTIVE, 0, 20, EnrollmentStatus.ACTIVE, "CAR_LEARNER"),
        ("STU-A2", "beginner@example.com", "9000000002", StudentStatus.ACTIVE, 3, 20, EnrollmentStatus.ACTIVE, "CAR_LEARNER"),
        ("STU-A3", "inter@example.com", "9000000003", StudentStatus.ACTIVE, 5, 10, EnrollmentStatus.ACTIVE, "TWO_WHEELER"),
        ("STU-A4", "advanced@example.com", "9000000004", StudentStatus.ACTIVE, 16, 20, EnrollmentStatus.ACTIVE, "CAR_LICENCE"),
        ("STU-A5", "done@example.com", "9000000005", StudentStatus.COMPLETED, 20, 20, EnrollmentStatus.COMPLETED, "CAR_LEARNER"),
    ]

    created_students: list[Student] = []
    for code, email, phone, s_status, completed, allocated, e_status, course_code in students_spec:
        st = Student(
            student_code=code,
            qr_token=f"qr-{code}",
            full_name=code,
            email=email,
            phone=phone,
            emergency_contact_name="Emergency",
            emergency_contact_phone="9999999999",
            status=s_status,
            created_at=now - timedelta(days=2),
        )
        db_session.add(st)
        db_session.flush()
        created_students.append(st)

        course = course_by_code[course_code]
        enr = Enrollment(
            student_id=st.id,
            course_id=course.id,
            status=e_status,
            total_lessons_allocated=allocated,
            lessons_completed=completed,
            fee_snapshot_inr=course.base_fee_inr,
            amount_paid_inr=0,
            enrolled_at=now - timedelta(days=2),
        )
        db_session.add(enr)

    # Create 1 successful payment (7500) and 1 failed payment (should be excluded)
    inv = Invoice(
        invoice_number="INV-TEST-1",
        student_id=created_students[0].id,
        invoice_date=today,
        status=InvoiceStatus.PAID,
        total_amount=Decimal("7500.00"),
        amount_paid=Decimal("7500.00"),
        balance_due=Decimal("0.00"),
    )
    db_session.add(inv)
    db_session.flush()

    db_session.add_all([
        Payment(
            receipt_number="RCPT-OK-1",
            invoice_id=inv.id,
            student_id=created_students[0].id,
            amount=Decimal("7500.00"),
            payment_method=PaymentMethod.UPI,
            status=PaymentStatus.SUCCESSFUL,
            payment_date=today,
        ),
        Payment(
            receipt_number="RCPT-FAIL-1",
            invoice_id=inv.id,
            student_id=created_students[0].id,
            amount=Decimal("5000.00"),
            payment_method=PaymentMethod.CARD,
            status=PaymentStatus.FAILED,
            payment_date=today,
        ),
    ])
    db_session.commit()

    admin_headers = _login(client, "admin.test@drivex.app", "AdminPass!123")

    # Test 6m (monthly granularity)
    resp_6m = client.get("/api/v1/dashboards/admin/analytics?range=6m", headers=admin_headers)
    assert resp_6m.status_code == 200, resp_6m.text
    body = resp_6m.json()
    assert body["range"] == "6m"
    assert body["granularity"] == "month"
    assert len(body["enrollment_trend"]) == 6
    assert sum(p["count"] for p in body["enrollment_trend"]) == 5

    # Course distribution sums to 5 enrollments and ~100%
    course_counts = {c["course_name"]: c for c in body["course_distribution"]}
    assert course_counts["Car Learner"]["count"] == 3
    assert course_counts["Car Learner"]["percentage"] == 60.0
    assert course_counts["Two-Wheeler"]["count"] == 1
    assert course_counts["Car + Licence"]["count"] == 1

    # Progress overview has all 5 stages with 1 student each
    stages = {s["stage"]: s["count"] for s in body["progress_overview"]}
    assert stages == {
        "Not Started": 1,
        "Beginner": 1,
        "Intermediate": 1,
        "Advanced": 1,
        "Completed": 1,
    }

    # Revenue excludes failed payment
    assert len(body["revenue_trend"]) == 6
    assert sum(p["revenue_inr"] for p in body["revenue_trend"]) == 7500.0

    # Test 7d, 30d, 1y
    for r_key, expected_len, expected_gran in [("7d", 7, "day"), ("30d", 30, "day"), ("1y", 12, "month")]:
        r = client.get(f"/api/v1/dashboards/admin/analytics?range={r_key}", headers=admin_headers)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["granularity"] == expected_gran
        assert len(d["enrollment_trend"]) == expected_len
        assert len(d["revenue_trend"]) == expected_len


def test_instructor_analytics_rbac_and_assignment_scoping(
    client: TestClient, db_session: Session, seeded_users
) -> None:
    # Student must be blocked (403)
    student_headers = _login(client, "student.test@drivex.app", "StudentPass!123")
    resp_forbidden = client.get("/api/v1/dashboards/instructor/analytics?range=6m", headers=student_headers)
    assert resp_forbidden.status_code == 403

    courses = ensure_default_courses(db_session)
    car_course = next(c for c in courses if c.code == "CAR_LEARNER")
    now = datetime.now(timezone.utc)
    today = now.date()

    # Link seeded instructor user to Instructor record
    instr = Instructor(
        user_id=seeded_users["instructor"].id,
        instructor_code="INST-T1",
        full_name="Test Instructor",
        email="instructor.test@drivex.app",
        phone="9111111111",
        licence_number="DL-TEST-001",
        licence_expiry=today + timedelta(days=365),
        qualified_vehicles=["car"],
        employment_status=EmploymentStatus.ACTIVE,
    )
    other_instr = Instructor(
        instructor_code="INST-T2",
        full_name="Other Instructor",
        email="other.instr@drivex.app",
        phone="9222222222",
        licence_number="DL-TEST-002",
        licence_expiry=today + timedelta(days=365),
        qualified_vehicles=["car"],
        employment_status=EmploymentStatus.ACTIVE,
    )
    vehicle = Vehicle(
        vehicle_code="VEH-T1",
        registration_number="MH12TEST01",
        brand="Maruti",
        model="Swift",
        manufacturing_year=2024,
        category=VehicleCategory.CAR,
        transmission_type=TransmissionType.MANUAL,
        fuel_type=FuelType.PETROL,
        seating_capacity=5,
        status=VehicleStatus.ACTIVE,
    )
    db_session.add_all([instr, other_instr, vehicle])
    db_session.flush()

    assigned_stu = Student(
        student_code="STU-INS-1",
        qr_token="qr-ins-1",
        full_name="Assigned Student",
        email="assigned@example.com",
        phone="9333333331",
        emergency_contact_name="Parent",
        emergency_contact_phone="9333333330",
        status=StudentStatus.ACTIVE,
    )
    unassigned_stu = Student(
        student_code="STU-INS-2",
        qr_token="qr-ins-2",
        full_name="Unassigned Student",
        email="unassigned@example.com",
        phone="9333333332",
        emergency_contact_name="Parent",
        emergency_contact_phone="9333333339",
        status=StudentStatus.ACTIVE,
    )
    db_session.add_all([assigned_stu, unassigned_stu])
    db_session.flush()

    enr1 = Enrollment(
        student_id=assigned_stu.id,
        course_id=car_course.id,
        status=EnrollmentStatus.ACTIVE,
        total_lessons_allocated=20,
        lessons_completed=4,
        fee_snapshot_inr=car_course.base_fee_inr,
    )
    enr2 = Enrollment(
        student_id=unassigned_stu.id,
        course_id=car_course.id,
        status=EnrollmentStatus.ACTIVE,
        total_lessons_allocated=20,
        lessons_completed=10,
        fee_snapshot_inr=car_course.base_fee_inr,
    )
    db_session.add_all([enr1, enr2])
    db_session.flush()

    # Assign only assigned_stu to instr
    db_session.add(
        StudentInstructorAssignment(
            student_id=assigned_stu.id,
            instructor_id=instr.id,
            vehicle_category=VehicleCategory.CAR,
            is_active=True,
        )
    )
    db_session.add(
        StudentInstructorAssignment(
            student_id=unassigned_stu.id,
            instructor_id=other_instr.id,
            vehicle_category=VehicleCategory.CAR,
            is_active=True,
        )
    )

    # Bookings: 1 completed (60 min = 1.0 hr), 1 scheduled for assigned_stu; 1 completed for unassigned_stu (must be excluded!)
    db_session.add_all([
        Booking(
            booking_code="BK-T1",
            student_id=assigned_stu.id,
            enrollment_id=enr1.id,
            course_id=car_course.id,
            instructor_id=instr.id,
            vehicle_id=vehicle.id,
            start_time=now - timedelta(hours=3),
            end_time=now - timedelta(hours=2),
            duration_minutes=60,
            status=BookingStatus.COMPLETED,
        ),
        Booking(
            booking_code="BK-T2",
            student_id=assigned_stu.id,
            enrollment_id=enr1.id,
            course_id=car_course.id,
            instructor_id=instr.id,
            vehicle_id=vehicle.id,
            start_time=now + timedelta(days=1),
            end_time=now + timedelta(days=1, hours=1),
            duration_minutes=60,
            status=BookingStatus.SCHEDULED,
        ),
        Booking(
            booking_code="BK-OTHER",
            student_id=unassigned_stu.id,
            enrollment_id=enr2.id,
            course_id=car_course.id,
            instructor_id=other_instr.id,
            vehicle_id=vehicle.id,
            start_time=now - timedelta(hours=5),
            end_time=now - timedelta(hours=4),
            duration_minutes=60,
            status=BookingStatus.COMPLETED,
        ),
    ])

    # Skill assessment for assigned_stu (competent = 100%) and unassigned_stu (learning = 33%)
    db_session.add_all([
        DrivingSkillAssessment(
            student_id=assigned_stu.id,
            instructor_id=instr.id,
            skill_name="Steering control",
            rating=SkillRating.COMPETENT,
            assessed_at=now - timedelta(hours=1),
        ),
        DrivingSkillAssessment(
            student_id=unassigned_stu.id,
            instructor_id=other_instr.id,
            skill_name="Steering control",
            rating=SkillRating.LEARNING,
            assessed_at=now - timedelta(hours=1),
        ),
    ])
    db_session.commit()

    instr_headers = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    resp = client.get("/api/v1/dashboards/instructor/analytics?range=6m", headers=instr_headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["linked"] is True
    assert data["assigned_students_count"] == 1
    assert sum(h["hours"] for h in data["weekly_driving_hours"]) == 1.0

    # Only assigned_stu's 2 bookings (1 Completed, 1 Scheduled) should appear
    status_map = {s["status"]: s["count"] for s in data["lesson_status_distribution"]}
    assert status_map == {"Scheduled": 1, "Completed": 1}

    # Performance improvement reflects only assigned_stu's 100% competent rating
    non_null_perf = [p for p in data["performance_improvement"] if p["avg_score"] is not None]
    assert len(non_null_perf) == 1
    assert non_null_perf[0]["avg_score"] == 100.0
    assert non_null_perf[0]["assessments_count"] == 1

    # Admin analytics includes instructor_performance for both instructors
    admin_headers = _login(client, "admin.test@drivex.app", "AdminPass!123")
    admin_resp = client.get("/api/v1/dashboards/admin/analytics?range=6m", headers=admin_headers)
    assert admin_resp.status_code == 200, admin_resp.text
    perf_by_code = {i["instructor_code"]: i for i in admin_resp.json()["instructor_performance"]}
    assert perf_by_code["INST-T1"]["completed_lessons"] == 1
    assert perf_by_code["INST-T1"]["assessments_logged"] == 1
    assert perf_by_code["INST-T1"]["avg_skill_score"] == 100.0
    assert perf_by_code["INST-T2"]["completed_lessons"] == 1
