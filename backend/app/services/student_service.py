"""Business services for students, enquiries, courses, enrollments, documents, and QR IDs."""

import io
import secrets
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

import segno
from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit
from app.services.upload_service import (
    cleanup_upload_file,
    resolve_safe_upload_path,
    save_validated_document,
)
from app.models.booking import Booking, BookingStatus
from app.models.instructor import Instructor, StudentInstructorAssignment
from app.models.course import Course, ensure_default_courses
from app.models.student import (
    DocumentStatus,
    Enquiry,
    EnquiryStatus,
    Enrollment,
    EnrollmentStatus,
    Student,
    StudentDocument,
    StudentStatus,
)
from app.models.user import User, UserRole
from app.schemas.student import (
    AttendanceSummaryOut,
    DocumentVerifyRequest,
    EnquiryConvertRequest,
    EnquiryCreate,
    EnquiryOut,
    EnquiryUpdate,
    EnrollmentCreate,
    EnrollmentOut,
    EnrollmentUpdate,
    PaymentSummaryOut,
    QRVerifyOut,
    StudentCreate,
    StudentProfileOut,
    StudentUpdate,
)

ALLOWED_DOC_MIME_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_DOC_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


def _normalize_phone(phone: str) -> str:
    return phone.strip()


def _generate_student_code(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"DX-{year}-"
    count = db.scalar(select(func.count(Student.id)).where(Student.student_code.like(f"{prefix}%"))) or 0
    seq = count + 1
    while True:
        candidate = f"{prefix}{seq:04d}"
        if db.scalar(select(Student.id).where(Student.student_code == candidate)) is None:
            return candidate
        seq += 1


def _serialize_enrollment(enr: Enrollment) -> EnrollmentOut:
    return EnrollmentOut(
        id=enr.id,
        student_id=enr.student_id,
        course_id=enr.course_id,
        course_name=enr.course.name if enr.course else None,
        course_code=enr.course.code if enr.course else None,
        status=enr.status,
        extra_lessons=enr.extra_lessons,
        total_lessons_allocated=enr.total_lessons_allocated,
        lessons_completed=enr.lessons_completed,
        fee_snapshot_inr=enr.fee_snapshot_inr,
        amount_paid_inr=enr.amount_paid_inr,
        enrolled_at=enr.enrolled_at,
        completed_at=enr.completed_at,
        notes=enr.notes,
    )


def _serialize_enquiry(enq: Enquiry) -> EnquiryOut:
    return EnquiryOut(
        id=enq.id,
        full_name=enq.full_name,
        email=enq.email,
        phone=enq.phone,
        interested_course_id=enq.interested_course_id,
        interested_course_name=enq.interested_course.name if enq.interested_course else None,
        status=enq.status,
        follow_up_date=enq.follow_up_date,
        source=enq.source,
        notes=enq.notes,
        converted_student_id=enq.converted_student_id,
        converted_at=enq.converted_at,
        created_at=enq.created_at,
    )


def _instructor_assigned_student_ids(db: Session, actor: User) -> set[int]:
    """Return student IDs actively assigned to the acting instructor."""
    instructor = db.scalar(
        select(Instructor).where(
            or_(Instructor.user_id == actor.id, Instructor.email == actor.email)
        )
    )
    if instructor is None:
        return set()
    rows = db.scalars(
        select(StudentInstructorAssignment.student_id).where(
            StudentInstructorAssignment.instructor_id == instructor.id,
            StudentInstructorAssignment.is_active.is_(True),
        )
    ).all()
    return set(rows)


def _assert_student_access(student: Student, actor: User, db: Session | None = None) -> None:
    if actor.role == UserRole.ADMIN:
        return
    if actor.role == UserRole.INSTRUCTOR:
        if db is not None and student.id in _instructor_assigned_student_ids(db, actor):
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Instructors can only access students assigned to them.",
        )
    if actor.role == UserRole.STUDENT and student.user_id == actor.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this student record.",
    )


def _assert_student_doc_access(student: Student, actor: User) -> None:
    if actor.role == UserRole.ADMIN:
        return
    if actor.role == UserRole.STUDENT and student.user_id == actor.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Only administrators or the owning student can access private student documents.",
    )


def create_student(
    db: Session,
    payload: StudentCreate,
    actor: User,
    request: Request | None = None,
    *,
    auto_commit: bool = True,
) -> Student:
    email_norm = payload.email.lower()
    phone_norm = _normalize_phone(payload.phone)

    duplicate = db.scalar(
        select(Student).where(or_(Student.email == email_norm, Student.phone == phone_norm))
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this email or phone number already exists.",
        )

    linked_user = db.scalar(
        select(User).where(User.email == email_norm, User.role == UserRole.STUDENT)
    )
    if linked_user is not None:
        already_linked = db.scalar(select(Student.id).where(Student.user_id == linked_user.id))
        if already_linked is not None:
            linked_user = None

    student = Student(
        user_id=linked_user.id if linked_user else None,
        student_code=_generate_student_code(db),
        qr_token=secrets.token_urlsafe(24),
        full_name=payload.full_name.strip(),
        email=email_norm,
        phone=phone_norm,
        date_of_birth=payload.date_of_birth,
        address=payload.address.strip() if payload.address else None,
        emergency_contact_name=payload.emergency_contact_name.strip(),
        emergency_contact_phone=_normalize_phone(payload.emergency_contact_phone),
        emergency_contact_relation=(
            payload.emergency_contact_relation.strip() if payload.emergency_contact_relation else None
        ),
        status=StudentStatus.ACTIVE,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(student)
    db.flush()
    record_audit(
        db,
        action="student.created",
        resource_type="student",
        actor_user_id=actor.id,
        resource_id=str(student.id),
        request=request,
        details={"student_code": student.student_code},
    )
    if auto_commit:
        db.commit()
        db.refresh(student)
    return student


def list_students(
    db: Session,
    *,
    actor: User | None = None,
    search: str | None = None,
    status_filter: StudentStatus | None = None,
    course_id: int | None = None,
    instructor_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    from app.models.booking import Booking, BookingStatus
    from app.models.finance import Invoice, InvoiceStatus
    from app.models.rto import DrivingLicenceApplication, LearnerLicenceApplication

    stmt = select(Student)
    count_stmt = select(func.count(Student.id))

    if actor is not None and actor.role == UserRole.INSTRUCTOR:
        assigned_ids = _instructor_assigned_student_ids(db, actor)
        if not assigned_ids:
            return [], 0
        stmt = stmt.where(Student.id.in_(assigned_ids))
        count_stmt = count_stmt.where(Student.id.in_(assigned_ids))

    if course_id is not None:
        course_sids = select(Enrollment.student_id).where(Enrollment.course_id == course_id)
        stmt = stmt.where(Student.id.in_(course_sids))
        count_stmt = count_stmt.where(Student.id.in_(course_sids))

    if instructor_id is not None:
        instr_sids = select(StudentInstructorAssignment.student_id).where(
            StudentInstructorAssignment.instructor_id == instructor_id,
            StudentInstructorAssignment.is_active.is_(True),
        )
        stmt = stmt.where(Student.id.in_(instr_sids))
        count_stmt = count_stmt.where(Student.id.in_(instr_sids))

    if search:
        pattern = f"%{search.strip()}%"
        cond = or_(
            Student.full_name.ilike(pattern),
            Student.email.ilike(pattern),
            Student.phone.ilike(pattern),
            Student.student_code.ilike(pattern),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if status_filter is not None:
        stmt = stmt.where(Student.status == status_filter)
        count_stmt = count_stmt.where(Student.status == status_filter)

    total = db.scalar(count_stmt) or 0
    students = list(
        db.scalars(
            stmt.order_by(Student.id.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
    )
    if not students:
        return [], total

    sids = [s.id for s in students]
    enr_by_sid: dict[int, Enrollment] = {}
    for e in db.scalars(
        select(Enrollment)
        .options(selectinload(Enrollment.course))
        .where(Enrollment.student_id.in_(sids))
        .order_by(Enrollment.id.asc())
    ).all():
        enr_by_sid[e.student_id] = e

    instr_by_sid: dict[int, str] = {}
    for a in db.scalars(
        select(StudentInstructorAssignment)
        .options(selectinload(StudentInstructorAssignment.instructor))
        .where(
            StudentInstructorAssignment.student_id.in_(sids),
            StudentInstructorAssignment.is_active.is_(True),
        )
    ).all():
        if a.instructor is not None:
            instr_by_sid[a.student_id] = a.instructor.full_name

    inv_by_sid: dict[int, list[Invoice]] = {}
    for inv in db.scalars(select(Invoice).where(Invoice.student_id.in_(sids))).all():
        inv_by_sid.setdefault(inv.student_id, []).append(inv)

    bk_counts: dict[int, list[int]] = {}
    for sid, b_status in db.execute(
        select(Booking.student_id, Booking.status).where(
            Booking.student_id.in_(sids),
            Booking.status.in_([BookingStatus.COMPLETED, BookingStatus.NO_SHOW]),
        )
    ).all():
        pair = bk_counts.setdefault(sid, [0, 0])
        pair[1] += 1
        if b_status == BookingStatus.COMPLETED:
            pair[0] += 1

    ll_by_sid: dict[int, str] = {}
    for ll in db.scalars(
        select(LearnerLicenceApplication)
        .where(LearnerLicenceApplication.student_id.in_(sids))
        .order_by(LearnerLicenceApplication.id.asc())
    ).all():
        ll_by_sid[ll.student_id] = f"LL: {ll.status.value.replace('_', ' ').title()}"
    dl_by_sid: dict[int, str] = {}
    for dl in db.scalars(
        select(DrivingLicenceApplication)
        .where(DrivingLicenceApplication.student_id.in_(sids))
        .order_by(DrivingLicenceApplication.id.asc())
    ).all():
        dl_by_sid[dl.student_id] = f"DL: {dl.status.value.replace('_', ' ').title()}"

    enriched: list[dict] = []
    for st in students:
        enr = enr_by_sid.get(st.id)
        pct = (
            min(100, round((enr.lessons_completed / enr.total_lessons_allocated) * 100))
            if enr and enr.total_lessons_allocated > 0
            else 0
        )
        invs = inv_by_sid.get(st.id, [])
        if not invs:
            pay_label = "No Invoice"
        elif all(i.status == InvoiceStatus.PAID for i in invs):
            pay_label = "Paid"
        elif any(i.amount_paid > 0 for i in invs):
            pay_label = "Partial"
        else:
            pay_label = "Pending"

        att_pair = bk_counts.get(st.id)
        att_label = f"{att_pair[0]}/{att_pair[1]} ({round(att_pair[0] / att_pair[1] * 100)}%)" if att_pair else "0/0"

        enriched.append(
            {
                "id": st.id,
                "user_id": st.user_id,
                "student_code": st.student_code,
                "qr_token": st.qr_token,
                "full_name": st.full_name,
                "email": st.email,
                "phone": st.phone,
                "date_of_birth": st.date_of_birth,
                "address": st.address,
                "emergency_contact_name": st.emergency_contact_name,
                "emergency_contact_phone": st.emergency_contact_phone,
                "emergency_contact_relation": st.emergency_contact_relation,
                "status": st.status,
                "notes": st.notes,
                "created_at": st.created_at,
                "updated_at": st.updated_at,
                "enrolled_course": enr.course.name if enr and enr.course else None,
                "assigned_instructor": instr_by_sid.get(st.id),
                "enrolled_at": enr.enrolled_at if enr else None,
                "payment_status": pay_label,
                "attendance_rate": att_label,
                "learning_progress_percent": pct,
                "licence_status": dl_by_sid.get(st.id) or ll_by_sid.get(st.id) or "Not Started",
                "is_demo": st.student_code.startswith("DEMO-"),
            }
        )
    return enriched, total


def get_student_profile(db: Session, student_id: int, actor: User) -> StudentProfileOut:
    student = db.scalar(
        select(Student)
        .options(
            selectinload(Student.enrollments).selectinload(Enrollment.course),
            selectinload(Student.documents),
        )
        .where(Student.id == student_id)
    )
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    _assert_student_access(student, actor, db)

    enrollments = [_serialize_enrollment(e) for e in student.enrollments]
    total_fee = sum(e.fee_snapshot_inr for e in student.enrollments if e.status != EnrollmentStatus.CANCELLED)
    total_paid = sum(e.amount_paid_inr for e in student.enrollments if e.status != EnrollmentStatus.CANCELLED)
    total_alloc = sum(
        e.total_lessons_allocated for e in student.enrollments if e.status != EnrollmentStatus.CANCELLED
    )
    total_done = sum(
        e.lessons_completed for e in student.enrollments if e.status != EnrollmentStatus.CANCELLED
    )
    pct = round((total_done / total_alloc) * 100.0, 1) if total_alloc > 0 else 0.0

    completed_bookings = list(
        db.scalars(
            select(Booking)
            .options(
                selectinload(Booking.course),
                selectinload(Booking.instructor),
                selectinload(Booking.vehicle),
                selectinload(Booking.session),
            )
            .where(Booking.student_id == student_id, Booking.status == BookingStatus.COMPLETED)
            .order_by(Booking.start_time.desc())
        ).all()
    )

    return StudentProfileOut(
        student=student,
        enrollments=enrollments,
        documents=list(student.documents),
        payment_summary=PaymentSummaryOut(
            total_fee_inr=total_fee,
            total_paid_inr=total_paid,
            outstanding_inr=max(total_fee - total_paid, 0),
        ),
        attendance_summary=AttendanceSummaryOut(
            total_lessons_allocated=total_alloc,
            lessons_completed=total_done,
            completion_percent=pct,
        ),
        lesson_history=[
            {
                "booking_id": b.id,
                "booking_code": b.booking_code,
                "course_name": b.course.name if b.course else "",
                "instructor_name": b.instructor.full_name if b.instructor else "",
                "vehicle_reg": b.vehicle.registration_number if b.vehicle else "",
                "start_time": b.start_time.isoformat(),
                "duration_minutes": b.duration_minutes,
                "lesson_outcome": b.session.lesson_outcome if b.session else None,
                "instructor_notes": b.session.instructor_notes if b.session else None,
            }
            for b in completed_bookings
        ],
    )


def update_student(
    db: Session,
    student_id: int,
    payload: StudentUpdate,
    actor: User,
    request: Request | None = None,
) -> Student:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "email" in updates and updates["email"]:
        email_norm = updates["email"].lower()
        dup = db.scalar(select(Student).where(Student.email == email_norm, Student.id != student_id))
        if dup is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already in use.")
        updates["email"] = email_norm

    if "phone" in updates and updates["phone"]:
        phone_norm = _normalize_phone(updates["phone"])
        dup = db.scalar(select(Student).where(Student.phone == phone_norm, Student.id != student_id))
        if dup is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Phone already in use.")
        updates["phone"] = phone_norm

    for field, val in updates.items():
        setattr(student, field, val.strip() if isinstance(val, str) else val)

    record_audit(
        db,
        action="student.updated",
        resource_type="student",
        actor_user_id=actor.id,
        resource_id=str(student.id),
        request=request,
        details={"updated_fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(student)
    return student


def enroll_student(
    db: Session,
    student_id: int,
    payload: EnrollmentCreate,
    actor: User,
    request: Request | None = None,
    *,
    auto_commit: bool = True,
) -> EnrollmentOut:
    ensure_default_courses(db)
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    course = db.get(Course, payload.course_id)
    if course is None or not course.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found or inactive.")

    existing_active = db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == student_id,
            Enrollment.course_id == course.id,
            Enrollment.status == EnrollmentStatus.ACTIVE,
        )
    )
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student already has an active enrolment in this course.",
        )

    total_lessons = course.lessons_count + payload.extra_lessons
    fee_inr = (
        course.base_fee_inr * total_lessons
        if course.code == "REFRESHER"
        else course.base_fee_inr
    )

    enr = Enrollment(
        student_id=student.id,
        course_id=course.id,
        status=EnrollmentStatus.ACTIVE,
        extra_lessons=payload.extra_lessons,
        total_lessons_allocated=total_lessons,
        lessons_completed=0,
        fee_snapshot_inr=fee_inr,
        amount_paid_inr=0,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(enr)
    db.flush()
    record_audit(
        db,
        action="enrollment.created",
        resource_type="enrollment",
        actor_user_id=actor.id,
        resource_id=str(enr.id),
        request=request,
        details={"student_id": student.id, "course_code": course.code},
    )
    if auto_commit:
        db.commit()
        db.refresh(enr)
    enr.course = course
    return _serialize_enrollment(enr)


def update_enrollment(
    db: Session,
    enrollment_id: int,
    payload: EnrollmentUpdate,
    actor: User,
    request: Request | None = None,
) -> EnrollmentOut:
    enr = db.scalar(
        select(Enrollment).options(selectinload(Enrollment.course)).where(Enrollment.id == enrollment_id)
    )
    if enr is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrolment not found.")

    if payload.status is not None:
        enr.status = payload.status
        if payload.status == EnrollmentStatus.COMPLETED and enr.completed_at is None:
            enr.completed_at = datetime.now(timezone.utc)
    if payload.extra_lessons is not None:
        enr.extra_lessons = payload.extra_lessons
        enr.total_lessons_allocated = enr.course.lessons_count + payload.extra_lessons
    if payload.notes is not None:
        enr.notes = payload.notes.strip() if payload.notes else None

    record_audit(
        db,
        action="enrollment.updated",
        resource_type="enrollment",
        actor_user_id=actor.id,
        resource_id=str(enr.id),
        request=request,
        details={"status": enr.status.value},
    )
    db.commit()
    db.refresh(enr)
    return _serialize_enrollment(enr)


def create_enquiry(
    db: Session, payload: EnquiryCreate, actor: User, request: Request | None = None
) -> EnquiryOut:
    ensure_default_courses(db)
    if payload.interested_course_id is not None:
        course = db.get(Course, payload.interested_course_id)
        if course is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interested course not found.")

    enq = Enquiry(
        full_name=payload.full_name.strip(),
        email=payload.email.lower() if payload.email else None,
        phone=_normalize_phone(payload.phone),
        interested_course_id=payload.interested_course_id,
        status=EnquiryStatus.NEW,
        follow_up_date=payload.follow_up_date,
        source=payload.source.strip() if payload.source else None,
        notes=payload.notes.strip() if payload.notes else None,
        created_by_user_id=actor.id,
    )
    db.add(enq)
    db.flush()
    record_audit(
        db,
        action="enquiry.created",
        resource_type="enquiry",
        actor_user_id=actor.id,
        resource_id=str(enq.id),
        request=request,
    )
    db.commit()
    db.refresh(enq)
    if enq.interested_course_id:
        enq.interested_course = db.get(Course, enq.interested_course_id)
    return _serialize_enquiry(enq)


def list_enquiries(
    db: Session,
    *,
    search: str | None = None,
    status_filter: EnquiryStatus | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[EnquiryOut], int]:
    stmt = select(Enquiry).options(selectinload(Enquiry.interested_course))
    count_stmt = select(func.count(Enquiry.id))

    if search:
        pattern = f"%{search.strip()}%"
        cond = or_(Enquiry.full_name.ilike(pattern), Enquiry.phone.ilike(pattern), Enquiry.email.ilike(pattern))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if status_filter is not None:
        stmt = stmt.where(Enquiry.status == status_filter)
        count_stmt = count_stmt.where(Enquiry.status == status_filter)

    total = db.scalar(count_stmt) or 0
    rows = list(
        db.scalars(
            stmt.order_by(Enquiry.id.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
    )
    return [_serialize_enquiry(r) for r in rows], total


def update_enquiry(
    db: Session, enquiry_id: int, payload: EnquiryUpdate, actor: User, request: Request | None = None
) -> EnquiryOut:
    enq = db.scalar(
        select(Enquiry).options(selectinload(Enquiry.interested_course)).where(Enquiry.id == enquiry_id)
    )
    if enq is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enquiry not found.")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(enq, k, v.strip() if isinstance(v, str) else v)

    record_audit(
        db,
        action="enquiry.updated",
        resource_type="enquiry",
        actor_user_id=actor.id,
        resource_id=str(enq.id),
        request=request,
        details={"updated_fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(enq)
    return _serialize_enquiry(enq)


def convert_enquiry_to_student(
    db: Session,
    enquiry_id: int,
    payload: EnquiryConvertRequest,
    actor: User,
    request: Request | None = None,
) -> Student:
    enq = db.get(Enquiry, enquiry_id)
    if enq is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enquiry not found.")
    if enq.status == EnquiryStatus.CONVERTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Enquiry has already been converted."
        )

    student = create_student(
        db,
        StudentCreate(
            full_name=enq.full_name,
            email=payload.email,
            phone=enq.phone,
            date_of_birth=payload.date_of_birth,
            address=payload.address,
            emergency_contact_name=payload.emergency_contact_name,
            emergency_contact_phone=payload.emergency_contact_phone,
            emergency_contact_relation=payload.emergency_contact_relation,
            notes=enq.notes,
        ),
        actor=actor,
        request=request,
        auto_commit=False,
    )

    target_course_id = payload.course_id or enq.interested_course_id
    if target_course_id is not None:
        enroll_student(
            db,
            student.id,
            EnrollmentCreate(course_id=target_course_id),
            actor=actor,
            request=request,
            auto_commit=False,
        )

    enq.status = EnquiryStatus.CONVERTED
    enq.converted_student_id = student.id
    enq.converted_at = datetime.now(timezone.utc)

    record_audit(
        db,
        action="enquiry.converted",
        resource_type="enquiry",
        actor_user_id=actor.id,
        resource_id=str(enq.id),
        request=request,
        details={"student_id": student.id},
    )
    db.commit()
    db.refresh(student)
    return student


async def upload_student_document(
    db: Session,
    student_id: int,
    doc_type: str,
    file: UploadFile,
    expiry_date: date | None,
    actor: User,
    request: Request | None = None,
) -> StudentDocument:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    _assert_student_doc_access(student, actor)

    saved = await save_validated_document(file, subdir=f"student_{student.id}")
    doc = StudentDocument(
        student_id=student.id,
        doc_type=doc_type.strip()[:50],
        original_filename=saved.original_filename,
        stored_filename=saved.stored_rel,
        content_type=saved.content_type,
        file_size_bytes=saved.size_bytes,
        status=DocumentStatus.PENDING,
        expiry_date=expiry_date,
        uploaded_by_user_id=actor.id,
    )
    try:
        db.add(doc)
        db.flush()
        record_audit(
            db,
            action="document.uploaded",
            resource_type="student_document",
            actor_user_id=actor.id,
            resource_id=str(doc.id),
            request=request,
            details={"student_id": student.id, "doc_type": doc.doc_type},
        )
        db.commit()
    except Exception:
        db.rollback()
        cleanup_upload_file(saved.target_path)
        raise
    db.refresh(doc)
    return doc


def get_student_document_for_download(
    db: Session, student_id: int, doc_id: int, actor: User
) -> tuple[StudentDocument, Path]:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    _assert_student_doc_access(student, actor)

    doc = db.scalar(
        select(StudentDocument).where(
            StudentDocument.id == doc_id, StudentDocument.student_id == student_id
        )
    )
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    return doc, resolve_safe_upload_path(doc.stored_filename)


def verify_student_document(
    db: Session,
    student_id: int,
    doc_id: int,
    payload: DocumentVerifyRequest,
    actor: User,
    request: Request | None = None,
) -> StudentDocument:
    doc = db.scalar(
        select(StudentDocument).where(
            StudentDocument.id == doc_id, StudentDocument.student_id == student_id
        )
    )
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    doc.status = payload.status
    doc.rejection_reason = (
        payload.rejection_reason.strip() if payload.rejection_reason and payload.status == DocumentStatus.REJECTED else None
    )
    doc.verified_by_user_id = actor.id
    doc.verified_at = datetime.now(timezone.utc)

    record_audit(
        db,
        action="document.verified",
        resource_type="student_document",
        actor_user_id=actor.id,
        resource_id=str(doc.id),
        request=request,
        details={"status": doc.status.value},
    )
    db.commit()
    db.refresh(doc)
    return doc


def generate_student_qr_svg(db: Session, student_id: int, actor: User) -> bytes:
    """Generate a privacy-preserving SVG QR code containing only an opaque token."""
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    _assert_student_access(student, actor, db)

    qr = segno.make(f"drivex://student-id/{student.qr_token}", error="M")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=5, border=2, xmldecl=False)
    return buf.getvalue()


def verify_student_qr_token(db: Session, qr_token: str) -> QRVerifyOut:
    student = db.scalar(
        select(Student)
        .options(selectinload(Student.enrollments).selectinload(Enrollment.course))
        .where(Student.qr_token == qr_token)
    )
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid QR student ID.")

    active_courses = [
        e.course.name
        for e in student.enrollments
        if e.status == EnrollmentStatus.ACTIVE and e.course is not None
    ]
    return QRVerifyOut(
        student_id=student.id,
        student_code=student.student_code,
        full_name=student.full_name,
        status=student.status,
        active_courses=active_courses,
    )
