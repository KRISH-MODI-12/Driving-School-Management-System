"""Atomic booking, conflict prevention, cancellation cutoff, and lesson session services."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit
from app.core.config import get_settings
from app.models.booking import (
    ACTIVE_BOOKING_STATUSES,
    Booking,
    BookingStatus,
    DrivingSession,
    NotificationLog,
)
from app.models.course import Course
from app.models.instructor import (
    EmploymentStatus,
    Instructor,
    InstructorAvailability,
    InstructorLeave,
    LeaveStatus,
)
from app.models.student import Enrollment, EnrollmentStatus, Student, StudentStatus
from app.models.user import User, UserRole
from app.models.vehicle import Vehicle, VehicleInstructorAssignment, VehicleStatus
from app.schemas.booking import (
    BookingCancelRequest,
    BookingCreate,
    BookingOut,
    BookingReschedule,
    BookingStatusUpdate,
    DrivingSessionOut,
    LessonCompleteRequest,
)
from app.services.notification_service import get_notification_provider

VALID_STATUS_TRANSITIONS: dict[BookingStatus, set[BookingStatus]] = {
    BookingStatus.SCHEDULED: {
        BookingStatus.CONFIRMED,
        BookingStatus.IN_PROGRESS,
        BookingStatus.CANCELLED,
        BookingStatus.NO_SHOW,
    },
    BookingStatus.CONFIRMED: {
        BookingStatus.IN_PROGRESS,
        BookingStatus.CANCELLED,
        BookingStatus.NO_SHOW,
    },
    BookingStatus.IN_PROGRESS: {BookingStatus.COMPLETED, BookingStatus.CANCELLED},
    BookingStatus.COMPLETED: set(),
    BookingStatus.CANCELLED: set(),
    BookingStatus.NO_SHOW: set(),
}


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _acquire_booking_locks(
    db: Session,
    *,
    student_id: int | None = None,
    instructor_id: int | None = None,
    vehicle_id: int | None = None,
    booking_id: int | None = None,
) -> None:
    """Serialize concurrent booking writes on SQLite and PostgreSQL."""
    if db.bind is None:
        return
    dialect = db.bind.dialect.name
    if dialect == "sqlite":
        # get_current_user() runs a SELECT on this Session, starting an implicit
        # autobegin transaction; close that read-only txn so BEGIN IMMEDIATE runs.
        if db.in_transaction():
            db.commit()
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    elif dialect == "postgresql":
        if booking_id is not None:
            db.scalars(select(Booking.id).where(Booking.id == booking_id).with_for_update()).first()
        if student_id is not None:
            db.scalars(select(Student.id).where(Student.id == student_id).with_for_update()).first()
        if instructor_id is not None:
            db.scalars(select(Instructor.id).where(Instructor.id == instructor_id).with_for_update()).first()
        if vehicle_id is not None:
            db.scalars(select(Vehicle.id).where(Vehicle.id == vehicle_id).with_for_update()).first()


def _generate_booking_code(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"BK-{year}-"
    count = (
        db.scalar(select(func.count(Booking.id)).where(Booking.booking_code.like(f"{prefix}%"))) or 0
    )
    seq = count + 1
    while True:
        candidate = f"{prefix}{seq:05d}"
        if db.scalar(select(Booking.id).where(Booking.booking_code == candidate)) is None:
            return candidate
        seq += 1


def _serialize_booking(b: Booking) -> BookingOut:
    return BookingOut(
        id=b.id,
        booking_code=b.booking_code,
        student_id=b.student_id,
        student_name=b.student.full_name if b.student else None,
        student_code=b.student.student_code if b.student else None,
        enrollment_id=b.enrollment_id,
        course_id=b.course_id,
        course_name=b.course.name if b.course else None,
        instructor_id=b.instructor_id,
        instructor_name=b.instructor.full_name if b.instructor else None,
        instructor_code=b.instructor.instructor_code if b.instructor else None,
        vehicle_id=b.vehicle_id,
        vehicle_reg=b.vehicle.registration_number if b.vehicle else None,
        vehicle_label=f"{b.vehicle.brand} {b.vehicle.model}" if b.vehicle else None,
        start_time=b.start_time,
        end_time=b.end_time,
        duration_minutes=b.duration_minutes,
        status=b.status,
        notes=b.notes,
        cancelled_at=b.cancelled_at,
        cancellation_reason=b.cancellation_reason,
        cancelled_within_cutoff=b.cancelled_within_cutoff,
        session=DrivingSessionOut.model_validate(b.session) if b.session else None,
        created_at=b.created_at,
    )


def _validate_booking_resources(
    db: Session,
    *,
    student_id: int,
    enrollment_id: int,
    instructor_id: int,
    vehicle_id: int,
    start_utc: datetime,
    end_utc: datetime,
    exclude_booking_id: int | None = None,
) -> tuple[Student, Enrollment, Course, Instructor, Vehicle]:
    settings = get_settings()
    tz = ZoneInfo(settings.SCHOOL_TIMEZONE)
    local_start = start_utc.astimezone(tz)
    local_end = end_utc.astimezone(tz)

    if local_start.date() != local_end.date():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A single lesson cannot span across midnight.",
        )

    # 1. Student & Enrollment validation
    student = db.get(Student, student_id)
    if student is None or student.status != StudentStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student not found or is not active.",
        )

    enrollment = db.get(Enrollment, enrollment_id)
    if (
        enrollment is None
        or enrollment.student_id != student.id
        or enrollment.status != EnrollmentStatus.ACTIVE
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Valid active enrollment for this student was not found.",
        )

    course = db.get(Course, enrollment.course_id)
    if course is None or not course.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Course is not active.")

    # Check remaining lesson balance (completed + currently scheduled/active bookings)
    active_booking_q = select(func.count(Booking.id)).where(
        Booking.enrollment_id == enrollment.id,
        Booking.status.in_(ACTIVE_BOOKING_STATUSES),
    )
    if exclude_booking_id is not None:
        active_booking_q = active_booking_q.where(Booking.id != exclude_booking_id)
    pending_count = db.scalar(active_booking_q) or 0
    if enrollment.lessons_completed + pending_count >= enrollment.total_lessons_allocated:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No remaining lessons available in this enrollment.",
        )

    # 2. Instructor validation
    instructor = db.get(Instructor, instructor_id)
    if instructor is None or instructor.employment_status != EmploymentStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Instructor not found or is not active.",
        )
    if instructor.licence_expiry < local_start.date():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Instructor driving licence has expired.",
        )
    if course.vehicle_type.value not in instructor.qualified_vehicles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Instructor is not qualified for {course.vehicle_type.value} lessons.",
        )

    # Instructor weekly schedule & break validation
    avail = db.scalar(
        select(InstructorAvailability).where(
            InstructorAvailability.instructor_id == instructor.id,
            InstructorAvailability.day_of_week == local_start.weekday(),
        )
    )
    if avail is None or not avail.is_working_day or not avail.start_time or not avail.end_time:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Instructor does not work on the selected day.",
        )
    req_start_t = local_start.time().replace(tzinfo=None)
    req_end_t = local_end.time().replace(tzinfo=None)
    if req_start_t < avail.start_time or req_end_t > avail.end_time:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Requested time is outside the instructor's working hours.",
        )
    if avail.break_start and avail.break_end:
        if req_start_t < avail.break_end and req_end_t > avail.break_start:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Requested time overlaps with the instructor's break.",
            )

    # Approved instructor leave check
    approved_leave = db.scalar(
        select(InstructorLeave).where(
            InstructorLeave.instructor_id == instructor.id,
            InstructorLeave.status == LeaveStatus.APPROVED,
            InstructorLeave.start_date <= local_start.date(),
            InstructorLeave.end_date >= local_start.date(),
        )
    )
    if approved_leave is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Instructor is on approved leave on the selected date.",
        )

    # 3. Vehicle validation
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None or vehicle.status != VehicleStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vehicle is not active or is under maintenance/unavailable.",
        )
    if vehicle.category != course.vehicle_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Vehicle category '{vehicle.category.value}' does not match course '{course.vehicle_type.value}'.",
        )

    # Respect dedicated vehicle-instructor assignment if active during this slot
    veh_assigns = list(
        db.scalars(
            select(VehicleInstructorAssignment).where(
                VehicleInstructorAssignment.vehicle_id == vehicle.id,
                VehicleInstructorAssignment.is_active.is_(True),
            )
        ).all()
    )
    for va in veh_assigns:
        va_start = _to_utc(va.assigned_from)
        va_end = _to_utc(va.assigned_until) if va.assigned_until else None
        if va_start < end_utc and (va_end is None or va_end > start_utc):
            if va.instructor_id != instructor.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Vehicle is currently assigned to a different instructor for this period.",
                )

    # 4. Overlap checks for Student, Instructor, and Vehicle
    def _has_overlap(column, entity_id: int) -> bool:
        q = select(Booking.id).where(
            column == entity_id,
            Booking.status.in_(ACTIVE_BOOKING_STATUSES),
            Booking.start_time < end_utc,
            Booking.end_time > start_utc,
        )
        if exclude_booking_id is not None:
            q = q.where(Booking.id != exclude_booking_id)
        return db.scalar(q) is not None

    if _has_overlap(Booking.student_id, student.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student already has an overlapping lesson booking.",
        )
    if _has_overlap(Booking.instructor_id, instructor.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Instructor already has an overlapping lesson booking.",
        )
    if _has_overlap(Booking.vehicle_id, vehicle.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vehicle already has an overlapping lesson booking.",
        )

    return student, enrollment, course, instructor, vehicle


def create_booking(
    db: Session, payload: BookingCreate, actor: User, request: Request | None = None
) -> BookingOut:
    _acquire_booking_locks(
        db,
        student_id=payload.student_id,
        instructor_id=payload.instructor_id,
        vehicle_id=payload.vehicle_id,
    )
    start_utc = _to_utc(payload.start_time)

    # Resolve course duration if not explicitly provided
    enrollment = db.get(Enrollment, payload.enrollment_id)
    if enrollment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found.")
    course = db.get(Course, enrollment.course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    duration = payload.duration_minutes or course.lesson_duration_minutes
    end_utc = start_utc + timedelta(minutes=duration)

    student, enrollment, course, instructor, vehicle = _validate_booking_resources(
        db,
        student_id=payload.student_id,
        enrollment_id=payload.enrollment_id,
        instructor_id=payload.instructor_id,
        vehicle_id=payload.vehicle_id,
        start_utc=start_utc,
        end_utc=end_utc,
    )

    booking = Booking(
        booking_code=_generate_booking_code(db),
        student_id=student.id,
        enrollment_id=enrollment.id,
        course_id=course.id,
        instructor_id=instructor.id,
        vehicle_id=vehicle.id,
        start_time=start_utc,
        end_time=end_utc,
        duration_minutes=duration,
        status=BookingStatus.SCHEDULED,
        notes=payload.notes.strip() if payload.notes else None,
        created_by_user_id=actor.id,
    )
    db.add(booking)
    db.flush()

    notifier = get_notification_provider()
    notifier.send(
        db,
        event_type="booking.created",
        subject=f"Lesson Scheduled ({booking.booking_code})",
        message=f"Lesson for {course.name} scheduled at {start_utc.isoformat()} with {instructor.full_name}.",
        recipient_user_id=student.user_id,
        recipient_email=student.email,
        booking_id=booking.id,
    )
    record_audit(
        db,
        action="booking.created",
        resource_type="booking",
        actor_user_id=actor.id,
        resource_id=str(booking.id),
        request=request,
        details={"booking_code": booking.booking_code},
    )
    db.commit()
    return get_booking_detail(db, booking.id, actor=actor)


def _load_booking(db: Session, booking_id: int) -> Booking:
    booking = db.scalar(
        select(Booking)
        .options(
            selectinload(Booking.student),
            selectinload(Booking.course),
            selectinload(Booking.instructor),
            selectinload(Booking.vehicle),
            selectinload(Booking.session),
        )
        .where(Booking.id == booking_id)
    )
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
    return booking


def _assert_booking_access(booking: Booking, actor: User) -> None:
    if actor.role == UserRole.ADMIN:
        return
    if actor.role == UserRole.INSTRUCTOR and booking.instructor and booking.instructor.user_id == actor.id:
        return
    if actor.role == UserRole.STUDENT and booking.student and booking.student.user_id == actor.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this booking.",
    )


def get_booking_detail(db: Session, booking_id: int, actor: User) -> BookingOut:
    booking = _load_booking(db, booking_id)
    _assert_booking_access(booking, actor)
    return _serialize_booking(booking)


def list_bookings(
    db: Session,
    actor: User,
    *,
    student_id: int | None = None,
    instructor_id: int | None = None,
    vehicle_id: int | None = None,
    status_filter: BookingStatus | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[BookingOut], int]:
    stmt = select(Booking).options(
        selectinload(Booking.student),
        selectinload(Booking.course),
        selectinload(Booking.instructor),
        selectinload(Booking.vehicle),
        selectinload(Booking.session),
    )
    count_stmt = select(func.count(Booking.id))

    if actor.role == UserRole.INSTRUCTOR:
        inst = db.scalar(select(Instructor).where(Instructor.user_id == actor.id))
        if inst is None:
            return [], 0
        stmt = stmt.where(Booking.instructor_id == inst.id)
        count_stmt = count_stmt.where(Booking.instructor_id == inst.id)
    elif actor.role == UserRole.STUDENT:
        st = db.scalar(select(Student).where(Student.user_id == actor.id))
        if st is None:
            return [], 0
        stmt = stmt.where(Booking.student_id == st.id)
        count_stmt = count_stmt.where(Booking.student_id == st.id)
    else:
        if student_id is not None:
            stmt = stmt.where(Booking.student_id == student_id)
            count_stmt = count_stmt.where(Booking.student_id == student_id)
        if instructor_id is not None:
            stmt = stmt.where(Booking.instructor_id == instructor_id)
            count_stmt = count_stmt.where(Booking.instructor_id == instructor_id)
        if vehicle_id is not None:
            stmt = stmt.where(Booking.vehicle_id == vehicle_id)
            count_stmt = count_stmt.where(Booking.vehicle_id == vehicle_id)

    if status_filter is not None:
        stmt = stmt.where(Booking.status == status_filter)
        count_stmt = count_stmt.where(Booking.status == status_filter)
    if date_from is not None:
        df = _to_utc(date_from)
        stmt = stmt.where(Booking.start_time >= df)
        count_stmt = count_stmt.where(Booking.start_time >= df)
    if date_to is not None:
        dt = _to_utc(date_to)
        stmt = stmt.where(Booking.start_time <= dt)
        count_stmt = count_stmt.where(Booking.start_time <= dt)

    total = db.scalar(count_stmt) or 0
    rows = list(
        db.scalars(
            stmt.order_by(Booking.start_time.asc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
    )
    return [_serialize_booking(r) for r in rows], total


def cancel_booking(
    db: Session,
    booking_id: int,
    payload: BookingCancelRequest,
    actor: User,
    request: Request | None = None,
) -> BookingOut:
    booking = _load_booking(db, booking_id)
    _assert_booking_access(booking, actor)

    if booking.status in (BookingStatus.COMPLETED, BookingStatus.CANCELLED, BookingStatus.NO_SHOW):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel a booking in '{booking.status.value}' status.",
        )

    settings = get_settings()
    now = datetime.now(timezone.utc)
    hours_until = (_to_utc(booking.start_time) - now).total_seconds() / 3600.0
    within_cutoff = hours_until >= settings.CANCELLATION_CUTOFF_HOURS

    if actor.role == UserRole.STUDENT and not within_cutoff:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cancellations must be made at least {settings.CANCELLATION_CUTOFF_HOURS} hours before the lesson.",
        )

    booking.status = BookingStatus.CANCELLED
    booking.cancelled_by_user_id = actor.id
    booking.cancelled_at = now
    booking.cancellation_reason = payload.reason.strip()
    booking.cancelled_within_cutoff = within_cutoff

    notifier = get_notification_provider()
    notifier.send(
        db,
        event_type="booking.cancelled",
        subject=f"Lesson Cancelled ({booking.booking_code})",
        message=f"Booking {booking.booking_code} was cancelled. Reason: {booking.cancellation_reason}",
        recipient_user_id=booking.student.user_id if booking.student else None,
        recipient_email=booking.student.email if booking.student else None,
        booking_id=booking.id,
    )
    record_audit(
        db,
        action="booking.cancelled",
        resource_type="booking",
        actor_user_id=actor.id,
        resource_id=str(booking.id),
        request=request,
        details={"within_cutoff": within_cutoff, "reason": booking.cancellation_reason},
    )
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


def reschedule_booking(
    db: Session,
    booking_id: int,
    payload: BookingReschedule,
    actor: User,
    request: Request | None = None,
) -> BookingOut:
    _acquire_booking_locks(
        db,
        booking_id=booking_id,
        instructor_id=payload.instructor_id,
        vehicle_id=payload.vehicle_id,
    )
    booking = _load_booking(db, booking_id)
    _assert_booking_access(booking, actor)

    if booking.status not in (BookingStatus.SCHEDULED, BookingStatus.CONFIRMED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot reschedule a booking in '{booking.status.value}' status.",
        )

    settings = get_settings()
    now = datetime.now(timezone.utc)
    hours_until = (_to_utc(booking.start_time) - now).total_seconds() / 3600.0
    if actor.role == UserRole.STUDENT and hours_until < settings.CANCELLATION_CUTOFF_HOURS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Rescheduling must be done at least {settings.CANCELLATION_CUTOFF_HOURS} hours before the lesson.",
        )

    new_start = _to_utc(payload.start_time)
    new_duration = payload.duration_minutes or booking.duration_minutes
    new_end = new_start + timedelta(minutes=new_duration)
    if actor.role != UserRole.ADMIN:
        if (
            (payload.instructor_id is not None and payload.instructor_id != booking.instructor_id)
            or (payload.vehicle_id is not None and payload.vehicle_id != booking.vehicle_id)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators can reassign instructor or vehicle during rescheduling.",
            )
    new_instructor_id = payload.instructor_id or booking.instructor_id
    new_vehicle_id = payload.vehicle_id or booking.vehicle_id

    _validate_booking_resources(
        db,
        student_id=booking.student_id,
        enrollment_id=booking.enrollment_id,
        instructor_id=new_instructor_id,
        vehicle_id=new_vehicle_id,
        start_utc=new_start,
        end_utc=new_end,
        exclude_booking_id=booking.id,
    )

    booking.start_time = new_start
    booking.end_time = new_end
    booking.duration_minutes = new_duration
    booking.instructor_id = new_instructor_id
    booking.vehicle_id = new_vehicle_id
    if payload.notes is not None:
        booking.notes = payload.notes.strip() if payload.notes else None

    notifier = get_notification_provider()
    notifier.send(
        db,
        event_type="booking.rescheduled",
        subject=f"Lesson Rescheduled ({booking.booking_code})",
        message=f"Booking {booking.booking_code} rescheduled to {new_start.isoformat()}.",
        recipient_user_id=booking.student.user_id if booking.student else None,
        recipient_email=booking.student.email if booking.student else None,
        booking_id=booking.id,
    )
    record_audit(
        db,
        action="booking.rescheduled",
        resource_type="booking",
        actor_user_id=actor.id,
        resource_id=str(booking.id),
        request=request,
        details={"new_start": new_start.isoformat()},
    )
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


def update_booking_status(
    db: Session,
    booking_id: int,
    payload: BookingStatusUpdate,
    actor: User,
    request: Request | None = None,
) -> BookingOut:
    booking = _load_booking(db, booking_id)
    _assert_booking_access(booking, actor)

    if payload.status not in VALID_STATUS_TRANSITIONS.get(booking.status, set()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition from '{booking.status.value}' to '{payload.status.value}'.",
        )

    if payload.status == BookingStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the /complete endpoint to mark a lesson as completed with session details.",
        )

    booking.status = payload.status
    if payload.notes is not None:
        booking.notes = payload.notes.strip() if payload.notes else None

    if payload.status == BookingStatus.IN_PROGRESS:
        if booking.session is None:
            db.add(
                DrivingSession(
                    booking_id=booking.id,
                    actual_start_at=datetime.now(timezone.utc),
                    attendance_marked=True,
                )
            )
        elif booking.session.actual_start_at is None:
            booking.session.actual_start_at = datetime.now(timezone.utc)

    record_audit(
        db,
        action="booking.status_updated",
        resource_type="booking",
        actor_user_id=actor.id,
        resource_id=str(booking.id),
        request=request,
        details={"status": booking.status.value},
    )
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))


def complete_lesson(
    db: Session,
    booking_id: int,
    payload: LessonCompleteRequest,
    actor: User,
    request: Request | None = None,
) -> BookingOut:
    _acquire_booking_locks(db, booking_id=booking_id)
    booking = _load_booking(db, booking_id)
    _assert_booking_access(booking, actor)

    completable = (
        BookingStatus.SCHEDULED,
        BookingStatus.CONFIRMED,
        BookingStatus.IN_PROGRESS,
    )
    if booking.status not in completable:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot complete a booking in '{booking.status.value}' status.",
        )

    now = datetime.now(timezone.utc)
    upd = db.execute(
        update(Booking)
        .where(Booking.id == booking.id, Booking.status.in_(completable))
        .values(status=BookingStatus.COMPLETED)
    )
    if upd.rowcount != 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Booking was already completed or modified concurrently.",
        )
    booking.status = BookingStatus.COMPLETED

    if booking.session is None:
        session_obj = DrivingSession(
            booking_id=booking.id,
            actual_start_at=booking.start_time,
            actual_end_at=now,
            attendance_marked=payload.attendance_marked,
            instructor_notes=payload.instructor_notes.strip() if payload.instructor_notes else None,
            lesson_outcome=payload.lesson_outcome.strip(),
            completed_by_user_id=actor.id,
        )
        db.add(session_obj)
    else:
        booking.session.actual_end_at = now
        booking.session.attendance_marked = payload.attendance_marked
        booking.session.instructor_notes = (
            payload.instructor_notes.strip() if payload.instructor_notes else None
        )
        booking.session.lesson_outcome = payload.lesson_outcome.strip()
        booking.session.completed_by_user_id = actor.id

    if payload.attendance_marked:
        db.execute(
            update(Enrollment)
            .where(Enrollment.id == booking.enrollment_id)
            .values(lessons_completed=Enrollment.lessons_completed + 1)
        )

    record_audit(
        db,
        action="booking.lesson_completed",
        resource_type="booking",
        actor_user_id=actor.id,
        resource_id=str(booking.id),
        request=request,
        details={"outcome": payload.lesson_outcome, "attendance": payload.attendance_marked},
    )
    db.commit()
    return _serialize_booking(_load_booking(db, booking.id))
