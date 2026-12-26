"""Role-scoped dashboard endpoints returning live backend metrics."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.booking import ACTIVE_BOOKING_STATUSES, Booking
from app.models.course import Course, ensure_default_courses
from app.models.finance import Invoice, InvoiceStatus, Payment, PaymentStatus
from app.models.instructor import (
    EmploymentStatus,
    Instructor,
    InstructorAttendance,
    InstructorAvailability,
    StudentInstructorAssignment,
)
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
    courses = ensure_default_courses(db)
    total_users = db.scalar(select(func.count(User.id))) or 0
    active_students = (
        db.scalar(select(func.count(Student.id)).where(Student.status == StudentStatus.ACTIVE)) or 0
    )
    total_students = db.scalar(select(func.count(Student.id))) or 0
    open_enquiries = (
        db.scalar(
            select(func.count(Enquiry.id)).where(
                Enquiry.status.in_([EnquiryStatus.NEW, EnquiryStatus.CONTACTED, EnquiryStatus.FOLLOW_UP])
            )
        )
        or 0
    )
    registered_instructors = (
        db.scalar(
            select(func.count(Instructor.id)).where(
                Instructor.employment_status == EmploymentStatus.ACTIVE
            )
        )
        or 0
    )
    now = datetime.now(timezone.utc)
    all_enr = db.scalars(select(Enrollment)).all()
    active_enrollments = sum(
        1
        for e in all_enr
        if e.status == EnrollmentStatus.ACTIVE
        and (
            e.expires_at is None
            or (e.expires_at.replace(tzinfo=timezone.utc) if e.expires_at.tzinfo is None else e.expires_at) >= now
        )
    )
    expired_enrollments = sum(
        1
        for e in all_enr
        if e.expires_at is not None
        and (e.expires_at.replace(tzinfo=timezone.utc) if e.expires_at.tzinfo is None else e.expires_at) < now
    )
    active_courses = db.scalar(select(func.count(Course.id)).where(Course.is_active.is_(True))) or 0
    inactive_courses = db.scalar(select(func.count(Course.id)).where(Course.is_active.is_(False))) or 0
    total_revenue_inr = float(
        db.scalar(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.status == PaymentStatus.SUCCESSFUL
            )
        )
        or 0
    )
    pending_payments_inr = float(
        db.scalar(
            select(func.coalesce(func.sum(Invoice.balance_due), 0)).where(
                Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE])
            )
        )
        or 0
    )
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
        upcoming_bookings = (
            db.scalar(
                select(func.count(Booking.id)).where(
                    Booking.student_id == student.id,
                    Booking.status.in_(ACTIVE_BOOKING_STATUSES),
                )
            )
            or 0
        )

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
        "metrics": {
            "enrolled_course": enrolled_course,
            "lessons_completed": lessons_completed,
            "upcoming_bookings": upcoming_bookings,
            "rto_status": rto_status,
        },
        "available_courses": [_serialize_course(c) for c in courses],
    }
