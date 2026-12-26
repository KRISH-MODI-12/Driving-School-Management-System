"""Deterministic, idempotent, and reversible DEMO data seeding service."""

from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.booking import Booking, BookingStatus, DrivingSession, NotificationLog
from app.models.course import VehicleCategory, ensure_default_courses
from app.models.finance import (
    Invoice,
    InvoiceItem,
    InvoiceItemType,
    InvoiceStatus,
    Payment,
    PaymentMethod,
    PaymentStatus,
)
from app.models.instructor import (
    AttendanceStatus,
    EmploymentStatus,
    Instructor,
    InstructorAttendance,
    InstructorAvailability,
    StudentInstructorAssignment,
)
from app.models.intelligence import (
    AlertSeverity,
    DTCStatus,
    VehicleDiagnosticCode,
    VehicleMaintenanceAlert,
    VehicleTelemetrySnapshot,
)
from app.models.progress import DrivingSkillAssessment, SkillRating, TheoryTest
from app.models.rto import (
    DLStatus,
    DrivingLicenceApplication,
    LLStatus,
    LearnerLicenceApplication,
    RTOOffice,
    RTOTest,
    RTOTestOutcome,
)
from app.models.student import DocumentStatus, Enrollment, EnrollmentStatus, Student, StudentStatus
from app.models.user import User, UserRole
from app.models.vehicle import (
    FuelType,
    MaintenanceStatus,
    MaintenanceType,
    TransmissionType,
    Vehicle,
    VehicleDocument,
    VehicleFuelExpense,
    VehicleInstructorAssignment,
    VehicleMaintenance,
    VehicleStatus,
)

DEMO_EMAIL_DOMAIN = "demo.drivex.app"
DEMO_NOTE_TAG = "[DEMO]"
DEMO_DEFAULT_PASSWORD = "DemoUser!2026"

_FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan", "Krishna", "Ishaan",
    "Ananya", "Diya", "Myra", "Aadhya", "Saanvi", "Pari", "Kiara", "Riya", "Prisha", "Navya",
    "Rohan", "Kabir", "Karan", "Nikhil", "Siddharth", "Tanvi", "Meera", "Pooja", "Sneha", "Neha",
    "Dev", "Harsh", "Manav", "Yash", "Om", "Tara", "Ira", "Nisha", "Kavya", "Shruti",
]

_LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Mehta", "Joshi", "Kulkarni", "Deshmukh",
    "Singh", "Gupta", "Kapoor", "Malhotra", "Bhat", "Rao", "Choudhary", "Agarwal", "Banerjee", "Das",
]

_INSTRUCTOR_SPECS = [
    ("Rajesh Nair", ["car", "two_wheeler"], "Defensive Driving & Highway"),
    ("Sunita Kulkarni", ["car", "two_wheeler"], "Parallel & Reverse Parking"),
    ("Vikram Rathore", ["car", "two_wheeler"], "Clutch, Gears & Hill Start"),
    ("Meenakshi Iyer", ["car"], "City Traffic & Signal Rules"),
    ("Arvind Deshmukh", ["two_wheeler", "car"], "Two-Wheeler Balance & Safety"),
    ("Priya Chatterjee", ["car"], "RTO Road Test Preparation"),
    ("Sandeep Verma", ["car", "two_wheeler"], "Refresher & Night Driving"),
    ("Kiran Joshi", ["car"], "Roundabouts & Overtaking"),
]

_VEHICLE_SPECS = [
    ("Maruti", "Swift", VehicleCategory.CAR, TransmissionType.MANUAL, FuelType.PETROL, 5, True),
    ("Hyundai", "i20", VehicleCategory.CAR, TransmissionType.MANUAL, FuelType.PETROL, 5, True),
    ("Tata", "Tiago", VehicleCategory.CAR, TransmissionType.MANUAL, FuelType.PETROL, 5, True),
    ("Maruti", "Baleno", VehicleCategory.CAR, TransmissionType.AUTOMATIC, FuelType.PETROL, 5, True),
    ("Honda", "Amaze", VehicleCategory.CAR, TransmissionType.MANUAL, FuelType.DIESEL, 5, True),
    ("Tata", "Punch", VehicleCategory.CAR, TransmissionType.MANUAL, FuelType.CNG, 5, True),
    ("Honda", "Activa 6G", VehicleCategory.TWO_WHEELER, TransmissionType.AUTOMATIC, FuelType.PETROL, 2, False),
    ("TVS", "Jupiter", VehicleCategory.TWO_WHEELER, TransmissionType.AUTOMATIC, FuelType.PETROL, 2, False),
]

_STAGE_PLAN: list[str] = (
    ["Beginner"] * 30
    + ["Intermediate"] * 35
    + ["Advanced"] * 20
    + ["Completed"] * 15
)

_SKILL_PROGRESSION = {
    "Beginner": [
        ("Basic vehicle controls", SkillRating.LEARNING),
        ("Starting and stopping", SkillRating.LEARNING),
        ("Steering control", SkillRating.NOT_STARTED),
    ],
    "Intermediate": [
        ("Basic vehicle controls", SkillRating.COMPETENT),
        ("Clutch and gear control", SkillRating.NEEDS_PRACTICE),
        ("Lane discipline", SkillRating.LEARNING),
        ("Mirror usage", SkillRating.NEEDS_PRACTICE),
    ],
    "Advanced": [
        ("Clutch and gear control", SkillRating.COMPETENT),
        ("Lane discipline", SkillRating.COMPETENT),
        ("Parallel parking", SkillRating.NEEDS_PRACTICE),
        ("Hill start", SkillRating.COMPETENT),
        ("Defensive driving", SkillRating.NEEDS_PRACTICE),
    ],
    "Completed": [
        ("Basic vehicle controls", SkillRating.COMPETENT),
        ("Clutch and gear control", SkillRating.COMPETENT),
        ("Lane discipline", SkillRating.COMPETENT),
        ("Parallel parking", SkillRating.COMPETENT),
        ("Traffic signal understanding", SkillRating.COMPETENT),
    ],
}


def seed_demo_data(db: Session) -> dict[str, int]:
    """Deterministically seed 8 demo instructors, 8 vehicles, and 100 demo students."""
    rng = random.Random(20261226)
    now = datetime.now(timezone.utc)
    today = now.date()
    shared_pw_hash = hash_password(DEMO_DEFAULT_PASSWORD)

    courses = ensure_default_courses(db)
    course_by_code = {c.code: c for c in courses}
    course_weights = [
        course_by_code["CAR_LEARNER"],
        course_by_code["CAR_LEARNER"],
        course_by_code["CAR_LICENCE"],
        course_by_code["TWO_WHEELER"],
        course_by_code["REFRESHER"],
    ]

    # 1. Seed 8 Demo Instructors + Availability + Attendance
    demo_instructors: list[Instructor] = []
    instructors_created = 0
    for idx, (full_name, qualified, spec) in enumerate(_INSTRUCTOR_SPECS, start=1):
        code = f"DEMO-INST-{idx:03d}"
        email = f"demo.instructor.{idx:02d}@{DEMO_EMAIL_DOMAIN}"
        phone = f"9810000{idx:03d}"

        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                email=email,
                full_name=full_name,
                phone=phone,
                password_hash=shared_pw_hash,
                role=UserRole.INSTRUCTOR,
                is_active=True,
            )
            db.add(user)
            db.flush()

        instr = db.scalar(select(Instructor).where(Instructor.instructor_code == code))
        if instr is None:
            instr = Instructor(
                user_id=user.id,
                instructor_code=code,
                full_name=full_name,
                email=email,
                phone=phone,
                licence_number=f"DEMO-DL-MH12-{2020 + idx}{idx:04d}",
                licence_expiry=today + timedelta(days=730 + idx * 30),
                qualified_vehicles=qualified,
                monthly_salary_inr=28000 + idx * 1500,
                employment_status=EmploymentStatus.ACTIVE,
                joining_date=today - timedelta(days=365 + idx * 45),
                specialization=spec,
                notes=f"{DEMO_NOTE_TAG} Seeded demo instructor",
            )
            db.add(instr)
            db.flush()
            instructors_created += 1

            for dow in range(7):
                db.add(
                    InstructorAvailability(
                        instructor_id=instr.id,
                        day_of_week=dow,
                        is_working_day=(dow < 6),
                        start_time=time(8, 0) if dow < 6 else None,
                        end_time=time(18, 0) if dow < 6 else None,
                        break_start=time(13, 0) if dow < 6 else None,
                        break_end=time(14, 0) if dow < 6 else None,
                    )
                )
            for d_back in range(5):
                att_date = today - timedelta(days=d_back)
                if att_date.weekday() < 6:
                    db.add(
                        InstructorAttendance(
                            instructor_id=instr.id,
                            attendance_date=att_date,
                            status=AttendanceStatus.PRESENT,
                            check_in_at=datetime.combine(att_date, time(8, 5), tzinfo=timezone.utc),
                            check_out_at=(
                                datetime.combine(att_date, time(18, 0), tzinfo=timezone.utc)
                                if d_back > 0
                                else None
                            ),
                            notes=f"{DEMO_NOTE_TAG} Attendance",
                        )
                    )
        demo_instructors.append(instr)

    # 2. Seed 8 Demo Vehicles
    demo_vehicles: list[Vehicle] = []
    for idx, (brand, model, cat, trans, fuel, seats, dual) in enumerate(_VEHICLE_SPECS, start=1):
        v_code = f"DEMO-VEH-{idx:03d}"
        veh = db.scalar(select(Vehicle).where(Vehicle.vehicle_code == v_code))
        if veh is None:
            veh = Vehicle(
                vehicle_code=v_code,
                registration_number=f"MH12DM{1000 + idx}",
                brand=brand,
                model=model,
                manufacturing_year=2022 + (idx % 3),
                category=cat,
                transmission_type=trans,
                fuel_type=fuel,
                seating_capacity=seats,
                is_dual_control=dual,
                odometer_km=12000 + idx * 1450,
                status=VehicleStatus.ACTIVE,
                notes=f"{DEMO_NOTE_TAG} Demo fleet vehicle",
            )
            db.add(veh)
            db.flush()
        demo_vehicles.append(veh)

    car_vehicles = [v for v in demo_vehicles if v.category == VehicleCategory.CAR]
    scooter_vehicles = [v for v in demo_vehicles if v.category == VehicleCategory.TWO_WHEELER]
    car_instructors = [i for i in demo_instructors if "car" in i.qualified_vehicles]
    scooter_instructors = [i for i in demo_instructors if "two_wheeler" in i.qualified_vehicles]

    # 3. Seed 100 Demo Students with deterministic stage distribution
    stage_order = list(_STAGE_PLAN)
    rng.shuffle(stage_order)

    students_created = 0
    bookings_created = 0
    payments_created = 0
    assessments_created = 0

    for idx in range(1, 101):
        stage = stage_order[idx - 1]
        s_code = f"DEMO-STU-{idx:04d}"
        email = f"demo.student.{idx:03d}@{DEMO_EMAIL_DOMAIN}"
        phone = f"97000{idx:05d}"
        first = _FIRST_NAMES[(idx * 3 + rng.randint(0, 5)) % len(_FIRST_NAMES)]
        last = _LAST_NAMES[(idx * 7 + rng.randint(0, 4)) % len(_LAST_NAMES)]
        full_name = f"{first} {last}"

        # Spread registrations across last 170 days (~6 months)
        days_ago = rng.randint(1, 170)
        created_at = now - timedelta(days=days_ago, hours=rng.randint(0, 8))

        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                email=email,
                full_name=full_name,
                phone=phone,
                password_hash=shared_pw_hash,
                role=UserRole.STUDENT,
                is_active=True,
                created_at=created_at,
            )
            db.add(user)
            db.flush()

        student = db.scalar(select(Student).where(Student.student_code == s_code))
        if student is not None:
            continue

        s_status = StudentStatus.COMPLETED if stage == "Completed" else StudentStatus.ACTIVE
        student = Student(
            user_id=user.id,
            student_code=s_code,
            qr_token=f"DEMO-QR-{idx:04d}",
            full_name=full_name,
            email=email,
            phone=phone,
            address=f"Flat {100 + idx}, Demo Residency, Pune",
            emergency_contact_name=f"Guardian {last}",
            emergency_contact_phone=f"96000{idx:05d}",
            emergency_contact_relation="Parent",
            status=s_status,
            notes=f"{DEMO_NOTE_TAG} Stage: {stage}",
            created_at=created_at,
            updated_at=created_at,
        )
        db.add(student)
        db.flush()
        students_created += 1

        course = course_weights[(idx + rng.randint(0, 2)) % len(course_weights)]
        if course.vehicle_type == VehicleCategory.TWO_WHEELER:
            veh = scooter_vehicles[idx % len(scooter_vehicles)]
        else:
            veh = car_vehicles[idx % len(car_vehicles)]
        # Deterministic 34 / 33 / 33 split across DEMO-INST-001, 002, 003
        instr = demo_instructors[0] if idx <= 34 else (demo_instructors[1] if idx <= 67 else demo_instructors[2])

        db.add(
            StudentInstructorAssignment(
                student_id=student.id,
                instructor_id=instr.id,
                vehicle_category=course.vehicle_type,
                is_active=True,
                assigned_at=created_at,
                notes=f"{DEMO_NOTE_TAG} Auto-assigned",
            )
        )

        # Enrollment matching exact stage percentage
        allocated = max(course.lessons_count, 10 if course.code == "REFRESHER" else course.lessons_count)
        if stage == "Beginner":
            completed = max(1, round(allocated * rng.uniform(0.15, 0.30)))
            enr_status = EnrollmentStatus.ACTIVE
        elif stage == "Intermediate":
            completed = max(2, round(allocated * rng.uniform(0.40, 0.65)))
            enr_status = EnrollmentStatus.ACTIVE
        elif stage == "Advanced":
            completed = max(3, round(allocated * rng.uniform(0.75, 0.90)))
            enr_status = EnrollmentStatus.ACTIVE
        else:
            completed = allocated
            enr_status = EnrollmentStatus.COMPLETED

        fee = course.base_fee_inr
        paid_amount = fee if stage in ("Advanced", "Completed") else int(fee * rng.choice([0.5, 1.0]))
        enr = Enrollment(
            student_id=student.id,
            course_id=course.id,
            status=enr_status,
            extra_lessons=0,
            total_lessons_allocated=allocated,
            lessons_completed=completed,
            fee_snapshot_inr=fee,
            amount_paid_inr=paid_amount,
            enrolled_at=created_at,
            expires_at=created_at + timedelta(days=course.validity_days),
            completed_at=now - timedelta(days=rng.randint(1, 15)) if stage == "Completed" else None,
            notes=f"{DEMO_NOTE_TAG} {stage} enrollment",
            created_at=created_at,
        )
        db.add(enr)
        db.flush()

        # Invoice + Payment in INR
        inv_num = f"DEMO-INV-{idx:04d}"
        inv_total = Decimal(str(fee))
        inv_paid = Decimal(str(paid_amount))
        inv_bal = inv_total - inv_paid
        inv_status = InvoiceStatus.PAID if inv_bal <= 0 else InvoiceStatus.PARTIALLY_PAID
        inv = Invoice(
            invoice_number=inv_num,
            student_id=student.id,
            enrollment_id=enr.id,
            invoice_date=created_at.date(),
            due_date=created_at.date() + timedelta(days=15),
            status=inv_status,
            subtotal_tuition=inv_total,
            gst_total=Decimal("0.00"),
            govt_fee_total=Decimal("0.00"),
            discount_total=Decimal("0.00"),
            adjustment_total=Decimal("0.00"),
            total_amount=inv_total,
            amount_paid=inv_paid,
            balance_due=inv_bal,
            notes=f"{DEMO_NOTE_TAG} Course invoice",
        )
        db.add(inv)
        db.flush()
        db.add(
            InvoiceItem(
                invoice_id=inv.id,
                item_type=InvoiceItemType.TUITION,
                description=f"{course.name} Tuition Fee",
                quantity=1,
                unit_price=inv_total,
                tax_rate_percent=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
                line_total=inv_total,
            )
        )
        if inv_paid > 0:
            db.add(
                Payment(
                    receipt_number=f"DEMO-RCPT-{idx:04d}",
                    invoice_id=inv.id,
                    student_id=student.id,
                    amount=inv_paid,
                    payment_method=rng.choice([PaymentMethod.UPI, PaymentMethod.CARD, PaymentMethod.CASH]),
                    status=PaymentStatus.SUCCESSFUL,
                    reference_number=f"DEMO-REF-{idx:04d}",
                    payment_date=created_at.date(),
                    notes=f"{DEMO_NOTE_TAG} Demo fee payment",
                )
            )
            payments_created += 1

        # Bookings & DrivingSessions (2-4 completed + 1 upcoming/missed/rescheduled)
        num_completed_bk = {"Beginner": 2, "Intermediate": 3, "Advanced": 4, "Completed": 4}[stage]
        slot_hour = 8 + (idx % 9)
        for b_i in range(num_completed_bk):
            b_days_ago = max(1, days_ago - b_i * max(1, days_ago // (num_completed_bk + 1)))
            start_dt = datetime.combine(
                today - timedelta(days=b_days_ago),
                time(slot_hour, 0),
                tzinfo=timezone.utc,
            )
            end_dt = start_dt + timedelta(minutes=course.lesson_duration_minutes)
            bk = Booking(
                booking_code=f"DEMO-BK-{idx:04d}-C{b_i + 1}",
                student_id=student.id,
                enrollment_id=enr.id,
                course_id=course.id,
                instructor_id=instr.id,
                vehicle_id=veh.id,
                start_time=start_dt,
                end_time=end_dt,
                duration_minutes=course.lesson_duration_minutes,
                status=BookingStatus.COMPLETED,
                notes=f"{DEMO_NOTE_TAG} Completed practical lesson",
            )
            db.add(bk)
            db.flush()
            db.add(
                DrivingSession(
                    booking_id=bk.id,
                    actual_start_at=start_dt,
                    actual_end_at=end_dt,
                    attendance_marked=True,
                    instructor_notes=f"{DEMO_NOTE_TAG} Completed {stage} practice",
                    lesson_outcome="completed",
                )
            )
            bookings_created += 1

        # Upcoming / Today / Missed / Rescheduled lesson for active learners
        if stage != "Completed":
            # Give first 16 active students a lesson today so instructors have Today's Lessons
            if idx <= 20:
                up_start = datetime.combine(today, time(9 + (idx % 7), 0), tzinfo=timezone.utc)
            else:
                up_start = datetime.combine(
                    today + timedelta(days=1 + (idx % 7)),
                    time(slot_hour, 0),
                    tzinfo=timezone.utc,
                )
            up_end = up_start + timedelta(minutes=course.lesson_duration_minutes)
            up_status = BookingStatus.NO_SHOW if idx % 11 == 0 else BookingStatus.SCHEDULED
            db.add(
                Booking(
                    booking_code=f"DEMO-BK-{idx:04d}-UP",
                    student_id=student.id,
                    enrollment_id=enr.id,
                    course_id=course.id,
                    instructor_id=instr.id,
                    vehicle_id=veh.id,
                    start_time=up_start,
                    end_time=up_end,
                    duration_minutes=course.lesson_duration_minutes,
                    status=up_status,
                    notes=f"{DEMO_NOTE_TAG} Upcoming/status lesson",
                )
            )
            bookings_created += 1

        # Skill Assessments (historical progression)
        skills = _SKILL_PROGRESSION[stage]
        for s_i, (skill_name, rating) in enumerate(skills):
            assess_dt = created_at + timedelta(days=max(1, (days_ago // (len(skills) + 1)) * (s_i + 1)))
            if assess_dt > now:
                assess_dt = now - timedelta(hours=s_i + 1)
            db.add(
                DrivingSkillAssessment(
                    student_id=student.id,
                    instructor_id=instr.id,
                    skill_name=skill_name,
                    rating=rating,
                    notes=f"{DEMO_NOTE_TAG} Instructor skill evaluation ({stage})",
                    assessed_at=assess_dt,
                )
            )
            assessments_created += 1

        # Theory tests for Advanced & Completed students
        if stage in ("Advanced", "Completed"):
            score = Decimal("85.00") if stage == "Completed" else Decimal("70.00")
            db.add(
                TheoryTest(
                    student_id=student.id,
                    test_date=(now - timedelta(days=rng.randint(2, 20))).date(),
                    question_count=20,
                    correct_answers=17 if stage == "Completed" else 14,
                    score_percent=score,
                    passing_threshold_percent=Decimal("60.00"),
                    passed=True,
                    attempt_number=1,
                    notes=f"{DEMO_NOTE_TAG} Mock RTO theory test",
                )
            )

    db.commit()

    # 4. Seed Vehicle Intelligence, Documents, Maintenance, Fuel & Simulated OBD-II for 8 Demo Vehicles
    intel_counts = _seed_demo_vehicle_intelligence(db, demo_vehicles, demo_instructors, today, now)

    # 5. Seed Demo RTO Offices, LL/DL Applications & RTO Tests
    rto_counts = _seed_demo_rto_records(db, demo_vehicles, today)

    # 6. Enforce deterministic 34 / 33 / 33 split across DEMO-INST-001, 002, 003
    _rebalance_demo_assignments_3_instructors(db)

    # 7. Populate complete demo data for existing demo.student@drivex.app (if present)
    _seed_legacy_demo_student(db, demo_vehicles, course_by_code, today, now)

    db.commit()
    return {
        "instructors_created": instructors_created,
        "students_created": students_created,
        "bookings_created": bookings_created,
        "payments_created": payments_created,
        "assessments_created": assessments_created,
        **intel_counts,
        **rto_counts,
    }


def _seed_demo_vehicle_intelligence(
    db: Session,
    demo_vehicles: list[Vehicle],
    demo_instructors: list[Instructor],
    today: date,
    now: datetime,
) -> dict[str, int]:
    """Idempotently seed documents, instructor assignments, maintenance, fuel & simulated OBD-II."""
    fuel_created = 0
    maint_created = 0
    alerts_created = 0

    car_instructors = [i for i in demo_instructors if "car" in i.qualified_vehicles]
    scooter_instructors = [i for i in demo_instructors if "two_wheeler" in i.qualified_vehicles]

    for idx, veh in enumerate(demo_vehicles, start=1):
        # Assign qualified instructor to vehicle
        has_assign = db.scalar(
            select(VehicleInstructorAssignment.id).where(
                VehicleInstructorAssignment.vehicle_id == veh.id,
                VehicleInstructorAssignment.is_active.is_(True),
            )
        )
        if has_assign is None:
            pool = scooter_instructors if veh.category == VehicleCategory.TWO_WHEELER else car_instructors
            if pool:
                db.add(
                    VehicleInstructorAssignment(
                        vehicle_id=veh.id,
                        instructor_id=pool[(idx - 1) % len(pool)].id,
                        is_active=True,
                        notes=f"{DEMO_NOTE_TAG} Primary vehicle assignment",
                    )
                )

        # Vehicle Documents (RC, Insurance, PUC)
        has_docs = db.scalar(select(VehicleDocument.id).where(VehicleDocument.vehicle_id == veh.id))
        if has_docs is None:
            ins_days = 18 if idx in (2, 5) else (140 + idx * 25)
            puc_days = 22 if idx == 4 else (90 + idx * 15)
            db.add_all([
                VehicleDocument(
                    vehicle_id=veh.id,
                    doc_type="rc",
                    document_number=f"DEMO-RC-{idx:04d}",
                    issue_date=today - timedelta(days=700),
                    expiry_date=today + timedelta(days=1800),
                    status=DocumentStatus.VERIFIED,
                ),
                VehicleDocument(
                    vehicle_id=veh.id,
                    doc_type="insurance",
                    document_number=f"DEMO-INS-{idx:04d}",
                    issue_date=today - timedelta(days=345),
                    expiry_date=today + timedelta(days=ins_days),
                    status=DocumentStatus.VERIFIED,
                ),
                VehicleDocument(
                    vehicle_id=veh.id,
                    doc_type="puc",
                    document_number=f"DEMO-PUC-{idx:04d}",
                    issue_date=today - timedelta(days=150),
                    expiry_date=today + timedelta(days=puc_days),
                    status=DocumentStatus.VERIFIED,
                ),
            ])

        # Maintenance History (3 records across last 6 months)
        has_maint = db.scalar(select(VehicleMaintenance.id).where(VehicleMaintenance.vehicle_id == veh.id))
        if has_maint is None:
            base_odo = max(5000, veh.odometer_km - 4000)
            due_days = 7 if idx in (3, 6) else 75
            db.add_all([
                VehicleMaintenance(
                    vehicle_id=veh.id,
                    maintenance_type=MaintenanceType.ROUTINE_SERVICE,
                    status=MaintenanceStatus.COMPLETED,
                    service_date=today - timedelta(days=135),
                    odometer_km=base_odo,
                    description=f"{DEMO_NOTE_TAG} Periodic oil & filter service",
                    workshop="DriveX Partner Service Center (Demo)",
                    cost_inr=3200 + idx * 250,
                    next_service_due_date=today - timedelta(days=45),
                    next_service_due_km=base_odo + 2500,
                ),
                VehicleMaintenance(
                    vehicle_id=veh.id,
                    maintenance_type=MaintenanceType.INSPECTION,
                    status=MaintenanceStatus.COMPLETED,
                    service_date=today - timedelta(days=75),
                    odometer_km=base_odo + 1800,
                    description=f"{DEMO_NOTE_TAG} Dual-control pedal & brake inspection",
                    workshop="DriveX Partner Service Center (Demo)",
                    cost_inr=1800 + idx * 150,
                    next_service_due_date=today + timedelta(days=due_days),
                    next_service_due_km=veh.odometer_km + (200 if idx in (3, 6) else 2500),
                ),
                VehicleMaintenance(
                    vehicle_id=veh.id,
                    maintenance_type=MaintenanceType.REPAIR if idx in (3, 6) else MaintenanceType.ROUTINE_SERVICE,
                    status=MaintenanceStatus.SCHEDULED if idx in (3, 6) else MaintenanceStatus.COMPLETED,
                    service_date=today + timedelta(days=5) if idx in (3, 6) else today - timedelta(days=20),
                    odometer_km=veh.odometer_km,
                    description=f"{DEMO_NOTE_TAG} Clutch plate & brake pad check",
                    workshop="DriveX Partner Service Center (Demo)",
                    cost_inr=4500 + idx * 300,
                    next_service_due_date=today + timedelta(days=due_days),
                    next_service_due_km=veh.odometer_km + 3000,
                ),
            ])
            maint_created += 3

        # Fuel Expenses (4 chronological entries so km/l efficiency is computed cleanly)
        has_fuel = db.scalar(select(VehicleFuelExpense.id).where(VehicleFuelExpense.vehicle_id == veh.id))
        if has_fuel is None:
            is_scooter = veh.category == VehicleCategory.TWO_WHEELER
            km_per_l = 42.0 if is_scooter else (11.5 if idx in (3, 5) else 16.5)
            odo = max(4000, veh.odometer_km - 1800)
            for f_i in range(4):
                liters = 5.0 if is_scooter else 28.0
                odo += int(liters * km_per_l)
                db.add(
                    VehicleFuelExpense(
                        vehicle_id=veh.id,
                        expense_date=today - timedelta(days=105 - f_i * 30),
                        quantity_liters=liters,
                        amount_inr=int(liters * 104),
                        odometer_km=odo,
                        notes=f"{DEMO_NOTE_TAG} Fuel log #{f_i + 1}",
                    )
                )
                fuel_created += 1

        # Simulated OBD-II Telemetry Snapshot
        has_snap = db.scalar(
            select(VehicleTelemetrySnapshot.id).where(VehicleTelemetrySnapshot.vehicle_id == veh.id)
        )
        if has_snap is None:
            db.add(
                VehicleTelemetrySnapshot(
                    vehicle_id=veh.id,
                    adapter_name="SIMULATED DEMO OBD-II",
                    odometer_km=veh.odometer_km,
                    engine_rpm=820,
                    coolant_temp_c=91.5 if idx != 3 else 106.2,
                    battery_voltage=12.6 if idx != 6 else 11.6,
                    fuel_level_percent=65.0 - idx * 4.0,
                    raw_metadata={"simulated": True, "label": "SIMULATED DEMO DATA"},
                    recorded_at=now - timedelta(hours=idx * 2),
                )
            )

        # Diagnostic Indications (NEVER auto-cleared or confirmed)
        has_dtc = db.scalar(
            select(VehicleDiagnosticCode.id).where(VehicleDiagnosticCode.vehicle_id == veh.id)
        )
        if has_dtc is None and idx in (3, 6):
            code = "P0128" if idx == 3 else "P0562"
            desc = (
                "SIMULATED DEMO DATA: Coolant Thermostat Below Regulating Temp"
                if idx == 3
                else "SIMULATED DEMO DATA: System Voltage Low Indication"
            )
            db.add(
                VehicleDiagnosticCode(
                    vehicle_id=veh.id,
                    dtc_code=code,
                    description=desc,
                    severity=AlertSeverity.WARNING,
                    status=DTCStatus.INDICATION,
                    source="simulated_demo_obd",
                    technician_notes=f"{DEMO_NOTE_TAG} Diagnostic indication only — requires inspection.",
                    detected_at=now - timedelta(days=2),
                )
            )

        # Maintenance Alerts
        has_alert = db.scalar(
            select(VehicleMaintenanceAlert.id).where(VehicleMaintenanceAlert.vehicle_id == veh.id)
        )
        if has_alert is None:
            if idx in (2, 5):
                db.add(
                    VehicleMaintenanceAlert(
                        vehicle_id=veh.id,
                        alert_type="insurance_expiry_soon",
                        severity=AlertSeverity.WARNING,
                        message=f"{DEMO_NOTE_TAG} Insurance expires within 20 days for {veh.registration_number}.",
                    )
                )
                alerts_created += 1
            if idx in (3, 6):
                db.add(
                    VehicleMaintenanceAlert(
                        vehicle_id=veh.id,
                        alert_type="service_due",
                        severity=AlertSeverity.CRITICAL if idx == 3 else AlertSeverity.WARNING,
                        message=f"{DEMO_NOTE_TAG} Scheduled servicing due for {veh.registration_number}.",
                    )
                )
                alerts_created += 1

    return {
        "fuel_records_created": fuel_created,
        "maintenance_records_created": maint_created,
        "alerts_created": alerts_created,
    }


def _seed_demo_rto_records(db: Session, demo_vehicles: list[Vehicle], today: date) -> dict[str, int]:
    """Idempotently seed fictional demo RTO offices, LL/DL applications, and RTO tests."""
    office_specs = [
        ("DEMO-MH12", "Pune Central Demo RTO", "Sangamwadi Demo Road, Pune", "Pune", "Maharashtra"),
        ("DEMO-MH01", "Mumbai South Demo RTO", "Tardeo Demo Complex, Mumbai", "Mumbai", "Maharashtra"),
        ("DEMO-KA01", "Bengaluru Central Demo RTO", "Koramangala Demo Block", "Bengaluru", "Karnataka"),
        ("DEMO-DL01", "Delhi North Demo RTO", "Mall Road Demo Zone", "New Delhi", "Delhi"),
    ]
    offices: list[RTOOffice] = []
    offices_created = 0
    for code, name, addr, city, state in office_specs:
        off = db.scalar(select(RTOOffice).where(RTOOffice.rto_code == code))
        if off is None:
            off = RTOOffice(
                rto_code=code,
                name=name,
                address=addr,
                city=city,
                state=state,
                contact_phone="000-0000-DEMO",
                contact_email=f"{code.lower()}@{DEMO_EMAIL_DOMAIN}",
                is_active=True,
            )
            db.add(off)
            db.flush()
            offices_created += 1
        offices.append(off)

    demo_students = list(
        db.scalars(
            select(Student)
            .where(Student.student_code.like("DEMO-STU-%"))
            .order_by(Student.student_code.asc())
        ).all()
    )
    car_veh = next((v for v in demo_vehicles if v.category == VehicleCategory.CAR), None)
    scoot_veh = next((v for v in demo_vehicles if v.category == VehicleCategory.TWO_WHEELER), None)

    ll_created = 0
    dl_created = 0
    tests_created = 0

    ll_statuses_early = [
        LLStatus.DRAFT,
        LLStatus.DOCUMENTS_PENDING,
        LLStatus.SUBMITTED,
        LLStatus.UNDER_REVIEW,
        LLStatus.APPROVED,
        LLStatus.REJECTED,
    ]

    for idx, st in enumerate(demo_students, start=1):
        ll_ref = f"DEMO-LL-{idx:04d}"
        existing_ll = db.scalar(
            select(LearnerLicenceApplication).where(LearnerLicenceApplication.application_ref == ll_ref)
        )
        if existing_ll is not None:
            continue

        stage = "Completed" if st.status == StudentStatus.COMPLETED else (
            "Advanced" if "Advanced" in (st.notes or "") else (
                "Intermediate" if "Intermediate" in (st.notes or "") else "Beginner"
            )
        )
        off = offices[(idx - 1) % len(offices)]
        enr = db.scalar(select(Enrollment).where(Enrollment.student_id == st.id))
        is_two = enr is not None and enr.course is not None and enr.course.vehicle_type == VehicleCategory.TWO_WHEELER
        cat_list = ["two_wheeler"] if is_two else ["car"]
        v_cat = VehicleCategory.TWO_WHEELER if is_two else VehicleCategory.CAR

        if stage in ("Advanced", "Completed"):
            ll_status = LLStatus.ISSUED
            sub_date = today - timedelta(days=75 + (idx % 30))
            iss_date = sub_date + timedelta(days=10)
            exp_date = iss_date + timedelta(days=180)
            earliest_dl = iss_date + timedelta(days=30)
            ll_num = f"DEMO-MH12-LL-{20260000 + idx}"
        else:
            ll_status = ll_statuses_early[idx % len(ll_statuses_early)]
            sub_date = None if ll_status == LLStatus.DRAFT else today - timedelta(days=5 + (idx % 20))
            iss_date = None
            exp_date = None
            earliest_dl = None
            ll_num = None

        ll = LearnerLicenceApplication(
            application_ref=ll_ref,
            student_id=st.id,
            rto_office_id=off.id,
            vehicle_categories=cat_list,
            status=ll_status,
            submission_date=sub_date,
            ll_number=ll_num,
            issue_date=iss_date,
            expiry_date=exp_date,
            earliest_dl_test_date=earliest_dl,
            notes=f"{DEMO_NOTE_TAG} Demo LL application ({ll_status.value})",
        )
        db.add(ll)
        db.flush()
        ll_created += 1

        if ll_status == LLStatus.ISSUED:
            dl_ref = f"DEMO-DL-{idx:04d}"
            if stage == "Completed":
                dl_status = DLStatus.ISSUED
                dl_num = f"DEMO-MH12-DL-{20260000 + idx}"
                dl_iss = today - timedelta(days=5 + (idx % 10))
                dl_exp = dl_iss + timedelta(days=365 * 20)
            else:
                dl_status = [DLStatus.SUBMITTED, DLStatus.UNDER_REVIEW, DLStatus.APPROVED][idx % 3]
                dl_num = None
                dl_iss = None
                dl_exp = None

            dl = DrivingLicenceApplication(
                application_ref=dl_ref,
                student_id=st.id,
                ll_application_id=ll.id,
                rto_office_id=off.id,
                vehicle_categories=cat_list,
                status=dl_status,
                submission_date=today - timedelta(days=15),
                dl_number=dl_num,
                issue_date=dl_iss,
                expiry_date=dl_exp,
                notes=f"{DEMO_NOTE_TAG} Demo DL application ({dl_status.value})",
            )
            db.add(dl)
            db.flush()
            dl_created += 1

            # RTO Test / Retest records
            t_ref = f"DEMO-TEST-{idx:04d}"
            if stage == "Completed":
                outcome = RTOTestOutcome.PASSED
                t_date = today - timedelta(days=8 + (idx % 12))
            elif idx % 4 == 0:
                outcome = RTOTestOutcome.FAILED
                t_date = today - timedelta(days=10)
            elif idx % 5 == 0:
                outcome = RTOTestOutcome.RESCHEDULED
                t_date = today + timedelta(days=6)
            else:
                outcome = RTOTestOutcome.PENDING
                t_date = today + timedelta(days=3 + (idx % 10))

            t1 = RTOTest(
                booking_ref=t_ref,
                student_id=st.id,
                ll_application_id=ll.id,
                dl_application_id=dl.id,
                rto_office_id=off.id,
                test_type="two_wheeler" if is_two else "four_wheeler",
                vehicle_category=v_cat,
                assigned_vehicle_id=(scoot_veh.id if is_two else car_veh.id) if (scoot_veh or car_veh) else None,
                test_date=t_date,
                test_time=time(10 + (idx % 5), 0),
                attempt_number=1,
                outcome=outcome,
                instructor_notes=f"{DEMO_NOTE_TAG} Examiner: Demo Inspector #{(idx % 4) + 1}",
                preparation_notes=f"{DEMO_NOTE_TAG} Road & parking test",
            )
            db.add(t1)
            db.flush()
            tests_created += 1

            if outcome == RTOTestOutcome.FAILED:
                db.add(
                    RTOTest(
                        booking_ref=f"DEMO-TEST-{idx:04d}-R2",
                        student_id=st.id,
                        ll_application_id=ll.id,
                        dl_application_id=dl.id,
                        rto_office_id=off.id,
                        test_type="two_wheeler" if is_two else "four_wheeler",
                        vehicle_category=v_cat,
                        assigned_vehicle_id=(scoot_veh.id if is_two else car_veh.id) if (scoot_veh or car_veh) else None,
                        test_date=today + timedelta(days=9),
                        test_time=time(11, 0),
                        attempt_number=2,
                        rescheduled_from_test_id=t1.id,
                        outcome=RTOTestOutcome.PENDING,
                        instructor_notes=f"{DEMO_NOTE_TAG} Retest scheduled",
                    )
                )
                tests_created += 1

    return {
        "rto_offices_created": offices_created,
        "ll_apps_created": ll_created,
        "dl_apps_created": dl_created,
        "rto_tests_created": tests_created,
    }


def _rebalance_demo_assignments_3_instructors(db: Session) -> None:
    """Ensure 100 DEMO-STU-* students are split 34 / 33 / 33 across DEMO-INST-001..003 only."""
    target_codes = ["DEMO-INST-001", "DEMO-INST-002", "DEMO-INST-003"]
    instructors_by_code = {
        c: db.scalar(select(Instructor).where(Instructor.instructor_code == c))
        for c in target_codes
    }
    if any(v is None for v in instructors_by_code.values()):
        return

    for inst in instructors_by_code.values():
        if inst is not None and set(inst.qualified_vehicles or []) != {"car", "two_wheeler"}:
            inst.qualified_vehicles = ["car", "two_wheeler"]

    demo_students = list(
        db.scalars(
            select(Student)
            .where(Student.student_code.like("DEMO-STU-%"))
            .order_by(Student.student_code.asc())
        ).all()
    )
    for pos, st in enumerate(demo_students):
        target_code = "DEMO-INST-001" if pos < 34 else ("DEMO-INST-002" if pos < 67 else "DEMO-INST-003")
        target_instr = instructors_by_code[target_code]
        assert target_instr is not None

        active_assigns = list(
            db.scalars(
                select(StudentInstructorAssignment).where(
                    StudentInstructorAssignment.student_id == st.id,
                    StudentInstructorAssignment.is_active.is_(True),
                )
            ).all()
        )
        if active_assigns:
            primary = active_assigns[0]
            if primary.instructor_id != target_instr.id:
                primary.instructor_id = target_instr.id
            for extra in active_assigns[1:]:
                extra.is_active = False
        else:
            enr = db.scalar(select(Enrollment).where(Enrollment.student_id == st.id))
            v_cat = enr.course.vehicle_type if enr and enr.course else VehicleCategory.CAR
            db.add(
                StudentInstructorAssignment(
                    student_id=st.id,
                    instructor_id=target_instr.id,
                    vehicle_category=v_cat,
                    is_active=True,
                    notes=f"{DEMO_NOTE_TAG} Auto-assigned",
                )
            )

        for bk in db.scalars(
            select(Booking).where(
                Booking.student_id == st.id,
                Booking.booking_code.like("DEMO-%"),
                Booking.instructor_id != target_instr.id,
            )
        ).all():
            bk.instructor_id = target_instr.id

        for sk in db.scalars(
            select(DrivingSkillAssessment).where(
                DrivingSkillAssessment.student_id == st.id,
                DrivingSkillAssessment.notes.like(f"{DEMO_NOTE_TAG}%"),
                DrivingSkillAssessment.instructor_id != target_instr.id,
            )
        ).all():
            sk.instructor_id = target_instr.id


def _seed_legacy_demo_student(
    db: Session,
    demo_vehicles: list[Vehicle],
    course_by_code: dict,
    today: date,
    now: datetime,
) -> None:
    """Idempotently populate demo.student@drivex.app without duplicating users or touching 34/33/33."""
    user = db.scalar(select(User).where(User.email == "demo.student@drivex.app"))
    if user is None or user.role != UserRole.STUDENT:
        return

    student = db.scalar(select(Student).where(Student.user_id == user.id))
    if student is None:
        return

    if not student.address:
        student.address = "42 FC Road, Shivajinagar, Pune 411004"
    if not student.date_of_birth:
        student.date_of_birth = date(2001, 5, 14)
    if student.emergency_contact_name == "Pending Update":
        student.emergency_contact_name = "Suresh Sharma"
    if student.emergency_contact_phone == "Pending":
        student.emergency_contact_phone = "9820011223"
    if not student.emergency_contact_relation:
        student.emergency_contact_relation = "Father"
    if not student.notes:
        student.notes = f"{DEMO_NOTE_TAG} Primary demo student account"

    instr1 = db.scalar(select(Instructor).where(Instructor.instructor_code == "DEMO-INST-001"))
    car_veh = next((v for v in demo_vehicles if v.category == VehicleCategory.CAR), None)
    course = course_by_code.get("CAR_LICENCE") or next(iter(course_by_code.values()), None)
    if instr1 is None or car_veh is None or course is None:
        return

    # Ensure active assignment to Instructor 1 (DEMO-INST-001)
    active_assigns = list(
        db.scalars(
            select(StudentInstructorAssignment).where(
                StudentInstructorAssignment.student_id == student.id,
                StudentInstructorAssignment.is_active.is_(True),
            )
        ).all()
    )
    if active_assigns:
        active_assigns[0].instructor_id = instr1.id
        active_assigns[0].vehicle_category = course.vehicle_type
        active_assigns[0].notes = f"{DEMO_NOTE_TAG} Assigned to Instructor 1"
        for extra in active_assigns[1:]:
            extra.is_active = False
    else:
        db.add(
            StudentInstructorAssignment(
                student_id=student.id,
                instructor_id=instr1.id,
                vehicle_category=course.vehicle_type,
                is_active=True,
                assigned_at=now - timedelta(days=45),
                notes=f"{DEMO_NOTE_TAG} Assigned to Instructor 1",
            )
        )

    # Enrollment
    enr = db.scalar(select(Enrollment).where(Enrollment.student_id == student.id))
    if enr is None:
        enr_dt = now - timedelta(days=45)
        enr = Enrollment(
            student_id=student.id,
            course_id=course.id,
            status=EnrollmentStatus.ACTIVE,
            extra_lessons=0,
            total_lessons_allocated=course.lessons_count,
            lessons_completed=12,
            fee_snapshot_inr=course.base_fee_inr,
            amount_paid_inr=7500,
            enrolled_at=enr_dt,
            expires_at=enr_dt + timedelta(days=course.validity_days),
            notes=f"{DEMO_NOTE_TAG} Car + Licence enrollment",
        )
        db.add(enr)
        db.flush()

    # Invoice & Payment
    if db.scalar(select(Invoice.id).where(Invoice.invoice_number == "DEMO-INV-LEG-001")) is None:
        inv = Invoice(
            invoice_number="DEMO-INV-LEG-001",
            student_id=student.id,
            enrollment_id=enr.id,
            invoice_date=today - timedelta(days=45),
            due_date=today + timedelta(days=15),
            status=InvoiceStatus.PARTIALLY_PAID,
            subtotal_tuition=Decimal("10500.00"),
            gst_total=Decimal("0.00"),
            govt_fee_total=Decimal("0.00"),
            discount_total=Decimal("0.00"),
            adjustment_total=Decimal("0.00"),
            total_amount=Decimal("10500.00"),
            amount_paid=Decimal("7500.00"),
            balance_due=Decimal("3000.00"),
            notes=f"{DEMO_NOTE_TAG} Course fee invoice",
        )
        db.add(inv)
        db.flush()
        db.add(
            InvoiceItem(
                invoice_id=inv.id,
                item_type=InvoiceItemType.TUITION,
                description=f"{course.name} Tuition Fee",
                quantity=1,
                unit_price=Decimal("10500.00"),
                tax_rate_percent=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
                line_total=Decimal("10500.00"),
            )
        )
        db.add(
            Payment(
                receipt_number="DEMO-RCPT-LEG-001",
                invoice_id=inv.id,
                student_id=student.id,
                amount=Decimal("7500.00"),
                payment_method=PaymentMethod.UPI,
                status=PaymentStatus.SUCCESSFUL,
                reference_number="DEMO-REF-LEG-001",
                payment_date=today - timedelta(days=44),
                notes=f"{DEMO_NOTE_TAG} Initial installment",
            )
        )

    # Bookings & DrivingSessions
    if db.scalar(select(Booking.id).where(Booking.booking_code == "DEMO-BK-LEG-C1")) is None:
        remarks_list = [
            "Good mirror checks and smooth clutch release.",
            "Practiced lane discipline on urban arterial road.",
            "Improved hill start control without rollback.",
            "Completed parallel parking between cones cleanly.",
            "Practiced 3-point turn and reverse steering.",
            "Strong traffic signal anticipation and braking.",
        ]
        for idx_b, rem in enumerate(remarks_list, start=1):
            st_dt = datetime.combine(today - timedelta(days=42 - idx_b * 6), time(10, 0), tzinfo=timezone.utc)
            en_dt = st_dt + timedelta(minutes=45)
            bk = Booking(
                booking_code=f"DEMO-BK-LEG-C{idx_b}",
                student_id=student.id,
                enrollment_id=enr.id,
                course_id=course.id,
                instructor_id=instr1.id,
                vehicle_id=car_veh.id,
                start_time=st_dt,
                end_time=en_dt,
                duration_minutes=45,
                status=BookingStatus.COMPLETED,
                notes=f"{DEMO_NOTE_TAG} Practical lesson #{idx_b}",
            )
            db.add(bk)
            db.flush()
            db.add(
                DrivingSession(
                    booking_id=bk.id,
                    actual_start_at=st_dt,
                    actual_end_at=en_dt,
                    attendance_marked=True,
                    instructor_notes=f"{DEMO_NOTE_TAG} {rem}",
                    lesson_outcome="completed",
                )
            )
        # 1 missed & 2 upcoming lessons
        m_dt = datetime.combine(today - timedelta(days=12), time(10, 0), tzinfo=timezone.utc)
        db.add(
            Booking(
                booking_code="DEMO-BK-LEG-M1",
                student_id=student.id,
                enrollment_id=enr.id,
                course_id=course.id,
                instructor_id=instr1.id,
                vehicle_id=car_veh.id,
                start_time=m_dt,
                end_time=m_dt + timedelta(minutes=45),
                duration_minutes=45,
                status=BookingStatus.NO_SHOW,
                notes=f"{DEMO_NOTE_TAG} Student absent",
            )
        )
        for u_i in (1, 2):
            u_dt = datetime.combine(today + timedelta(days=u_i * 2), time(10, 0), tzinfo=timezone.utc)
            db.add(
                Booking(
                    booking_code=f"DEMO-BK-LEG-UP{u_i}",
                    student_id=student.id,
                    enrollment_id=enr.id,
                    course_id=course.id,
                    instructor_id=instr1.id,
                    vehicle_id=car_veh.id,
                    start_time=u_dt,
                    end_time=u_dt + timedelta(minutes=45),
                    duration_minutes=45,
                    status=BookingStatus.SCHEDULED,
                    notes=f"{DEMO_NOTE_TAG} Upcoming practical lesson #{u_i}",
                )
            )

    # Skill Assessments (progressive history)
    if db.scalar(select(DrivingSkillAssessment.id).where(DrivingSkillAssessment.student_id == student.id)) is None:
        skill_entries = [
            ("Steering control", SkillRating.LEARNING, 35, "Initial steering grip practice", "Keep both hands at 9 and 3"),
            ("Steering control", SkillRating.COMPETENT, 10, "Steady lane tracking", "Ready for highway curves"),
            ("Clutch and gear control", SkillRating.LEARNING, 30, "Slight jerk on 1st to 2nd shift", "Release clutch slowly at bite point"),
            ("Clutch and gear control", SkillRating.NEEDS_PRACTICE, 8, "Much smoother downshifts", "Practice incline gear transitions"),
            ("Braking", SkillRating.COMPETENT, 18, "Progressive smooth stops", "Maintain safe following gap"),
            ("Parallel parking", SkillRating.NEEDS_PRACTICE, 6, "Good angle, minor curb distance issue", "Watch left ORVM during reverse"),
            ("Lane discipline", SkillRating.COMPETENT, 12, "Consistent indicator usage", "Continue scanning blind spots"),
            ("Hill start", SkillRating.COMPETENT, 5, "Zero rollback on ramp", "Confident handbrake release"),
        ]
        for s_name, rating, d_ago, fb, rec in skill_entries:
            db.add(
                DrivingSkillAssessment(
                    student_id=student.id,
                    instructor_id=instr1.id,
                    skill_name=s_name,
                    rating=rating,
                    notes=f"{DEMO_NOTE_TAG} {fb}",
                    recommendation=rec,
                    assessed_at=now - timedelta(days=d_ago),
                )
            )

    # Theory Test
    if db.scalar(select(TheoryTest.id).where(TheoryTest.student_id == student.id)) is None:
        db.add(
            TheoryTest(
                student_id=student.id,
                test_date=today - timedelta(days=20),
                question_count=20,
                correct_answers=16,
                score_percent=Decimal("80.00"),
                passing_threshold_percent=Decimal("60.00"),
                passed=True,
                attempt_number=1,
                notes=f"{DEMO_NOTE_TAG} Mock RTO Traffic Signs & Rules Test",
            )
        )

    # Licence & RTO
    off = db.scalar(select(RTOOffice).where(RTOOffice.rto_code == "DEMO-MH12"))
    if off is not None and db.scalar(
        select(LearnerLicenceApplication.id).where(LearnerLicenceApplication.application_ref == "DEMO-LL-LEG-001")
    ) is None:
        ll = LearnerLicenceApplication(
            application_ref="DEMO-LL-LEG-001",
            student_id=student.id,
            rto_office_id=off.id,
            vehicle_categories=["car"],
            status=LLStatus.ISSUED,
            submission_date=today - timedelta(days=40),
            ll_number="DEMO-MH12-LL-20269001",
            issue_date=today - timedelta(days=32),
            expiry_date=today + timedelta(days=148),
            earliest_dl_test_date=today - timedelta(days=2),
            notes=f"{DEMO_NOTE_TAG} Issued Learner Licence",
        )
        db.add(ll)
        db.flush()
        dl = DrivingLicenceApplication(
            application_ref="DEMO-DL-LEG-001",
            student_id=student.id,
            ll_application_id=ll.id,
            rto_office_id=off.id,
            vehicle_categories=["car"],
            status=DLStatus.UNDER_REVIEW,
            submission_date=today - timedelta(days=4),
            notes=f"{DEMO_NOTE_TAG} Driving Licence under review",
        )
        db.add(dl)
        db.flush()
        db.add(
            RTOTest(
                booking_ref="DEMO-TEST-LEG-001",
                student_id=student.id,
                ll_application_id=ll.id,
                dl_application_id=dl.id,
                rto_office_id=off.id,
                test_type="four_wheeler",
                vehicle_category=VehicleCategory.CAR,
                assigned_vehicle_id=car_veh.id,
                test_date=today + timedelta(days=5),
                test_time=time(10, 30),
                attempt_number=1,
                outcome=RTOTestOutcome.PENDING,
                instructor_notes=f"{DEMO_NOTE_TAG} Examiner: Demo Inspector #1",
                preparation_notes=f"{DEMO_NOTE_TAG} Track & road test scheduled",
            )
        )

    # Notifications
    if db.scalar(select(NotificationLog.id).where(NotificationLog.recipient_user_id == user.id)) is None:
        db.add_all([
            NotificationLog(
                recipient_user_id=user.id,
                event_type="skill_assessment_updated",
                channel="in_app",
                subject="Skill Assessment Updated",
                message=f"{DEMO_NOTE_TAG} Instructor Rajesh Nair marked Hill Start as Competent.",
                status="sent",
            ),
            NotificationLog(
                recipient_user_id=user.id,
                event_type="rto_test_scheduled",
                channel="in_app",
                subject="RTO Driving Test Scheduled",
                message=f"{DEMO_NOTE_TAG} Your 4-wheeler RTO test is scheduled in 5 days at Pune Central Demo RTO.",
                status="sent",
            ),
        ])


def purge_demo_data(db: Session) -> dict[str, int]:
    """Safely remove ONLY DEMO-marked records without touching genuine records."""
    demo_student_ids = list(
        db.scalars(select(Student.id).where(Student.student_code.like("DEMO-%"))).all()
    )
    demo_instr_ids = list(
        db.scalars(select(Instructor.id).where(Instructor.instructor_code.like("DEMO-%"))).all()
    )
    demo_booking_ids = list(
        db.scalars(select(Booking.id).where(Booking.booking_code.like("DEMO-%"))).all()
    )
    demo_inv_ids = list(
        db.scalars(select(Invoice.id).where(Invoice.invoice_number.like("DEMO-%"))).all()
    )

    demo_veh_ids = list(
        db.scalars(select(Vehicle.id).where(Vehicle.vehicle_code.like("DEMO-%"))).all()
    )

    if demo_booking_ids:
        db.execute(delete(DrivingSession).where(DrivingSession.booking_id.in_(demo_booking_ids)))
        db.execute(delete(Booking).where(Booking.id.in_(demo_booking_ids)))

    if demo_student_ids:
        db.execute(delete(RTOTest).where(RTOTest.student_id.in_(demo_student_ids)))
        db.execute(delete(DrivingLicenceApplication).where(DrivingLicenceApplication.student_id.in_(demo_student_ids)))
        db.execute(delete(LearnerLicenceApplication).where(LearnerLicenceApplication.student_id.in_(demo_student_ids)))
        db.execute(delete(DrivingSkillAssessment).where(DrivingSkillAssessment.student_id.in_(demo_student_ids)))
        db.execute(delete(TheoryTest).where(TheoryTest.student_id.in_(demo_student_ids)))
        db.execute(delete(Payment).where(Payment.student_id.in_(demo_student_ids)))
        if demo_inv_ids:
            db.execute(delete(InvoiceItem).where(InvoiceItem.invoice_id.in_(demo_inv_ids)))
            db.execute(delete(Invoice).where(Invoice.id.in_(demo_inv_ids)))
        db.execute(
            delete(StudentInstructorAssignment).where(
                StudentInstructorAssignment.student_id.in_(demo_student_ids)
            )
        )
        db.execute(delete(Enrollment).where(Enrollment.student_id.in_(demo_student_ids)))
        db.execute(delete(Student).where(Student.id.in_(demo_student_ids)))

    if demo_veh_ids:
        db.execute(delete(VehicleMaintenanceAlert).where(VehicleMaintenanceAlert.vehicle_id.in_(demo_veh_ids)))
        db.execute(delete(VehicleDiagnosticCode).where(VehicleDiagnosticCode.vehicle_id.in_(demo_veh_ids)))
        db.execute(delete(VehicleTelemetrySnapshot).where(VehicleTelemetrySnapshot.vehicle_id.in_(demo_veh_ids)))
        db.execute(delete(VehicleFuelExpense).where(VehicleFuelExpense.vehicle_id.in_(demo_veh_ids)))
        db.execute(delete(VehicleMaintenance).where(VehicleMaintenance.vehicle_id.in_(demo_veh_ids)))
        db.execute(delete(VehicleDocument).where(VehicleDocument.vehicle_id.in_(demo_veh_ids)))
        db.execute(delete(VehicleInstructorAssignment).where(VehicleInstructorAssignment.vehicle_id.in_(demo_veh_ids)))
        db.execute(delete(Vehicle).where(Vehicle.id.in_(demo_veh_ids)))

    db.execute(delete(RTOOffice).where(RTOOffice.rto_code.like("DEMO-%")))

    if demo_instr_ids:
        db.execute(delete(InstructorAttendance).where(InstructorAttendance.instructor_id.in_(demo_instr_ids)))
        db.execute(delete(InstructorAvailability).where(InstructorAvailability.instructor_id.in_(demo_instr_ids)))
        db.execute(delete(Instructor).where(Instructor.id.in_(demo_instr_ids)))

    deleted_users = db.execute(
        delete(User).where(User.email.like(f"%@{DEMO_EMAIL_DOMAIN}"))
    ).rowcount or 0

    db.commit()
    return {
        "students_deleted": len(demo_student_ids),
        "instructors_deleted": len(demo_instr_ids),
        "users_deleted": int(deleted_users),
    }
