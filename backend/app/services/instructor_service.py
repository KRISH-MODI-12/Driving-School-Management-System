"""Business services for Phase 3 Instructor Management."""

from datetime import date, datetime, time, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit
from app.models.booking import Booking, BookingStatus
from app.models.instructor import (
    AttendanceStatus,
    EmploymentStatus,
    Instructor,
    InstructorAttendance,
    InstructorAvailability,
    InstructorLeave,
    InstructorSalaryRecord,
    LeaveStatus,
    SalaryStatus,
    StudentInstructorAssignment,
)
from app.models.student import Student
from app.models.user import User, UserRole
from app.models.vehicle import Vehicle, VehicleInstructorAssignment
from app.schemas.instructor import (
    AssignStudentRequest,
    AssignmentOut,
    AttendanceMarkRequest,
    AvailabilitySlotIn,
    InstructorCreate,
    InstructorOut,
    InstructorSelfUpdate,
    InstructorUpdate,
    LeaveCreate,
    LeaveReview,
    MonthlyAttendanceSummaryOut,
    MonthlyPayoutReportOut,
    SalaryCreateRequest,
    SalaryOut,
    SalaryPayRequest,
)
from app.schemas.vehicle import VehicleAssignInstructorRequest
from app.services.vehicle_service import assign_instructor_to_vehicle


def _generate_instructor_code(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"INST-{year}-"
    count = (
        db.scalar(select(func.count(Instructor.id)).where(Instructor.instructor_code.like(f"{prefix}%")))
        or 0
    )
    seq = count + 1
    while True:
        candidate = f"{prefix}{seq:04d}"
        if db.scalar(select(Instructor.id).where(Instructor.instructor_code == candidate)) is None:
            return candidate
        seq += 1


def _assert_instructor_access(instructor: Instructor, actor: User) -> None:
    if actor.role == UserRole.ADMIN:
        return
    if actor.role == UserRole.INSTRUCTOR and instructor.user_id == actor.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this instructor record.",
    )


def _seed_default_availability(db: Session, instructor_id: int) -> None:
    for day in range(7):
        is_work = day < 6  # Mon-Sat working, Sun holiday
        db.add(
            InstructorAvailability(
                instructor_id=instructor_id,
                day_of_week=day,
                is_working_day=is_work,
                start_time=time(8, 0) if is_work else None,
                end_time=time(18, 0) if is_work else None,
                break_start=time(13, 0) if is_work else None,
                break_end=time(14, 0) if is_work else None,
            )
        )


def _serialize_assignment(a: StudentInstructorAssignment) -> AssignmentOut:
    return AssignmentOut(
        id=a.id,
        student_id=a.student_id,
        student_name=a.student.full_name if a.student else None,
        student_code=a.student.student_code if a.student else None,
        instructor_id=a.instructor_id,
        instructor_name=a.instructor.full_name if a.instructor else None,
        instructor_code=a.instructor.instructor_code if a.instructor else None,
        enrollment_id=a.enrollment_id,
        vehicle_category=a.vehicle_category,
        is_active=a.is_active,
        assigned_at=a.assigned_at,
        unassigned_at=a.unassigned_at,
        notes=a.notes,
    )


def _serialize_salary(s: InstructorSalaryRecord) -> SalaryOut:
    return SalaryOut(
        id=s.id,
        instructor_id=s.instructor_id,
        instructor_name=s.instructor.full_name if s.instructor else None,
        instructor_code=s.instructor.instructor_code if s.instructor else None,
        salary_month=s.salary_month,
        base_salary_inr=s.base_salary_inr,
        bonus_inr=s.bonus_inr,
        deductions_inr=s.deductions_inr,
        net_payable_inr=s.net_payable_inr,
        status=s.status,
        payment_reference=s.payment_reference,
        paid_at=s.paid_at,
        notes=s.notes,
        created_at=s.created_at,
    )


def _serialize_instructor(db: Session, inst: Instructor) -> InstructorOut:
    active_va = db.scalar(
        select(VehicleInstructorAssignment)
        .options(selectinload(VehicleInstructorAssignment.vehicle))
        .where(
            VehicleInstructorAssignment.instructor_id == inst.id,
            VehicleInstructorAssignment.is_active.is_(True),
        )
        .order_by(VehicleInstructorAssignment.assigned_from.desc())
    )
    out = InstructorOut.model_validate(inst)
    if active_va is not None and active_va.vehicle is not None:
        out.assigned_vehicle_id = active_va.vehicle_id
        out.assigned_vehicle_label = (
            f"{active_va.vehicle.registration_number} — {active_va.vehicle.brand} {active_va.vehicle.model}"
        )
    return out


def _validate_licence_not_expired(licence_expiry: date) -> None:
    if licence_expiry < datetime.now(timezone.utc).date():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Instructor driving licence expiry date cannot be in the past.",
        )


def create_instructor(
    db: Session, payload: InstructorCreate, actor: User, request: Request | None = None
) -> InstructorOut:
    _validate_licence_not_expired(payload.licence_expiry)
    email_norm = payload.email.lower()
    phone_norm = payload.phone.strip()
    licence_norm = payload.licence_number.strip().upper()

    dup = db.scalar(
        select(Instructor).where(
            or_(
                Instructor.email == email_norm,
                Instructor.phone == phone_norm,
                Instructor.licence_number == licence_norm,
            )
        )
    )
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An instructor with this email, phone, or licence number already exists.",
        )

    linked_user = db.scalar(
        select(User).where(User.email == email_norm, User.role == UserRole.INSTRUCTOR)
    )
    if linked_user is not None:
        already = db.scalar(select(Instructor.id).where(Instructor.user_id == linked_user.id))
        if already is not None:
            linked_user = None

    instructor = Instructor(
        user_id=linked_user.id if linked_user else None,
        instructor_code=_generate_instructor_code(db),
        full_name=payload.full_name.strip(),
        email=email_norm,
        phone=phone_norm,
        licence_number=licence_norm,
        licence_expiry=payload.licence_expiry,
        qualified_vehicles=[v.value for v in payload.qualified_vehicles],
        monthly_salary_inr=payload.monthly_salary_inr,
        employment_status=EmploymentStatus.ACTIVE,
        joining_date=payload.joining_date,
        specialization=payload.specialization.strip() if payload.specialization else None,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(instructor)
    db.flush()
    _seed_default_availability(db, instructor.id)

    record_audit(
        db,
        action="instructor.created",
        resource_type="instructor",
        actor_user_id=actor.id,
        resource_id=str(instructor.id),
        request=request,
        details={"instructor_code": instructor.instructor_code},
    )
    if payload.assigned_vehicle_id:
        try:
            assign_instructor_to_vehicle(
                db,
                payload.assigned_vehicle_id,
                VehicleAssignInstructorRequest(instructor_id=instructor.id, notes="Assigned during registration"),
                actor=actor,
                request=request,
            )
        except HTTPException:
            db.rollback()
            raise
    else:
        db.commit()
    db.refresh(instructor)
    return _serialize_instructor(db, instructor)


def list_instructors(
    db: Session,
    *,
    search: str | None = None,
    status_filter: EmploymentStatus | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[InstructorOut], int]:
    stmt = select(Instructor)
    count_stmt = select(func.count(Instructor.id))

    if search:
        pattern = f"%{search.strip()}%"
        cond = or_(
            Instructor.full_name.ilike(pattern),
            Instructor.email.ilike(pattern),
            Instructor.phone.ilike(pattern),
            Instructor.instructor_code.ilike(pattern),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if status_filter is not None:
        stmt = stmt.where(Instructor.employment_status == status_filter)
        count_stmt = count_stmt.where(Instructor.employment_status == status_filter)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(Instructor.id.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
    )
    return [_serialize_instructor(db, item) for item in items], total


def get_instructor(
    db: Session, instructor_id: int, actor: User, *, include_vehicle: bool = False
) -> Instructor | InstructorOut:
    instructor = db.get(Instructor, instructor_id)
    if instructor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instructor not found.")
    _assert_instructor_access(instructor, actor)
    if include_vehicle:
        return _serialize_instructor(db, instructor)
    return instructor


def update_instructor_admin(
    db: Session,
    instructor_id: int,
    payload: InstructorUpdate,
    actor: User,
    request: Request | None = None,
) -> InstructorOut:
    instructor = db.get(Instructor, instructor_id)
    if instructor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instructor not found.")

    updates = payload.model_dump(exclude_unset=True)
    has_vehicle_update = "assigned_vehicle_id" in updates
    new_vehicle_id = updates.pop("assigned_vehicle_id", None)

    if "licence_expiry" in updates and updates["licence_expiry"] is not None:
        _validate_licence_not_expired(updates["licence_expiry"])

    if "email" in updates and updates["email"]:
        email_norm = updates["email"].lower()
        dup = db.scalar(
            select(Instructor).where(Instructor.email == email_norm, Instructor.id != instructor_id)
        )
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already in use.")
        updates["email"] = email_norm

    if "phone" in updates and updates["phone"]:
        phone_norm = updates["phone"].strip()
        dup = db.scalar(
            select(Instructor).where(Instructor.phone == phone_norm, Instructor.id != instructor_id)
        )
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Phone already in use.")
        updates["phone"] = phone_norm

    if "licence_number" in updates and updates["licence_number"]:
        lic_norm = updates["licence_number"].strip().upper()
        dup = db.scalar(
            select(Instructor).where(
                Instructor.licence_number == lic_norm, Instructor.id != instructor_id
            )
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Licence number already in use."
            )
        updates["licence_number"] = lic_norm

    if "qualified_vehicles" in updates and updates["qualified_vehicles"] is not None:
        updates["qualified_vehicles"] = [v.value for v in updates["qualified_vehicles"]]

    for field, val in updates.items():
        setattr(instructor, field, val.strip() if isinstance(val, str) else val)

    if has_vehicle_update:
        active_vas = list(
            db.scalars(
                select(VehicleInstructorAssignment).where(
                    VehicleInstructorAssignment.instructor_id == instructor.id,
                    VehicleInstructorAssignment.is_active.is_(True),
                )
            ).all()
        )
        already_same = new_vehicle_id and any(va.vehicle_id == new_vehicle_id for va in active_vas)
        if not already_same:
            now = datetime.now(timezone.utc)
            for va in active_vas:
                va.is_active = False
                va.assigned_until = now
            db.flush()
            if new_vehicle_id:
                try:
                    assign_instructor_to_vehicle(
                        db,
                        new_vehicle_id,
                        VehicleAssignInstructorRequest(instructor_id=instructor.id, notes="Updated from Instructor Management"),
                        actor=actor,
                        request=request,
                    )
                except HTTPException:
                    db.rollback()
                    raise

    record_audit(
        db,
        action="instructor.updated",
        resource_type="instructor",
        actor_user_id=actor.id,
        resource_id=str(instructor.id),
        request=request,
        details={"updated_fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(instructor)
    return _serialize_instructor(db, instructor)


def update_instructor_self(
    db: Session,
    instructor_id: int,
    payload: InstructorSelfUpdate,
    actor: User,
    request: Request | None = None,
) -> Instructor:
    instructor = get_instructor(db, instructor_id, actor)
    updates = payload.model_dump(exclude_unset=True)
    if "phone" in updates and updates["phone"]:
        phone_norm = updates["phone"].strip()
        dup = db.scalar(
            select(Instructor).where(Instructor.phone == phone_norm, Instructor.id != instructor_id)
        )
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Phone already in use.")
        updates["phone"] = phone_norm

    for field, val in updates.items():
        setattr(instructor, field, val.strip() if isinstance(val, str) else val)

    record_audit(
        db,
        action="instructor.self_updated",
        resource_type="instructor",
        actor_user_id=actor.id,
        resource_id=str(instructor.id),
        request=request,
    )
    db.commit()
    db.refresh(instructor)
    return instructor


def get_availability(db: Session, instructor_id: int, actor: User) -> list[InstructorAvailability]:
    get_instructor(db, instructor_id, actor)
    return list(
        db.scalars(
            select(InstructorAvailability)
            .where(InstructorAvailability.instructor_id == instructor_id)
            .order_by(InstructorAvailability.day_of_week.asc())
        ).all()
    )


def upsert_availability(
    db: Session,
    instructor_id: int,
    slots: list[AvailabilitySlotIn],
    actor: User,
    request: Request | None = None,
) -> list[InstructorAvailability]:
    get_instructor(db, instructor_id, actor)

    for slot in slots:
        if slot.is_working_day:
            if not slot.start_time or not slot.end_time or slot.start_time >= slot.end_time:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Day {slot.day_of_week}: start_time must be before end_time.",
                )
            if slot.break_start and slot.break_end:
                if not (slot.start_time <= slot.break_start < slot.break_end <= slot.end_time):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Day {slot.day_of_week}: break must fall within working hours.",
                    )

        existing = db.scalar(
            select(InstructorAvailability).where(
                InstructorAvailability.instructor_id == instructor_id,
                InstructorAvailability.day_of_week == slot.day_of_week,
            )
        )
        if existing is None:
            existing = InstructorAvailability(instructor_id=instructor_id, day_of_week=slot.day_of_week)
            db.add(existing)
        existing.is_working_day = slot.is_working_day
        existing.start_time = slot.start_time if slot.is_working_day else None
        existing.end_time = slot.end_time if slot.is_working_day else None
        existing.break_start = slot.break_start if slot.is_working_day else None
        existing.break_end = slot.break_end if slot.is_working_day else None

    record_audit(
        db,
        action="instructor.availability_updated",
        resource_type="instructor",
        actor_user_id=actor.id,
        resource_id=str(instructor_id),
        request=request,
    )
    db.commit()
    return get_availability(db, instructor_id, actor)


def request_leave(
    db: Session,
    instructor_id: int,
    payload: LeaveCreate,
    actor: User,
    request: Request | None = None,
) -> InstructorLeave:
    get_instructor(db, instructor_id, actor)
    if payload.end_date < payload.start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Leave end_date cannot be before start_date.",
        )

    overlap = db.scalar(
        select(InstructorLeave).where(
            InstructorLeave.instructor_id == instructor_id,
            InstructorLeave.status != LeaveStatus.REJECTED,
            InstructorLeave.start_date <= payload.end_date,
            InstructorLeave.end_date >= payload.start_date,
        )
    )
    if overlap is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Overlapping leave request already exists.",
        )

    leave = InstructorLeave(
        instructor_id=instructor_id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        reason=payload.reason.strip(),
        status=LeaveStatus.PENDING,
    )
    db.add(leave)
    db.flush()
    record_audit(
        db,
        action="instructor.leave_requested",
        resource_type="instructor_leave",
        actor_user_id=actor.id,
        resource_id=str(leave.id),
        request=request,
    )
    db.commit()
    db.refresh(leave)
    return leave


def list_leaves(db: Session, instructor_id: int, actor: User) -> list[InstructorLeave]:
    get_instructor(db, instructor_id, actor)
    return list(
        db.scalars(
            select(InstructorLeave)
            .where(InstructorLeave.instructor_id == instructor_id)
            .order_by(InstructorLeave.start_date.desc())
        ).all()
    )


def review_leave(
    db: Session,
    leave_id: int,
    payload: LeaveReview,
    actor: User,
    request: Request | None = None,
) -> InstructorLeave:
    leave = db.get(InstructorLeave, leave_id)
    if leave is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave request not found.")
    if payload.status == LeaveStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Review must approve or reject."
        )

    leave.status = payload.status
    leave.reviewed_by_user_id = actor.id
    leave.reviewed_at = datetime.now(timezone.utc)
    record_audit(
        db,
        action="instructor.leave_reviewed",
        resource_type="instructor_leave",
        actor_user_id=actor.id,
        resource_id=str(leave.id),
        request=request,
        details={"status": leave.status.value},
    )
    db.commit()
    db.refresh(leave)
    return leave


def check_in_attendance(
    db: Session, instructor_id: int, actor: User, request: Request | None = None
) -> InstructorAttendance:
    get_instructor(db, instructor_id, actor)
    today = datetime.now(timezone.utc).date()
    existing = db.scalar(
        select(InstructorAttendance).where(
            InstructorAttendance.instructor_id == instructor_id,
            InstructorAttendance.attendance_date == today,
        )
    )
    if existing is not None and existing.check_in_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Already checked in for today."
        )

    now = datetime.now(timezone.utc)
    if existing is None:
        existing = InstructorAttendance(
            instructor_id=instructor_id,
            attendance_date=today,
            status=AttendanceStatus.PRESENT,
            check_in_at=now,
        )
        db.add(existing)
    else:
        existing.status = AttendanceStatus.PRESENT
        existing.check_in_at = now

    record_audit(
        db,
        action="instructor.checked_in",
        resource_type="instructor_attendance",
        actor_user_id=actor.id,
        resource_id=str(instructor_id),
        request=request,
    )
    db.commit()
    db.refresh(existing)
    return existing


def check_out_attendance(
    db: Session, instructor_id: int, actor: User, request: Request | None = None
) -> InstructorAttendance:
    get_instructor(db, instructor_id, actor)
    today = datetime.now(timezone.utc).date()
    existing = db.scalar(
        select(InstructorAttendance).where(
            InstructorAttendance.instructor_id == instructor_id,
            InstructorAttendance.attendance_date == today,
        )
    )
    if existing is None or existing.check_in_at is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot check out before checking in."
        )
    if existing.check_out_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Already checked out for today."
        )

    existing.check_out_at = datetime.now(timezone.utc)
    record_audit(
        db,
        action="instructor.checked_out",
        resource_type="instructor_attendance",
        actor_user_id=actor.id,
        resource_id=str(instructor_id),
        request=request,
    )
    db.commit()
    db.refresh(existing)
    return existing


def mark_attendance_admin(
    db: Session,
    instructor_id: int,
    payload: AttendanceMarkRequest,
    actor: User,
    request: Request | None = None,
) -> InstructorAttendance:
    get_instructor(db, instructor_id, actor)
    rec = db.scalar(
        select(InstructorAttendance).where(
            InstructorAttendance.instructor_id == instructor_id,
            InstructorAttendance.attendance_date == payload.attendance_date,
        )
    )
    if rec is None:
        rec = InstructorAttendance(
            instructor_id=instructor_id,
            attendance_date=payload.attendance_date,
            status=payload.status,
            notes=payload.notes,
        )
        db.add(rec)
    else:
        rec.status = payload.status
        rec.notes = payload.notes

    record_audit(
        db,
        action="instructor.attendance_marked",
        resource_type="instructor_attendance",
        actor_user_id=actor.id,
        resource_id=str(instructor_id),
        request=request,
        details={"date": payload.attendance_date.isoformat(), "status": payload.status.value},
    )
    db.commit()
    db.refresh(rec)
    return rec


def get_monthly_attendance(
    db: Session, instructor_id: int, month: str, actor: User
) -> MonthlyAttendanceSummaryOut:
    get_instructor(db, instructor_id, actor)
    year_s, mon_s = month.split("-")
    year, mon = int(year_s), int(mon_s)
    start_d = date(year, mon, 1)
    end_d = date(year + 1, 1, 1) if mon == 12 else date(year, mon + 1, 1)

    rows = list(
        db.scalars(
            select(InstructorAttendance)
            .where(
                InstructorAttendance.instructor_id == instructor_id,
                InstructorAttendance.attendance_date >= start_d,
                InstructorAttendance.attendance_date < end_d,
            )
            .order_by(InstructorAttendance.attendance_date.desc())
        ).all()
    )
    start_dt = datetime(year, mon, 1, tzinfo=timezone.utc)
    end_dt = datetime(year + 1, 1, 1, tzinfo=timezone.utc) if mon == 12 else datetime(year, mon + 1, 1, tzinfo=timezone.utc)

    total_lessons = (
        db.scalar(
            select(func.count(Booking.id)).where(
                Booking.instructor_id == instructor_id,
                Booking.status == BookingStatus.COMPLETED,
            )
        )
        or 0
    )
    total_mins = (
        db.scalar(
            select(func.coalesce(func.sum(Booking.duration_minutes), 0)).where(
                Booking.instructor_id == instructor_id,
                Booking.status == BookingStatus.COMPLETED,
            )
        )
        or 0
    )
    monthly_lessons = (
        db.scalar(
            select(func.count(Booking.id)).where(
                Booking.instructor_id == instructor_id,
                Booking.status == BookingStatus.COMPLETED,
                Booking.start_time >= start_dt,
                Booking.start_time < end_dt,
            )
        )
        or 0
    )
    monthly_mins = (
        db.scalar(
            select(func.coalesce(func.sum(Booking.duration_minutes), 0)).where(
                Booking.instructor_id == instructor_id,
                Booking.status == BookingStatus.COMPLETED,
                Booking.start_time >= start_dt,
                Booking.start_time < end_dt,
            )
        )
        or 0
    )

    return MonthlyAttendanceSummaryOut(
        month=month,
        present_days=sum(1 for r in rows if r.status == AttendanceStatus.PRESENT),
        half_days=sum(1 for r in rows if r.status == AttendanceStatus.HALF_DAY),
        absent_days=sum(1 for r in rows if r.status == AttendanceStatus.ABSENT),
        leave_days=sum(1 for r in rows if r.status == AttendanceStatus.ON_LEAVE),
        total_completed_lessons=int(total_lessons),
        total_teaching_hours=round(float(total_mins) / 60.0, 2),
        monthly_completed_lessons=int(monthly_lessons),
        monthly_teaching_hours=round(float(monthly_mins) / 60.0, 2),
        records=rows,
    )


def assign_student_to_instructor(
    db: Session,
    instructor_id: int,
    payload: AssignStudentRequest,
    actor: User,
    request: Request | None = None,
) -> AssignmentOut:
    instructor = db.get(Instructor, instructor_id)
    if instructor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instructor not found.")
    if instructor.employment_status != EmploymentStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign students to an inactive or on-leave instructor.",
        )
    if instructor.licence_expiry < datetime.now(timezone.utc).date():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Instructor driving licence has expired.",
        )
    if payload.vehicle_category.value not in instructor.qualified_vehicles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Instructor is not qualified for {payload.vehicle_category.value} training.",
        )

    student = db.get(Student, payload.student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    # Deactivate any existing active assignment for this student & vehicle category (supports reassignment)
    existing_active = list(
        db.scalars(
            select(StudentInstructorAssignment).where(
                StudentInstructorAssignment.student_id == student.id,
                StudentInstructorAssignment.vehicle_category == payload.vehicle_category,
                StudentInstructorAssignment.is_active.is_(True),
            )
        ).all()
    )
    now = datetime.now(timezone.utc)
    for prev in existing_active:
        prev.is_active = False
        prev.unassigned_at = now

    assignment = StudentInstructorAssignment(
        student_id=student.id,
        instructor_id=instructor.id,
        enrollment_id=payload.enrollment_id,
        vehicle_category=payload.vehicle_category,
        is_active=True,
        assigned_by_user_id=actor.id,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(assignment)
    db.flush()
    record_audit(
        db,
        action="instructor.student_assigned",
        resource_type="student_instructor_assignment",
        actor_user_id=actor.id,
        resource_id=str(assignment.id),
        request=request,
        details={
            "student_id": student.id,
            "instructor_id": instructor.id,
            "vehicle_category": payload.vehicle_category.value,
        },
    )
    db.commit()
    db.refresh(assignment)
    assignment.student = student
    assignment.instructor = instructor
    return _serialize_assignment(assignment)


def list_assigned_students(
    db: Session, instructor_id: int, actor: User, active_only: bool = True
) -> list[AssignmentOut]:
    get_instructor(db, instructor_id, actor)
    stmt = (
        select(StudentInstructorAssignment)
        .options(
            selectinload(StudentInstructorAssignment.student),
            selectinload(StudentInstructorAssignment.instructor),
        )
        .where(StudentInstructorAssignment.instructor_id == instructor_id)
    )
    if active_only:
        stmt = stmt.where(StudentInstructorAssignment.is_active.is_(True))
    rows = list(db.scalars(stmt.order_by(StudentInstructorAssignment.assigned_at.desc())).all())
    return [_serialize_assignment(r) for r in rows]


def create_salary_record(
    db: Session,
    instructor_id: int,
    payload: SalaryCreateRequest,
    actor: User,
    request: Request | None = None,
) -> SalaryOut:
    instructor = db.get(Instructor, instructor_id)
    if instructor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instructor not found.")

    dup = db.scalar(
        select(InstructorSalaryRecord).where(
            InstructorSalaryRecord.instructor_id == instructor_id,
            InstructorSalaryRecord.salary_month == payload.salary_month,
        )
    )
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Salary record for {payload.salary_month} already exists.",
        )

    base = payload.base_salary_inr if payload.base_salary_inr is not None else instructor.monthly_salary_inr
    net = max(base + payload.bonus_inr - payload.deductions_inr, 0)

    rec = InstructorSalaryRecord(
        instructor_id=instructor_id,
        salary_month=payload.salary_month,
        base_salary_inr=base,
        bonus_inr=payload.bonus_inr,
        deductions_inr=payload.deductions_inr,
        net_payable_inr=net,
        status=SalaryStatus.PENDING,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(rec)
    db.flush()
    record_audit(
        db,
        action="instructor.salary_created",
        resource_type="instructor_salary",
        actor_user_id=actor.id,
        resource_id=str(rec.id),
        request=request,
        details={"month": rec.salary_month, "net_payable_inr": rec.net_payable_inr},
    )
    db.commit()
    db.refresh(rec)
    rec.instructor = instructor
    return _serialize_salary(rec)


def mark_salary_paid(
    db: Session,
    salary_id: int,
    payload: SalaryPayRequest,
    actor: User,
    request: Request | None = None,
) -> SalaryOut:
    rec = db.scalar(
        select(InstructorSalaryRecord)
        .options(selectinload(InstructorSalaryRecord.instructor))
        .where(InstructorSalaryRecord.id == salary_id)
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salary record not found.")
    if rec.status == SalaryStatus.PAID:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Salary record is already marked as paid."
        )

    rec.status = SalaryStatus.PAID
    rec.payment_reference = payload.payment_reference.strip()
    rec.paid_at = datetime.now(timezone.utc)
    if payload.notes:
        rec.notes = payload.notes.strip()

    record_audit(
        db,
        action="instructor.salary_paid",
        resource_type="instructor_salary",
        actor_user_id=actor.id,
        resource_id=str(rec.id),
        request=request,
        details={"reference": rec.payment_reference},
    )
    db.commit()
    db.refresh(rec)
    return _serialize_salary(rec)


def list_instructor_salaries(db: Session, instructor_id: int, actor: User) -> list[SalaryOut]:
    get_instructor(db, instructor_id, actor)
    rows = list(
        db.scalars(
            select(InstructorSalaryRecord)
            .options(selectinload(InstructorSalaryRecord.instructor))
            .where(InstructorSalaryRecord.instructor_id == instructor_id)
            .order_by(InstructorSalaryRecord.salary_month.desc())
        ).all()
    )
    return [_serialize_salary(r) for r in rows]


def get_monthly_payout_report(db: Session, month: str) -> MonthlyPayoutReportOut:
    rows = list(
        db.scalars(
            select(InstructorSalaryRecord)
            .options(selectinload(InstructorSalaryRecord.instructor))
            .where(InstructorSalaryRecord.salary_month == month)
            .order_by(InstructorSalaryRecord.id.asc())
        ).all()
    )
    serialized = [_serialize_salary(r) for r in rows]
    total_payable = sum(r.net_payable_inr for r in rows)
    total_paid = sum(r.net_payable_inr for r in rows if r.status == SalaryStatus.PAID)
    return MonthlyPayoutReportOut(
        salary_month=month,
        total_records=len(rows),
        total_payable_inr=total_payable,
        total_paid_inr=total_paid,
        total_pending_inr=max(total_payable - total_paid, 0),
        records=serialized,
    )
