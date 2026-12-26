"""Role-scoped dashboard endpoints returning live backend metrics."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.booking import ACTIVE_BOOKING_STATUSES, Booking, BookingStatus
from app.models.course import Course, ensure_default_courses
from app.models.finance import Invoice, InvoiceStatus, Payment, PaymentStatus
from app.models.instructor import (
    EmploymentStatus,
    Instructor,
    InstructorAttendance,
    InstructorAvailability,
    StudentInstructorAssignment,
)
from app.models.progress import DrivingSkillAssessment, SkillRating
from app.models.rto import DrivingLicenceApplication, LearnerLicenceApplication
from app.models.student import Enquiry, EnquiryStatus, Enrollment, EnrollmentStatus, Student, StudentStatus
from app.models.user import AuditLog, User, UserRole

router = APIRouter(prefix="/dashboards", tags=["Dashboards"])


def _serialize_course(c) -> dict:
    return {
        "id": c.id,
        "code": c.code,
        "name": c.name,
        "fee_inr": c.base_fee_inr,
        "lessons": c.lessons_count,
        "duration_minutes": c.lesson_duration_minutes,
        "includes_rto": c.includes_rto,
    }


@router.get("/admin")
def admin_dashboard(
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Admin dashboard overview backed by live database counts."""
    include_demo = get_settings().is_demo_mode_enabled
    courses = ensure_default_courses(db)
    user_q = select(func.count(User.id))
    active_stu_q = select(func.count(Student.id)).where(Student.status == StudentStatus.ACTIVE)
    total_stu_q = select(func.count(Student.id))
    instr_q = select(func.count(Instructor.id)).where(
        Instructor.employment_status == EmploymentStatus.ACTIVE
    )
    enr_q = select(Enrollment.status, Enrollment.expires_at)
    rev_q = select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.status == PaymentStatus.SUCCESSFUL
    )
    pend_q = select(func.coalesce(func.sum(Invoice.balance_due), 0)).where(
        Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE])
    )
    if not include_demo:
        user_q = user_q.where(User.email.not_like("%@demo.drivex.app"))
        active_stu_q = active_stu_q.where(Student.student_code.not_like("DEMO-%"))
        total_stu_q = total_stu_q.where(Student.student_code.not_like("DEMO-%"))
        instr_q = instr_q.where(Instructor.instructor_code.not_like("DEMO-%"))
        enr_q = enr_q.where(or_(Enrollment.notes.is_(None), Enrollment.notes.not_like("[DEMO]%")))
        rev_q = rev_q.where(Payment.receipt_number.not_like("DEMO-%"))
        pend_q = pend_q.where(Invoice.invoice_number.not_like("DEMO-%"))

    total_users = db.scalar(user_q) or 0
    active_students = db.scalar(active_stu_q) or 0
    total_students = db.scalar(total_stu_q) or 0
    open_enquiries = (
        db.scalar(
            select(func.count(Enquiry.id)).where(
                Enquiry.status.in_([EnquiryStatus.NEW, EnquiryStatus.CONTACTED, EnquiryStatus.FOLLOW_UP])
            )
        )
        or 0
    )
    registered_instructors = db.scalar(instr_q) or 0
    now = datetime.now(timezone.utc)
    all_enr = db.execute(enr_q).all()
    active_enrollments = sum(
        1
        for enr_status, expires_at in all_enr
        if enr_status == EnrollmentStatus.ACTIVE
        and (
            expires_at is None
            or (expires_at.replace(tzinfo=timezone.utc) if expires_at.tzinfo is None else expires_at) >= now
        )
    )
    expired_enrollments = sum(
        1
        for _enr_status, expires_at in all_enr
        if expires_at is not None
        and (expires_at.replace(tzinfo=timezone.utc) if expires_at.tzinfo is None else expires_at) < now
    )
    active_courses = db.scalar(select(func.count(Course.id)).where(Course.is_active.is_(True))) or 0
    inactive_courses = db.scalar(select(func.count(Course.id)).where(Course.is_active.is_(False))) or 0
    total_revenue_inr = float(db.scalar(rev_q) or 0)
    pending_payments_inr = float(db.scalar(pend_q) or 0)
    recent_events = list(db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(8)).all())

    return {
        "welcome_name": current_user.full_name,
        "role": current_user.role.value,
        "metrics": {
            "total_users": total_users,
            "registered_students": total_students,
            "active_students": active_students,
            "open_enquiries": open_enquiries,
            "registered_instructors": registered_instructors,
            "active_courses": active_courses,
            "inactive_courses": inactive_courses,
            "active_enrollments": active_enrollments,
            "expired_enrollments": expired_enrollments,
            "total_revenue_inr": total_revenue_inr,
            "pending_payments_inr": pending_payments_inr,
            "monthly_learner_target": 120,
            "dual_control_cars": 12,
            "training_scooters": 6,
            "instructor_capacity": 10,
        },
        "courses": [_serialize_course(c) for c in courses],
        "recent_audit_events": [
            {
                "id": ev.id,
                "action": ev.action,
                "resource_type": ev.resource_type,
                "created_at": ev.created_at.isoformat(),
            }
            for ev in recent_events
        ],
    }


def _shift_months(year: int, month: int, delta: int) -> tuple[int, int]:
    """Shift (year, month) by `delta` calendar months."""
    total = (year * 12 + (month - 1)) + delta
    return total // 12, (total % 12) + 1


def _build_time_buckets(today: date, range_key: str) -> tuple[date, str, list[tuple[str, str]]]:
    """Return (start_date, granularity, [(period_key, label), ...]) for the requested range."""
    if range_key in ("7d", "30d"):
        days = 7 if range_key == "7d" else 30
        start = today - timedelta(days=days - 1)
        buckets = [
            ((start + timedelta(days=i)).isoformat(), (start + timedelta(days=i)).strftime("%d %b"))
            for i in range(days)
        ]
        return start, "day", buckets

    months = 6 if range_key == "6m" else 12
    start_year, start_month = _shift_months(today.year, today.month, -(months - 1))
    start = date(start_year, start_month, 1)
    buckets = []
    for i in range(months):
        y, m = _shift_months(start_year, start_month, i)
        d = date(y, m, 1)
        buckets.append((f"{y:04d}-{m:02d}", d.strftime("%b %Y")))
    return start, "month", buckets


def _to_utc_date(dt: datetime) -> date:
    if dt.tzinfo is None:
        return dt.date()
    return dt.astimezone(timezone.utc).date()


_SKILL_SCORE_MAP: dict[SkillRating, float] = {
    SkillRating.NOT_STARTED: 0.0,
    SkillRating.LEARNING: 33.0,
    SkillRating.NEEDS_PRACTICE: 66.0,
    SkillRating.COMPETENT: 100.0,
}


def _classify_student_stage(
    student_status: StudentStatus,
    enrollments: list[tuple[EnrollmentStatus, int, int]],
    latest_skill_scores: list[float] | None = None,
) -> str:
    """Map a student's enrollment and instructor skill-assessment records into 5 learning stages."""
    if student_status == StudentStatus.COMPLETED:
        return "Completed"

    active_or_done = [e for e in enrollments if e[0] != EnrollmentStatus.CANCELLED]
    max_pct = 0.0
    for status, completed, allocated in active_or_done:
        if status == EnrollmentStatus.COMPLETED or (allocated > 0 and completed >= allocated):
            return "Completed"
        if allocated > 0 and completed > 0:
            max_pct = max(max_pct, (completed / allocated) * 100.0)

    if latest_skill_scores:
        avg_skill = sum(latest_skill_scores) / len(latest_skill_scores)
        max_pct = max(max_pct, avg_skill)

    if max_pct <= 0.0:
        return "Not Started"
    if max_pct < 35.0:
        return "Beginner"
    if max_pct < 70.0:
        return "Intermediate"
    if max_pct < 100.0:
        return "Advanced"
    return "Completed"


@router.get("/admin/analytics")
def admin_dashboard_analytics(
    range: Literal["7d", "30d", "6m", "1y"] = Query(default="6m"),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Time-filtered analytics for Admin Overview charts (enrollment, courses, progress, revenue)."""
    include_demo = get_settings().is_demo_mode_enabled
    today = datetime.now(timezone.utc).date()
    start_date, granularity, buckets = _build_time_buckets(today, range)
    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)

    # 1. Student Enrollment Trend
    enrollment_counts: dict[str, int] = {key: 0 for key, _ in buckets}
    stu_created_q = select(Student.created_at).where(Student.created_at >= start_dt)
    if not include_demo:
        stu_created_q = stu_created_q.where(Student.student_code.not_like("DEMO-%"))
    student_created_rows = db.scalars(stu_created_q).all()
    for created_at in student_created_rows:
        d = _to_utc_date(created_at)
        key = d.isoformat() if granularity == "day" else f"{d.year:04d}-{d.month:02d}"
        if key in enrollment_counts:
            enrollment_counts[key] += 1

    enrollment_trend = [
        {"period": key, "label": label, "count": enrollment_counts[key]}
        for key, label in buckets
    ]

    # 2. Course Distribution (non-cancelled enrollments in selected range)
    course_dist_q = (
        select(Course.name, func.count(Enrollment.id))
        .join(Enrollment, Enrollment.course_id == Course.id)
        .where(
            Enrollment.enrolled_at >= start_dt,
            Enrollment.status != EnrollmentStatus.CANCELLED,
        )
    )
    if not include_demo:
        course_dist_q = course_dist_q.where(
            or_(Enrollment.notes.is_(None), Enrollment.notes.not_like("[DEMO]%"))
        )
    course_rows = db.execute(
        course_dist_q.group_by(Course.id, Course.name).order_by(
            func.count(Enrollment.id).desc(), Course.name.asc()
        )
    ).all()
    total_course_enrollments = sum(int(row[1]) for row in course_rows)
    course_distribution = [
        {
            "course_name": row[0],
            "count": int(row[1]),
            "percentage": round((int(row[1]) / total_course_enrollments) * 100.0, 1)
            if total_course_enrollments > 0
            else 0.0,
        }
        for row in course_rows
    ]

    # 3. Student Progress Overview (students registered or enrolled in selected range)
    enr_rows_q = select(
        Enrollment.student_id,
        Enrollment.status,
        Enrollment.lessons_completed,
        Enrollment.total_lessons_allocated,
        Enrollment.enrolled_at,
    )
    skill_rows_q = select(
        DrivingSkillAssessment.student_id,
        DrivingSkillAssessment.skill_name,
        DrivingSkillAssessment.rating,
    )
    stu_rows_q = select(Student.id, Student.status, Student.created_at)
    if not include_demo:
        enr_rows_q = enr_rows_q.where(
            or_(Enrollment.notes.is_(None), Enrollment.notes.not_like("[DEMO]%"))
        )
        skill_rows_q = skill_rows_q.where(
            or_(
                DrivingSkillAssessment.notes.is_(None),
                DrivingSkillAssessment.notes.not_like("[DEMO]%"),
            )
        )
        stu_rows_q = stu_rows_q.where(Student.student_code.not_like("DEMO-%"))

    enrollment_rows = db.execute(enr_rows_q).all()
    enrollments_by_student: dict[int, list[tuple[EnrollmentStatus, int, int]]] = {}
    recently_enrolled_ids: set[int] = set()
    for sid, status, completed, allocated, enrolled_at in enrollment_rows:
        enrollments_by_student.setdefault(sid, []).append((status, int(completed), int(allocated)))
        if _to_utc_date(enrolled_at) >= start_date:
            recently_enrolled_ids.add(sid)

    # Latest instructor skill assessment score per (student_id, skill_name)
    skill_rows = db.execute(
        skill_rows_q.order_by(
            DrivingSkillAssessment.assessed_at.asc(), DrivingSkillAssessment.id.asc()
        )
    ).all()
    latest_skills_by_student: dict[int, dict[str, float]] = {}
    for sid, skill_name, rating in skill_rows:
        latest_skills_by_student.setdefault(sid, {})[skill_name] = _SKILL_SCORE_MAP.get(rating, 0.0)

    student_rows = db.execute(stu_rows_q).all()
    stage_order = ["Not Started", "Beginner", "Intermediate", "Advanced", "Completed"]
    stage_counts: dict[str, int] = {stage: 0 for stage in stage_order}
    for sid, s_status, created_at in student_rows:
        if _to_utc_date(created_at) >= start_date or sid in recently_enrolled_ids:
            skill_scores = list(latest_skills_by_student.get(sid, {}).values())
            stage = _classify_student_stage(
                s_status, enrollments_by_student.get(sid, []), skill_scores
            )
            stage_counts[stage] += 1

    progress_overview = [{"stage": stage, "count": stage_counts[stage]} for stage in stage_order]

    # 4. Revenue Analytics (successful payments in INR)
    revenue_totals: dict[str, Decimal] = {key: Decimal("0.00") for key, _ in buckets}
    pay_q = select(Payment.payment_date, Payment.amount).where(
        Payment.status == PaymentStatus.SUCCESSFUL,
        Payment.payment_date >= start_date,
    )
    if not include_demo:
        pay_q = pay_q.where(Payment.receipt_number.not_like("DEMO-%"))
    payment_rows = db.execute(pay_q).all()
    for pay_date, amount in payment_rows:
        key = pay_date.isoformat() if granularity == "day" else f"{pay_date.year:04d}-{pay_date.month:02d}"
        if key in revenue_totals:
            revenue_totals[key] += Decimal(amount)

    revenue_trend = [
        {"period": key, "label": label, "revenue_inr": float(round(revenue_totals[key], 2))}
        for key, label in buckets
    ]

    # 5. Instructor Performance Analytics (completed lessons & skill assessments logged)
    instr_list_q = select(
        Instructor.id, Instructor.full_name, Instructor.instructor_code, Instructor.employment_status
    )
    completed_q = select(Booking.instructor_id, func.count(Booking.id)).where(
        Booking.status == BookingStatus.COMPLETED, Booking.start_time >= start_dt
    )
    assess_q = select(DrivingSkillAssessment.instructor_id, DrivingSkillAssessment.rating).where(
        DrivingSkillAssessment.instructor_id.is_not(None),
        DrivingSkillAssessment.assessed_at >= start_dt,
    )
    if not include_demo:
        instr_list_q = instr_list_q.where(Instructor.instructor_code.not_like("DEMO-%"))
        completed_q = completed_q.where(Booking.booking_code.not_like("DEMO-%"))
        assess_q = assess_q.where(
            or_(
                DrivingSkillAssessment.notes.is_(None),
                DrivingSkillAssessment.notes.not_like("[DEMO]%"),
            )
        )

    instructors_rows = db.execute(instr_list_q.order_by(Instructor.full_name.asc())).all()
    completed_by_instr: dict[int, int] = {}
    for iid, cnt in db.execute(completed_q.group_by(Booking.instructor_id)).all():
        completed_by_instr[int(iid)] = int(cnt)

    assess_scores_by_instr: dict[int, list[float]] = {}
    for iid, rating in db.execute(assess_q).all():
        if iid is not None:
            assess_scores_by_instr.setdefault(int(iid), []).append(_SKILL_SCORE_MAP.get(rating, 0.0))

    instructor_performance = []
    for iid, full_name, code, emp_status in instructors_rows:
        completed_cnt = completed_by_instr.get(iid, 0)
        scores = assess_scores_by_instr.get(iid, [])
        if emp_status == EmploymentStatus.ACTIVE or completed_cnt > 0 or scores:
            instructor_performance.append(
                {
                    "instructor_name": full_name,
                    "instructor_code": code,
                    "completed_lessons": completed_cnt,
                    "assessments_logged": len(scores),
                    "avg_skill_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
                }
            )
    instructor_performance.sort(
        key=lambda x: (x["completed_lessons"], x["assessments_logged"]), reverse=True
    )

    return {
        "range": range,
        "granularity": granularity,
        "enrollment_trend": enrollment_trend,
        "course_distribution": course_distribution,
        "progress_overview": progress_overview,
        "revenue_trend": revenue_trend,
        "instructor_performance": instructor_performance,
    }


@router.get("/instructor/analytics")
def instructor_dashboard_analytics(
    range: Literal["7d", "30d", "6m", "1y"] = Query(default="6m"),
    current_user: User = Depends(require_roles(UserRole.INSTRUCTOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Role-scoped analytics for Instructor Overview using only assigned students and lessons."""
    today = datetime.now(timezone.utc).date()
    start_date, granularity, buckets = _build_time_buckets(today, range)
    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)

    stage_order = ["Not Started", "Beginner", "Intermediate", "Advanced", "Completed"]
    status_order = ["Scheduled", "Completed", "Missed", "Rescheduled"]

    instructor = db.scalar(select(Instructor).where(Instructor.user_id == current_user.id))
    if instructor is None:
        return {
            "range": range,
            "granularity": granularity,
            "linked": False,
            "assigned_students_count": 0,
            "student_progress": [{"stage": s, "count": 0} for s in stage_order],
            "weekly_driving_hours": [],
            "performance_improvement": [
                {"period": k, "label": lbl, "avg_score": None, "assessments_count": 0}
                for k, lbl in buckets
            ],
            "lesson_status_distribution": [
                {"status": s, "count": 0, "percentage": 0.0} for s in status_order
            ],
        }

    assigned_student_ids = list(
        db.scalars(
            select(StudentInstructorAssignment.student_id).where(
                StudentInstructorAssignment.instructor_id == instructor.id,
                StudentInstructorAssignment.is_active.is_(True),
            )
        ).all()
    )

    if not assigned_student_ids:
        return {
            "range": range,
            "granularity": granularity,
            "linked": True,
            "assigned_students_count": 0,
            "student_progress": [{"stage": s, "count": 0} for s in stage_order],
            "weekly_driving_hours": [],
            "performance_improvement": [
                {"period": k, "label": lbl, "avg_score": None, "assessments_count": 0}
                for k, lbl in buckets
            ],
            "lesson_status_distribution": [
                {"status": s, "count": 0, "percentage": 0.0} for s in status_order
            ],
        }

    # 1. My Students' Learning Progress (using assigned students' enrollments & skill assessments)
    enrollments_by_student: dict[int, list[tuple[EnrollmentStatus, int, int]]] = {}
    for sid, e_status, completed, allocated in db.execute(
        select(
            Enrollment.student_id,
            Enrollment.status,
            Enrollment.lessons_completed,
            Enrollment.total_lessons_allocated,
        ).where(Enrollment.student_id.in_(assigned_student_ids))
    ).all():
        enrollments_by_student.setdefault(sid, []).append((e_status, int(completed), int(allocated)))

    all_skill_rows = db.execute(
        select(
            DrivingSkillAssessment.student_id,
            DrivingSkillAssessment.skill_name,
            DrivingSkillAssessment.rating,
            DrivingSkillAssessment.assessed_at,
        )
        .where(DrivingSkillAssessment.student_id.in_(assigned_student_ids))
        .order_by(DrivingSkillAssessment.assessed_at.asc(), DrivingSkillAssessment.id.asc())
    ).all()

    latest_skills: dict[int, dict[str, float]] = {}
    perf_scores_by_bucket: dict[str, list[float]] = {k: [] for k, _ in buckets}
    for sid, skill_name, rating, assessed_at in all_skill_rows:
        score = _SKILL_SCORE_MAP.get(rating, 0.0)
        latest_skills.setdefault(sid, {})[skill_name] = score
        ad = _to_utc_date(assessed_at)
        if ad >= start_date:
            b_key = ad.isoformat() if granularity == "day" else f"{ad.year:04d}-{ad.month:02d}"
            if b_key in perf_scores_by_bucket:
                perf_scores_by_bucket[b_key].append(score)

    stage_counts: dict[str, int] = {s: 0 for s in stage_order}
    for sid, s_status in db.execute(
        select(Student.id, Student.status).where(Student.id.in_(assigned_student_ids))
    ).all():
        scores = list(latest_skills.get(sid, {}).values())
        stage = _classify_student_stage(s_status, enrollments_by_student.get(sid, []), scores)
        stage_counts[stage] += 1

    student_progress = [{"stage": s, "count": stage_counts[s]} for s in stage_order]

    # 2 & 4. Bookings scoped to this instructor & their assigned students in the date window
    booking_rows = db.execute(
        select(
            Booking.start_time,
            Booking.duration_minutes,
            Booking.status,
            Booking.rescheduled_from_id,
        ).where(
            Booking.instructor_id == instructor.id,
            Booking.student_id.in_(assigned_student_ids),
            Booking.start_time >= start_dt,
        )
    ).all()

    # Weekly Practical Driving Hours (grouped by Monday week start, or day for 7d)
    hours_buckets: dict[date, float] = {}
    if range == "7d":
        for i in range(7):
            hours_buckets[start_date + timedelta(days=i)] = 0.0
    else:
        cursor = start_date - timedelta(days=start_date.weekday())
        end_week = today - timedelta(days=today.weekday())
        while cursor <= end_week:
            hours_buckets[cursor] = 0.0
            cursor += timedelta(days=7)

    status_counts: dict[str, int] = {s: 0 for s in status_order}
    for start_time, duration_min, b_status, resched_id in booking_rows:
        bd = _to_utc_date(start_time)
        if b_status == BookingStatus.COMPLETED:
            status_counts["Completed"] += 1
            bucket_date = bd if range == "7d" else (bd - timedelta(days=bd.weekday()))
            if bucket_date in hours_buckets:
                hours_buckets[bucket_date] += int(duration_min) / 60.0
        elif b_status in (BookingStatus.NO_SHOW, BookingStatus.CANCELLED):
            status_counts["Missed"] += 1
        elif resched_id is not None:
            status_counts["Rescheduled"] += 1
        else:
            status_counts["Scheduled"] += 1

    weekly_driving_hours = [
        {
            "period": d.isoformat(),
            "label": d.strftime("%d %b") if range == "7d" else f"Wk {d.strftime('%d %b')}",
            "hours": round(hrs, 1),
        }
        for d, hrs in sorted(hours_buckets.items())
    ]

    # 3. Student Performance Improvement (average skill score over time)
    performance_improvement = []
    for k, lbl in buckets:
        vals = perf_scores_by_bucket[k]
        performance_improvement.append(
            {
                "period": k,
                "label": lbl,
                "avg_score": round(sum(vals) / len(vals), 1) if vals else None,
                "assessments_count": len(vals),
            }
        )

    total_lessons = sum(status_counts.values())
    lesson_status_distribution = [
        {
            "status": s,
            "count": status_counts[s],
            "percentage": round((status_counts[s] / total_lessons) * 100.0, 1)
            if total_lessons > 0
            else 0.0,
        }
        for s in status_order
        if total_lessons == 0 or status_counts[s] > 0
    ]

    return {
        "range": range,
        "granularity": granularity,
        "linked": True,
        "assigned_students_count": len(assigned_student_ids),
        "student_progress": student_progress,
        "weekly_driving_hours": weekly_driving_hours,
        "performance_improvement": performance_improvement,
        "lesson_status_distribution": lesson_status_distribution,
    }


@router.get("/instructor")
def instructor_dashboard(
    current_user: User = Depends(require_roles(UserRole.INSTRUCTOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Instructor dashboard overview backed by live profile, attendance, schedule, and assigned students."""
    instructor = db.scalar(select(Instructor).where(Instructor.user_id == current_user.id))
    if instructor is None:
        return {
            "welcome_name": current_user.full_name,
            "role": current_user.role.value,
            "instructor": None,
            "metrics": {
                "assigned_students": 0,
                "assigned_sessions_today": 0,
                "pending_lesson_reports": 0,
                "today_attendance": "Not Linked",
            },
            "assigned_students": [],
            "weekly_schedule": [],
            "today_lessons": [],
            "pending_reports": [],
        }

    today = datetime.now(timezone.utc).date()
    today_att = db.scalar(
        select(InstructorAttendance).where(
            InstructorAttendance.instructor_id == instructor.id,
            InstructorAttendance.attendance_date == today,
        )
    )
    assignments = list(
        db.scalars(
            select(StudentInstructorAssignment)
            .options(selectinload(StudentInstructorAssignment.student))
            .where(
                StudentInstructorAssignment.instructor_id == instructor.id,
                StudentInstructorAssignment.is_active.is_(True),
            )
            .order_by(StudentInstructorAssignment.assigned_at.desc())
        ).all()
    )
    weekly = list(
        db.scalars(
            select(InstructorAvailability)
            .where(InstructorAvailability.instructor_id == instructor.id)
            .order_by(InstructorAvailability.day_of_week.asc())
        ).all()
    )

    att_label = "Not Checked In"
    if today_att:
        if today_att.check_out_at:
            att_label = "Checked Out"
        elif today_att.check_in_at:
            att_label = "Checked In"
        else:
            att_label = today_att.status.value.replace("_", " ").title()

    today_start = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc)
    today_end = today_start + timedelta(days=1)
    today_bookings = list(
        db.scalars(
            select(Booking)
            .options(selectinload(Booking.student), selectinload(Booking.vehicle), selectinload(Booking.course))
            .where(
                Booking.instructor_id == instructor.id,
                Booking.start_time >= today_start,
                Booking.start_time < today_end,
            )
            .order_by(Booking.start_time.asc())
        ).all()
    )

    return {
        "welcome_name": current_user.full_name,
        "role": current_user.role.value,
        "instructor": {
            "id": instructor.id,
            "instructor_code": instructor.instructor_code,
            "full_name": instructor.full_name,
            "email": instructor.email,
            "phone": instructor.phone,
            "licence_number": instructor.licence_number,
            "licence_expiry": instructor.licence_expiry.isoformat(),
            "qualified_vehicles": instructor.qualified_vehicles,
            "employment_status": instructor.employment_status.value,
            "specialization": instructor.specialization,
        },
        "metrics": {
            "assigned_students": len(assignments),
            "assigned_sessions_today": len(today_bookings),
            "pending_lesson_reports": sum(
                1 for b in today_bookings if b.status.value in ("scheduled", "confirmed", "in_progress")
            ),
            "today_attendance": att_label,
        },
        "assigned_students": [
            {
                "assignment_id": a.id,
                "student_id": a.student_id,
                "student_name": a.student.full_name if a.student else "",
                "student_code": a.student.student_code if a.student else "",
                "vehicle_category": a.vehicle_category.value,
                "assigned_at": a.assigned_at.isoformat(),
            }
            for a in assignments
        ],
        "weekly_schedule": [
            {
                "day_of_week": s.day_of_week,
                "is_working_day": s.is_working_day,
                "start_time": s.start_time.strftime("%H:%M") if s.start_time else None,
                "end_time": s.end_time.strftime("%H:%M") if s.end_time else None,
                "break_start": s.break_start.strftime("%H:%M") if s.break_start else None,
                "break_end": s.break_end.strftime("%H:%M") if s.break_end else None,
            }
            for s in weekly
        ],
        "today_lessons": [
            {
                "id": b.id,
                "booking_code": b.booking_code,
                "student_name": b.student.full_name if b.student else "",
                "vehicle_reg": b.vehicle.registration_number if b.vehicle else "",
                "course_name": b.course.name if b.course else "",
                "start_time": b.start_time.isoformat(),
                "end_time": b.end_time.isoformat(),
                "status": b.status.value,
            }
            for b in today_bookings
        ],
        "pending_reports": [],
    }


@router.get("/student")
def student_dashboard(
    current_user: User = Depends(require_roles(UserRole.STUDENT, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Student dashboard overview."""
    courses = ensure_default_courses(db)
    student = db.scalar(select(Student).where(Student.user_id == current_user.id))
    enrolled_course = "Pending Enrollment"
    lessons_completed = 0
    lessons_allocated = 0
    practical_driving_hours = 0.0
    assigned_instructor = None
    attendance_history: list[dict] = []
    skill_assessments: list[dict] = []
    learning_progress_trend: list[dict] = []

    upcoming_bookings = 0
    if student is not None:
        active_enr = db.scalar(
            select(Enrollment)
            .where(Enrollment.student_id == student.id)
            .order_by(Enrollment.id.desc())
        )
        if active_enr is not None:
            course = next((c for c in courses if c.id == active_enr.course_id), None)
            enrolled_course = course.name if course else "Enrolled"
            lessons_completed = active_enr.lessons_completed
            lessons_allocated = active_enr.total_lessons_allocated
        upcoming_bookings = (
            db.scalar(
                select(func.count(Booking.id)).where(
                    Booking.student_id == student.id,
                    Booking.status.in_(ACTIVE_BOOKING_STATUSES),
                )
            )
            or 0
        )

        # Assigned instructor
        assignment = db.scalar(
            select(StudentInstructorAssignment)
            .options(selectinload(StudentInstructorAssignment.instructor))
            .where(
                StudentInstructorAssignment.student_id == student.id,
                StudentInstructorAssignment.is_active.is_(True),
            )
            .order_by(StudentInstructorAssignment.id.desc())
        )
        if assignment is not None and assignment.instructor is not None:
            assigned_instructor = {
                "name": assignment.instructor.full_name,
                "code": assignment.instructor.instructor_code,
                "specialization": assignment.instructor.specialization,
                "vehicle_category": assignment.vehicle_category.value,
            }

        # Practical driving hours & attendance history from bookings
        stu_bookings = list(
            db.scalars(
                select(Booking)
                .options(selectinload(Booking.course))
                .where(Booking.student_id == student.id)
                .order_by(Booking.start_time.desc())
            ).all()
        )
        practical_driving_hours = round(
            sum(b.duration_minutes for b in stu_bookings if b.status == BookingStatus.COMPLETED) / 60.0,
            1,
        )
        attendance_history = [
            {
                "booking_code": b.booking_code,
                "course_name": b.course.name if b.course else "",
                "date": b.start_time.isoformat(),
                "duration_minutes": b.duration_minutes,
                "status": b.status.value,
            }
            for b in stu_bookings[:8]
        ]

        # Skill assessments & learning progress trend
        stu_skills = list(
            db.scalars(
                select(DrivingSkillAssessment)
                .where(DrivingSkillAssessment.student_id == student.id)
                .order_by(DrivingSkillAssessment.assessed_at.asc(), DrivingSkillAssessment.id.asc())
            ).all()
        )
        latest_by_skill: dict[str, dict] = {}
        trend_buckets: dict[str, list[float]] = {}
        for sk in stu_skills:
            score = _SKILL_SCORE_MAP.get(sk.rating, 0.0)
            latest_by_skill[sk.skill_name] = {
                "skill_name": sk.skill_name,
                "rating": sk.rating.value,
                "score_percent": score,
                "assessed_at": sk.assessed_at.isoformat(),
            }
            d_label = _to_utc_date(sk.assessed_at).strftime("%d %b")
            trend_buckets.setdefault(d_label, []).append(score)

        skill_assessments = list(latest_by_skill.values())
        learning_progress_trend = [
            {"label": lbl, "score_percent": round(sum(vals) / len(vals), 1)}
            for lbl, vals in trend_buckets.items()
        ]

    rto_status = "Not Started"
    if student is not None:
        latest_dl = db.scalar(
            select(DrivingLicenceApplication)
            .where(DrivingLicenceApplication.student_id == student.id)
            .order_by(DrivingLicenceApplication.id.desc())
        )
        latest_ll = db.scalar(
            select(LearnerLicenceApplication)
            .where(LearnerLicenceApplication.student_id == student.id)
            .order_by(LearnerLicenceApplication.id.desc())
        )
        if latest_dl is not None:
            rto_status = f"DL: {latest_dl.status.value.replace('_', ' ').title()}"
        elif latest_ll is not None:
            rto_status = f"LL: {latest_ll.status.value.replace('_', ' ').title()}"

    return {
        "welcome_name": current_user.full_name,
        "role": current_user.role.value,
        "student_id": student.id if student else None,
        "assigned_instructor": assigned_instructor,
        "metrics": {
            "enrolled_course": enrolled_course,
            "lessons_completed": lessons_completed,
            "lessons_allocated": lessons_allocated,
            "practical_driving_hours": practical_driving_hours,
            "upcoming_bookings": upcoming_bookings,
            "rto_status": rto_status,
        },
        "attendance_history": attendance_history,
        "skill_assessments": skill_assessments,
        "learning_progress_trend": learning_progress_trend,
        "available_courses": [_serialize_course(c) for c in courses],
    }


@router.get("/student/portal")
def student_portal_full(
    current_user: User = Depends(require_roles(UserRole.STUDENT, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Comprehensive, strictly student-scoped portal payload across all 10 student sections."""
    from app.models.announcement import Announcement
    from app.models.booking import DrivingSession, NotificationLog
    from app.models.progress import TheoryTest
    from app.models.rto import RTOTest
    from app.models.vehicle import VehicleInstructorAssignment

    courses = ensure_default_courses(db)
    student = db.scalar(select(Student).where(Student.user_id == current_user.id))
    if student is None:
        return {
            "linked": False,
            "profile": None,
            "summary_cards": None,
            "course_info": None,
            "learning_analytics": None,
            "practical_records": [],
            "weekly_practical_hours": [],
            "skill_assessments": [],
            "attendance": None,
            "licence_progress": None,
            "payments_summary": None,
            "notifications": [],
        }

    # Enrollment & Course
    active_enr = db.scalar(
        select(Enrollment)
        .where(Enrollment.student_id == student.id)
        .order_by(Enrollment.id.desc())
    )
    course_obj = next((c for c in courses if active_enr and c.id == active_enr.course_id), None)
    allocated = active_enr.total_lessons_allocated if active_enr else 0
    completed = active_enr.lessons_completed if active_enr else 0
    remaining = max(0, allocated - completed)
    practical_pct = min(100, round((completed / allocated) * 100)) if allocated > 0 else 0

    # Assigned Instructor & Vehicle
    assignment = db.scalar(
        select(StudentInstructorAssignment)
        .options(selectinload(StudentInstructorAssignment.instructor))
        .where(
            StudentInstructorAssignment.student_id == student.id,
            StudentInstructorAssignment.is_active.is_(True),
        )
        .order_by(StudentInstructorAssignment.id.desc())
    )
    instr_obj = assignment.instructor if assignment else None
    assigned_vehicle_info = None
    if instr_obj is not None:
        veh_assign = db.scalar(
            select(VehicleInstructorAssignment)
            .options(selectinload(VehicleInstructorAssignment.vehicle))
            .where(
                VehicleInstructorAssignment.instructor_id == instr_obj.id,
                VehicleInstructorAssignment.is_active.is_(True),
            )
            .order_by(VehicleInstructorAssignment.id.desc())
        )
        if veh_assign and veh_assign.vehicle:
            assigned_vehicle_info = {
                "registration_number": veh_assign.vehicle.registration_number,
                "brand": veh_assign.vehicle.brand,
                "model": veh_assign.vehicle.model,
                "category": veh_assign.vehicle.category.value,
            }

    # Bookings & DrivingSessions
    bookings = list(
        db.scalars(
            select(Booking)
            .options(
                selectinload(Booking.course),
                selectinload(Booking.instructor),
                selectinload(Booking.vehicle),
                selectinload(Booking.session),
            )
            .where(Booking.student_id == student.id)
            .order_by(Booking.start_time.desc())
        ).all()
    )
    if assigned_vehicle_info is None:
        for b in bookings:
            if b.vehicle is not None:
                assigned_vehicle_info = {
                    "registration_number": b.vehicle.registration_number,
                    "brand": b.vehicle.brand,
                    "model": b.vehicle.model,
                    "category": b.vehicle.category.value,
                }
                break

    completed_bks = [b for b in bookings if b.status == BookingStatus.COMPLETED]
    missed_bks = [b for b in bookings if b.status in (BookingStatus.NO_SHOW, BookingStatus.CANCELLED)]
    rescheduled_bks = [b for b in bookings if b.rescheduled_from_id is not None]
    upcoming_bks = sorted(
        [b for b in bookings if b.status in ACTIVE_BOOKING_STATUSES],
        key=lambda x: x.start_time,
    )
    total_practical_hours = round(sum(b.duration_minutes for b in completed_bks) / 60.0, 1)
    att_denom = len(completed_bks) + len(missed_bks)
    attendance_pct = round((len(completed_bks) / att_denom) * 100) if att_denom > 0 else 100

    late_arrivals = 0
    for b in completed_bks:
        if b.session and b.session.actual_start_at:
            act = b.session.actual_start_at
            st_t = b.start_time
            if act.tzinfo is None:
                act = act.replace(tzinfo=timezone.utc)
            if st_t.tzinfo is None:
                st_t = st_t.replace(tzinfo=timezone.utc)
            if (act - st_t).total_seconds() > 600:
                late_arrivals += 1

    weekly_hours_map: dict[date, float] = {}
    for b in completed_bks:
        bd = _to_utc_date(b.start_time)
        wk = bd - timedelta(days=bd.weekday())
        weekly_hours_map[wk] = weekly_hours_map.get(wk, 0.0) + (b.duration_minutes / 60.0)
    weekly_practical_hours = [
        {"label": f"Wk {d.strftime('%d %b')}", "hours": round(h, 1)}
        for d, h in sorted(weekly_hours_map.items())
    ]

    practical_records = [
        {
            "id": b.id,
            "booking_code": b.booking_code,
            "lesson_date": b.start_time.isoformat(),
            "instructor_name": b.instructor.full_name if b.instructor else (instr_obj.full_name if instr_obj else "—"),
            "vehicle_used": (
                f"{b.vehicle.brand} {b.vehicle.model} ({b.vehicle.registration_number})"
                if b.vehicle
                else "—"
            ),
            "duration_minutes": b.duration_minutes,
            "skills_practised": b.course.name if b.course else "Practical Training",
            "remarks": (b.session.instructor_notes if b.session and b.session.instructor_notes else b.notes) or "—",
            "status": b.status.value,
        }
        for b in bookings
    ]

    # Skill Assessments (previous vs current)
    all_skills = list(
        db.scalars(
            select(DrivingSkillAssessment)
            .where(DrivingSkillAssessment.student_id == student.id)
            .order_by(DrivingSkillAssessment.assessed_at.asc(), DrivingSkillAssessment.id.asc())
        ).all()
    )
    history_by_skill: dict[str, list[DrivingSkillAssessment]] = {}
    trend_buckets: dict[str, list[float]] = {}
    for sk in all_skills:
        history_by_skill.setdefault(sk.skill_name, []).append(sk)
        lbl = _to_utc_date(sk.assessed_at).strftime("%d %b")
        trend_buckets.setdefault(lbl, []).append(_SKILL_SCORE_MAP.get(sk.rating, 0.0))

    skill_assessments = []
    for sk_name, items in history_by_skill.items():
        curr = items[-1]
        prev = items[-2] if len(items) >= 2 else None
        skill_assessments.append(
            {
                "skill_name": sk_name,
                "current_rating": curr.rating.value,
                "current_score_percent": _SKILL_SCORE_MAP.get(curr.rating, 0.0),
                "previous_rating": prev.rating.value if prev else None,
                "previous_score_percent": _SKILL_SCORE_MAP.get(prev.rating, 0.0) if prev else None,
                "assessed_at": curr.assessed_at.isoformat(),
                "feedback": curr.notes or "—",
                "recommendation": curr.recommendation or "Continue regular practice",
            }
        )
    skill_avg_pct = (
        round(sum(s["current_score_percent"] for s in skill_assessments) / len(skill_assessments))
        if skill_assessments
        else 0
    )

    # Theory Tests
    theory_tests = list(
        db.scalars(
            select(TheoryTest)
            .where(TheoryTest.student_id == student.id)
            .order_by(TheoryTest.test_date.desc())
        ).all()
    )
    theory_pct = round(float(theory_tests[0].score_percent)) if theory_tests else 0
    overall_pct = round((practical_pct * 0.6) + (skill_avg_pct * 0.25) + (theory_pct * 0.15)) if allocated > 0 else skill_avg_pct

    # Payments & Invoices
    invoices = list(
        db.scalars(
            select(Invoice).where(Invoice.student_id == student.id).order_by(Invoice.invoice_date.desc())
        ).all()
    )
    payments = list(
        db.scalars(
            select(Payment).where(Payment.student_id == student.id).order_by(Payment.payment_date.desc())
        ).all()
    )
    total_fee = float(sum((i.total_amount for i in invoices), Decimal("0.00")))
    amount_paid = float(sum((i.amount_paid for i in invoices), Decimal("0.00")))
    balance_due = float(sum((i.balance_due for i in invoices), Decimal("0.00")))
    if not invoices:
        pay_status = "No Invoice"
    elif balance_due <= 0:
        pay_status = "Paid"
    elif amount_paid > 0:
        pay_status = "Partial"
    else:
        pay_status = "Pending"

    # Licence & RTO Progress
    latest_ll = db.scalar(
        select(LearnerLicenceApplication)
        .options(selectinload(LearnerLicenceApplication.rto_office))
        .where(LearnerLicenceApplication.student_id == student.id)
        .order_by(LearnerLicenceApplication.id.desc())
    )
    latest_dl = db.scalar(
        select(DrivingLicenceApplication)
        .options(selectinload(DrivingLicenceApplication.rto_office))
        .where(DrivingLicenceApplication.student_id == student.id)
        .order_by(DrivingLicenceApplication.id.desc())
    )
    rto_tests = list(
        db.scalars(
            select(RTOTest)
            .options(selectinload(RTOTest.rto_office))
            .where(RTOTest.student_id == student.id)
            .order_by(RTOTest.test_date.desc())
        ).all()
    )
    licence_status_label = (
        f"DL: {latest_dl.status.value.replace('_', ' ').title()}"
        if latest_dl
        else (
            f"LL: {latest_ll.status.value.replace('_', ' ').title()}"
            if latest_ll
            else "Not Started"
        )
    )

    # Notifications & Announcements
    notifications: list[dict] = []
    if upcoming_bks:
        nxt = upcoming_bks[0]
        notifications.append(
            {
                "id": f"upcoming-{nxt.id}",
                "kind": "lesson",
                "title": "Upcoming Driving Lesson",
                "message": f"{nxt.course.name if nxt.course else 'Lesson'} scheduled on {nxt.start_time.strftime('%d %b %Y %H:%M')}.",
                "created_at": nxt.start_time.isoformat(),
            }
        )
    if balance_due > 0:
        notifications.append(
            {
                "id": f"pay-due-{student.id}",
                "kind": "payment",
                "title": "Pending Course Fee Balance",
                "message": f"Remaining balance of ₹{balance_due:,.0f} on your enrollment invoice.",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    if latest_dl or latest_ll:
        notifications.append(
            {
                "id": f"lic-{student.id}",
                "kind": "licence",
                "title": "Licence Application Update",
                "message": f"Current licence status: {licence_status_label}.",
                "created_at": (latest_dl.updated_at if latest_dl else latest_ll.updated_at).isoformat(),
            }
        )
    for nlog in db.scalars(
        select(NotificationLog)
        .where(NotificationLog.recipient_user_id == current_user.id)
        .order_by(NotificationLog.id.desc())
        .limit(5)
    ).all():
        notifications.append(
            {
                "id": f"nlog-{nlog.id}",
                "kind": "notification",
                "title": nlog.subject or "Driving School Notification",
                "message": nlog.message,
                "created_at": nlog.created_at.isoformat(),
            }
        )
    for ann in db.scalars(
        select(Announcement)
        .where(Announcement.is_active.is_(True), Announcement.audience.in_(["all", "student"]))
        .order_by(Announcement.id.desc())
        .limit(5)
    ).all():
        notifications.append(
            {
                "id": f"ann-{ann.id}",
                "kind": "announcement",
                "title": ann.title,
                "message": ann.body,
                "created_at": ann.created_at.isoformat(),
            }
        )

    next_bk = upcoming_bks[0] if upcoming_bks else None
    exp_completion = (
        active_enr.expires_at.date().isoformat()
        if active_enr and active_enr.expires_at
        else (
            (active_enr.enrolled_at + timedelta(days=course_obj.validity_days)).date().isoformat()
            if active_enr and course_obj
            else None
        )
    )

    return {
        "linked": True,
        "profile": {
            "id": student.id,
            "student_code": student.student_code,
            "full_name": student.full_name,
            "email": student.email,
            "phone": student.phone,
            "date_of_birth": student.date_of_birth.isoformat() if student.date_of_birth else None,
            "address": student.address,
            "emergency_contact_name": student.emergency_contact_name,
            "emergency_contact_phone": student.emergency_contact_phone,
            "emergency_contact_relation": student.emergency_contact_relation,
            "enrollment_date": active_enr.enrolled_at.date().isoformat() if active_enr else student.created_at.date().isoformat(),
            "status": student.status.value,
            "qr_token": student.qr_token,
            "is_demo": student.student_code.startswith("DEMO-"),
        },
        "summary_cards": {
            "enrolled_course": course_obj.name if course_obj else "Pending Enrollment",
            "overall_learning_progress_percent": overall_pct,
            "completed_lessons": completed,
            "remaining_lessons": remaining,
            "total_practical_hours": total_practical_hours,
            "attendance_percent": attendance_pct,
            "upcoming_lesson": (
                {
                    "booking_code": next_bk.booking_code,
                    "start_time": next_bk.start_time.isoformat(),
                    "course_name": next_bk.course.name if next_bk.course else "",
                    "instructor_name": next_bk.instructor.full_name if next_bk.instructor else "",
                    "vehicle_reg": next_bk.vehicle.registration_number if next_bk.vehicle else "",
                }
                if next_bk
                else None
            ),
            "licence_status": licence_status_label,
        },
        "course_info": {
            "enrolled_course": course_obj.name if course_obj else "Pending Enrollment",
            "course_code": course_obj.code if course_obj else None,
            "course_duration_days": course_obj.validity_days if course_obj else None,
            "lesson_duration_minutes": course_obj.lesson_duration_minutes if course_obj else None,
            "lessons_allocated": allocated,
            "lessons_completed": completed,
            "lessons_remaining": remaining,
            "completion_percent": practical_pct,
            "course_fee_inr": active_enr.fee_snapshot_inr if active_enr else 0,
            "amount_paid_inr": int(amount_paid),
            "balance_due_inr": int(balance_due),
            "payment_status": pay_status,
            "assigned_instructor": (
                {
                    "name": instr_obj.full_name,
                    "code": instr_obj.instructor_code,
                    "specialization": instr_obj.specialization,
                    "phone": instr_obj.phone,
                }
                if instr_obj
                else None
            ),
            "assigned_vehicle": assigned_vehicle_info,
            "start_date": active_enr.enrolled_at.date().isoformat() if active_enr else None,
            "expected_completion_date": exp_completion,
        },
        "learning_analytics": {
            "overall_completion_percent": overall_pct,
            "theory_progress_percent": theory_pct,
            "practical_progress_percent": practical_pct,
            "skill_assessment_avg_percent": skill_avg_pct,
            "weekly_progress_trend": [
                {"label": lbl, "score_percent": round(sum(vals) / len(vals), 1)}
                for lbl, vals in trend_buckets.items()
            ],
            "lesson_comparison": [
                {"label": "Completed", "count": completed},
                {"label": "Remaining", "count": remaining},
            ],
        },
        "practical_records": practical_records,
        "weekly_practical_hours": weekly_practical_hours,
        "skill_assessments": skill_assessments,
        "attendance": {
            "present_days": len(completed_bks),
            "absent_days": len(missed_bks),
            "late_arrivals": late_arrivals,
            "rescheduled_count": len(rescheduled_bks),
            "attendance_percent": attendance_pct,
            "upcoming_schedule": [
                {
                    "booking_code": b.booking_code,
                    "date": b.start_time.isoformat(),
                    "duration_minutes": b.duration_minutes,
                    "course_name": b.course.name if b.course else "",
                    "instructor_name": b.instructor.full_name if b.instructor else "",
                    "vehicle_reg": b.vehicle.registration_number if b.vehicle else "",
                    "status": b.status.value,
                }
                for b in upcoming_bks
            ],
            "previous_history": [
                {
                    "booking_code": b.booking_code,
                    "date": b.start_time.isoformat(),
                    "duration_minutes": b.duration_minutes,
                    "course_name": b.course.name if b.course else "",
                    "status": b.status.value,
                }
                for b in bookings
                if b.status not in ACTIVE_BOOKING_STATUSES
            ][:15],
        },
        "licence_progress": {
            "is_demo": student.student_code.startswith("DEMO-"),
            "learner_licence": (
                {
                    "application_ref": latest_ll.application_ref,
                    "status": latest_ll.status.value,
                    "submission_date": latest_ll.submission_date.isoformat() if latest_ll.submission_date else None,
                    "vehicle_categories": latest_ll.vehicle_categories,
                    "rto_office": latest_ll.rto_office.name if latest_ll.rto_office else None,
                    "ll_number": latest_ll.ll_number,
                    "issue_date": latest_ll.issue_date.isoformat() if latest_ll.issue_date else None,
                    "expiry_date": latest_ll.expiry_date.isoformat() if latest_ll.expiry_date else None,
                }
                if latest_ll
                else None
            ),
            "driving_licence": (
                {
                    "application_ref": latest_dl.application_ref,
                    "status": latest_dl.status.value,
                    "submission_date": latest_dl.submission_date.isoformat() if latest_dl.submission_date else None,
                    "dl_number": latest_dl.dl_number,
                    "issue_date": latest_dl.issue_date.isoformat() if latest_dl.issue_date else None,
                    "expiry_date": latest_dl.expiry_date.isoformat() if latest_dl.expiry_date else None,
                }
                if latest_dl
                else None
            ),
            "rto_tests": [
                {
                    "booking_ref": t.booking_ref,
                    "test_type": t.test_type,
                    "test_date": t.test_date.isoformat(),
                    "outcome": t.outcome.value,
                    "attempt_number": t.attempt_number,
                    "rto_office": t.rto_office.name if t.rto_office else None,
                    "notes": t.instructor_notes,
                }
                for t in rto_tests
            ],
        },
        "payments_summary": {
            "total_fee_inr": total_fee,
            "amount_paid_inr": amount_paid,
            "remaining_balance_inr": balance_due,
            "invoices": [
                {
                    "id": i.id,
                    "invoice_number": i.invoice_number,
                    "invoice_date": i.invoice_date.isoformat(),
                    "total_amount": float(i.total_amount),
                    "amount_paid": float(i.amount_paid),
                    "balance_due": float(i.balance_due),
                    "status": i.status.value,
                }
                for i in invoices
            ],
            "payments": [
                {
                    "id": p.id,
                    "receipt_number": p.receipt_number,
                    "amount": float(p.amount),
                    "payment_method": p.payment_method.value,
                    "payment_date": p.payment_date.isoformat(),
                    "status": p.status.value,
                }
                for p in payments
            ],
        },
        "notifications": notifications,
    }


@router.get("/exams/analytics")
def exam_pass_analytics(
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> dict:
    """Theory & Practical (RTO) examination pass percentage analytics (RBAC-scoped)."""
    from app.models.progress import TheoryTest
    from app.models.rto import RTOTest, RTOTestOutcome

    include_demo = get_settings().is_demo_mode_enabled
    assigned_sids: set[int] | None = None
    if current_user.role == UserRole.INSTRUCTOR:
        inst = db.scalar(select(Instructor).where(Instructor.user_id == current_user.id))
        if inst is None:
            assigned_sids = set()
        else:
            assigned_sids = set(
                db.scalars(
                    select(StudentInstructorAssignment.student_id).where(
                        StudentInstructorAssignment.instructor_id == inst.id,
                        StudentInstructorAssignment.is_active.is_(True),
                    )
                ).all()
            )

    theory_q = select(TheoryTest).options(selectinload(TheoryTest.student))
    rto_q = select(RTOTest).options(selectinload(RTOTest.student))
    if assigned_sids is not None:
        if not assigned_sids:
            theory_rows = []
            rto_rows = []
        else:
            theory_rows = list(db.scalars(theory_q.where(TheoryTest.student_id.in_(assigned_sids))).all())
            rto_rows = list(db.scalars(rto_q.where(RTOTest.student_id.in_(assigned_sids))).all())
    else:
        theory_rows = list(db.scalars(theory_q).all())
        rto_rows = list(db.scalars(rto_q).all())

    if not include_demo:
        theory_rows = [t for t in theory_rows if not (t.student and t.student.student_code.startswith("DEMO-"))]
        rto_rows = [r for r in rto_rows if not r.booking_ref.startswith("DEMO-")]

    t_total = len(theory_rows)
    t_passed = sum(1 for t in theory_rows if t.passed)
    t_pass_pct = round((t_passed / t_total) * 100.0, 1) if t_total > 0 else 0.0

    completed_rto = [r for r in rto_rows if r.outcome in (RTOTestOutcome.PASSED, RTOTestOutcome.FAILED)]
    p_total = len(completed_rto)
    p_passed = sum(1 for r in completed_rto if r.outcome == RTOTestOutcome.PASSED)
    p_failed = sum(1 for r in completed_rto if r.outcome == RTOTestOutcome.FAILED)
    p_pass_pct = round((p_passed / p_total) * 100.0, 1) if p_total > 0 else 0.0
    retest_count = sum(1 for r in rto_rows if r.attempt_number > 1 or r.rescheduled_from_test_id is not None)

    # Course-wise pass %
    enr_course_by_sid: dict[int, str] = {}
    for sid, c_name in db.execute(
        select(Enrollment.student_id, Course.name).join(Course, Enrollment.course_id == Course.id)
    ).all():
        enr_course_by_sid[sid] = c_name

    course_stats: dict[str, list[int]] = {}
    for r in completed_rto:
        cname = enr_course_by_sid.get(r.student_id, "Unassigned Course")
        pair = course_stats.setdefault(cname, [0, 0])
        pair[1] += 1
        if r.outcome == RTOTestOutcome.PASSED:
            pair[0] += 1
    course_wise = [
        {"course_name": k, "passed": v[0], "total": v[1], "pass_percent": round((v[0] / v[1]) * 100.0, 1)}
        for k, v in course_stats.items()
    ]

    # Monthly examination performance
    monthly_map: dict[str, list[int]] = {}
    for t in theory_rows:
        mk = t.test_date.strftime("%b %Y")
        pair = monthly_map.setdefault(mk, [0, 0])
        pair[1] += 1
        if t.passed:
            pair[0] += 1
    for r in completed_rto:
        mk = r.test_date.strftime("%b %Y")
        pair = monthly_map.setdefault(mk, [0, 0])
        pair[1] += 1
        if r.outcome == RTOTestOutcome.PASSED:
            pair[0] += 1
    monthly_performance = [
        {"month": mk, "passed": v[0], "total": v[1], "pass_percent": round((v[0] / v[1]) * 100.0, 1)}
        for mk, v in monthly_map.items()
    ]

    # Instructor-wise student exam performance
    instr_by_sid: dict[int, str] = {}
    for sid, iname in db.execute(
        select(StudentInstructorAssignment.student_id, Instructor.full_name)
        .join(Instructor, StudentInstructorAssignment.instructor_id == Instructor.id)
        .where(StudentInstructorAssignment.is_active.is_(True))
    ).all():
        instr_by_sid[sid] = iname

    instr_stats: dict[str, list[int]] = {}
    for r in completed_rto:
        iname = instr_by_sid.get(r.student_id, "Unassigned")
        pair = instr_stats.setdefault(iname, [0, 0])
        pair[1] += 1
        if r.outcome == RTOTestOutcome.PASSED:
            pair[0] += 1
    instructor_wise = [
        {"instructor_name": k, "passed": v[0], "total": v[1], "pass_percent": round((v[0] / v[1]) * 100.0, 1)}
        for k, v in instr_stats.items()
    ]

    # Recent student-wise exam history
    history: list[dict] = []
    for t in sorted(theory_rows, key=lambda x: x.test_date, reverse=True)[:15]:
        history.append(
            {
                "exam_type": "Theory",
                "student_code": t.student.student_code if t.student else str(t.student_id),
                "student_name": t.student.full_name if t.student else "",
                "test_date": t.test_date.isoformat(),
                "score": f"{t.score_percent}%",
                "passed": t.passed,
                "attempt": t.attempt_number,
                "is_demo": bool(t.student and t.student.student_code.startswith("DEMO-")),
            }
        )
    for r in sorted(rto_rows, key=lambda x: x.test_date, reverse=True)[:15]:
        history.append(
            {
                "exam_type": f"Practical ({r.test_type.replace('_', ' ')})",
                "student_code": r.student.student_code if r.student else str(r.student_id),
                "student_name": r.student.full_name if r.student else "",
                "test_date": r.test_date.isoformat(),
                "score": r.outcome.value.title(),
                "passed": r.outcome == RTOTestOutcome.PASSED,
                "attempt": r.attempt_number,
                "is_demo": r.booking_ref.startswith("DEMO-"),
            }
        )
    history.sort(key=lambda x: x["test_date"], reverse=True)

    return {
        "theory_pass_percent": t_pass_pct,
        "theory_total": t_total,
        "theory_passed": t_passed,
        "practical_pass_percent": p_pass_pct,
        "practical_total": p_total,
        "practical_passed": p_passed,
        "practical_failed": p_failed,
        "total_tests_attempted": t_total + len(rto_rows),
        "retest_count": retest_count,
        "course_wise": course_wise,
        "monthly_performance": monthly_performance,
        "instructor_wise": instructor_wise,
        "student_history": history[:25],
    }
