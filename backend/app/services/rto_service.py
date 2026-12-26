"""Business services for Phase 7 Driving Licence & RTO Management."""

import calendar
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit
from app.core.config import get_settings
from app.services.upload_service import (
    cleanup_upload_file,
    resolve_safe_upload_path,
    save_validated_document,
)
from app.models.finance import InvoiceItemType
from app.models.instructor import Instructor, StudentInstructorAssignment
from app.models.rto import (
    DLStatus,
    DrivingLicenceApplication,
    LLStatus,
    LearnerLicenceApplication,
    LicenceDocument,
    RTOOffice,
    RTOTest,
    RTOTestOutcome,
)
from app.models.student import DocumentStatus, Student
from app.models.user import User, UserRole
from app.models.vehicle import Vehicle
from app.schemas.finance import InvoiceCreate, InvoiceItemCreate
from app.schemas.rto import (
    DLApplicationCreate,
    DLApplicationOut,
    DLApplicationUpdate,
    GovtFeeInvoiceCreate,
    LLApplicationCreate,
    LLApplicationOut,
    LLApplicationUpdate,
    LicenceDocumentVerify,
    RTODashboardOut,
    RTOOfficeCreate,
    RTOOfficeUpdate,
    RTORetestCreate,
    RTOTestCreate,
    RTOTestOut,
    RTOTestOutcomeUpdate,
)
from app.services.finance_service import create_invoice
from app.services.notification_service import get_notification_provider
from app.services.student_service import ALLOWED_DOC_MIME_TYPES, MAX_DOC_SIZE_BYTES

LL_TRANSITIONS: dict[LLStatus, set[LLStatus]] = {
    LLStatus.DRAFT: {LLStatus.DOCUMENTS_PENDING, LLStatus.READY_FOR_SUBMISSION, LLStatus.SUBMITTED},
    LLStatus.DOCUMENTS_PENDING: {LLStatus.READY_FOR_SUBMISSION, LLStatus.SUBMITTED, LLStatus.REJECTED},
    LLStatus.READY_FOR_SUBMISSION: {LLStatus.SUBMITTED, LLStatus.DOCUMENTS_PENDING},
    LLStatus.SUBMITTED: {LLStatus.UNDER_REVIEW, LLStatus.APPROVED, LLStatus.REJECTED},
    LLStatus.UNDER_REVIEW: {LLStatus.APPROVED, LLStatus.REJECTED},
    LLStatus.APPROVED: {LLStatus.ISSUED, LLStatus.REJECTED},
    LLStatus.ISSUED: {LLStatus.EXPIRED},
    LLStatus.REJECTED: set(),
    LLStatus.EXPIRED: set(),
}

DL_TRANSITIONS: dict[DLStatus, set[DLStatus]] = {
    DLStatus.DRAFT: {DLStatus.DOCUMENTS_PENDING, DLStatus.READY_FOR_SUBMISSION, DLStatus.SUBMITTED},
    DLStatus.DOCUMENTS_PENDING: {DLStatus.READY_FOR_SUBMISSION, DLStatus.SUBMITTED, DLStatus.REJECTED},
    DLStatus.READY_FOR_SUBMISSION: {DLStatus.SUBMITTED, DLStatus.DOCUMENTS_PENDING},
    DLStatus.SUBMITTED: {DLStatus.UNDER_REVIEW, DLStatus.APPROVED, DLStatus.REJECTED},
    DLStatus.UNDER_REVIEW: {DLStatus.APPROVED, DLStatus.REJECTED},
    DLStatus.APPROVED: {DLStatus.ISSUED, DLStatus.REJECTED},
    DLStatus.ISSUED: set(),
    DLStatus.REJECTED: set(),
}


def _add_months(start: date, months: int) -> date:
    month_idx = start.month - 1 + months
    year = start.year + month_idx // 12
    month = month_idx % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _gen_ref(db: Session, model_cls, col, prefix: str) -> str:
    year = datetime.now(timezone.utc).year
    full = f"{prefix}-{year}-"
    count = db.scalar(select(func.count(model_cls.id)).where(col.like(f"{full}%"))) or 0
    seq = count + 1
    while True:
        cand = f"{full}{seq:05d}"
        if db.scalar(select(model_cls.id).where(col == cand)) is None:
            return cand
        seq += 1


def _serialize_ll(ll: LearnerLicenceApplication) -> LLApplicationOut:
    return LLApplicationOut(
        id=ll.id,
        application_ref=ll.application_ref,
        student_id=ll.student_id,
        student_name=ll.student.full_name if ll.student else None,
        student_code=ll.student.student_code if ll.student else None,
        rto_office_id=ll.rto_office_id,
        rto_office_name=ll.rto_office.name if ll.rto_office else None,
        vehicle_categories=ll.vehicle_categories,
        status=ll.status,
        submission_date=ll.submission_date,
        ll_number=ll.ll_number,
        issue_date=ll.issue_date,
        expiry_date=ll.expiry_date,
        earliest_dl_test_date=ll.earliest_dl_test_date,
        govt_fee_invoice_id=ll.govt_fee_invoice_id,
        notes=ll.notes,
        created_at=ll.created_at,
    )


def _serialize_dl(dl: DrivingLicenceApplication) -> DLApplicationOut:
    return DLApplicationOut(
        id=dl.id,
        application_ref=dl.application_ref,
        student_id=dl.student_id,
        student_name=dl.student.full_name if dl.student else None,
        student_code=dl.student.student_code if dl.student else None,
        ll_application_id=dl.ll_application_id,
        ll_number=dl.ll_application.ll_number if dl.ll_application else None,
        rto_office_id=dl.rto_office_id,
        rto_office_name=dl.rto_office.name if dl.rto_office else None,
        vehicle_categories=dl.vehicle_categories,
        status=dl.status,
        submission_date=dl.submission_date,
        dl_number=dl.dl_number,
        issue_date=dl.issue_date,
        expiry_date=dl.expiry_date,
        govt_fee_invoice_id=dl.govt_fee_invoice_id,
        notes=dl.notes,
        created_at=dl.created_at,
    )


def _serialize_test(t: RTOTest) -> RTOTestOut:
    return RTOTestOut(
        id=t.id,
        booking_ref=t.booking_ref,
        student_id=t.student_id,
        student_name=t.student.full_name if t.student else None,
        student_code=t.student.student_code if t.student else None,
        ll_application_id=t.ll_application_id,
        dl_application_id=t.dl_application_id,
        rto_office_id=t.rto_office_id,
        rto_office_name=t.rto_office.name if t.rto_office else None,
        test_type=t.test_type,
        vehicle_category=t.vehicle_category,
        assigned_vehicle_id=t.assigned_vehicle_id,
        test_date=t.test_date,
        test_time=t.test_time,
        attempt_number=t.attempt_number,
        rescheduled_from_test_id=t.rescheduled_from_test_id,
        outcome=t.outcome,
        instructor_notes=t.instructor_notes,
        preparation_notes=t.preparation_notes,
        govt_fee_invoice_id=t.govt_fee_invoice_id,
        created_at=t.created_at,
    )


# --- RTO Offices ---
def create_rto_office(db: Session, payload: RTOOfficeCreate, actor: User, request: Request | None = None) -> RTOOffice:
    code_norm = payload.rto_code.strip().upper()
    if db.scalar(select(RTOOffice.id).where(RTOOffice.rto_code == code_norm)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="RTO code already exists.")

    office = RTOOffice(
        rto_code=code_norm,
        name=payload.name.strip(),
        address=payload.address.strip(),
        city=payload.city.strip(),
        state=payload.state.strip(),
        contact_phone=payload.contact_phone.strip() if payload.contact_phone else None,
        contact_email=payload.contact_email.lower() if payload.contact_email else None,
        is_active=True,
    )
    db.add(office)
    db.flush()
    record_audit(
        db,
        action="rto.office_created",
        resource_type="rto_office",
        actor_user_id=actor.id,
        resource_id=str(office.id),
        request=request,
        details={"rto_code": office.rto_code},
    )
    db.commit()
    db.refresh(office)
    return office


def list_rto_offices(db: Session, active_only: bool = False) -> list[RTOOffice]:
    stmt = select(RTOOffice)
    if active_only:
        stmt = stmt.where(RTOOffice.is_active.is_(True))
    return list(db.scalars(stmt.order_by(RTOOffice.rto_code.asc())).all())


def update_rto_office(
    db: Session, office_id: int, payload: RTOOfficeUpdate, actor: User, request: Request | None = None
) -> RTOOffice:
    office = db.get(RTOOffice, office_id)
    if office is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RTO office not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(office, k, v.strip() if isinstance(v, str) else v)
    record_audit(
        db,
        action="rto.office_updated",
        resource_type="rto_office",
        actor_user_id=actor.id,
        resource_id=str(office.id),
        request=request,
    )
    db.commit()
    db.refresh(office)
    return office


# --- Learner's Licence Applications ---
def create_ll_application(
    db: Session, payload: LLApplicationCreate, actor: User, request: Request | None = None
) -> LLApplicationOut:
    student = db.get(Student, payload.student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    if payload.rto_office_id is not None:
        office = db.get(RTOOffice, payload.rto_office_id)
        if office is None or not office.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Active RTO office not found.")

    ll = LearnerLicenceApplication(
        application_ref=_gen_ref(db, LearnerLicenceApplication, LearnerLicenceApplication.application_ref, "LL"),
        student_id=student.id,
        rto_office_id=payload.rto_office_id,
        vehicle_categories=[v.value for v in payload.vehicle_categories],
        status=LLStatus.DRAFT,
        notes=payload.notes.strip() if payload.notes else None,
        created_by_user_id=actor.id,
    )
    db.add(ll)
    db.flush()
    record_audit(
        db,
        action="rto.ll_created",
        resource_type="learner_licence",
        actor_user_id=actor.id,
        resource_id=str(ll.id),
        request=request,
        details={"ref": ll.application_ref},
    )
    db.commit()
    return _serialize_ll(_load_ll(db, ll.id))


def _load_ll(db: Session, ll_id: int) -> LearnerLicenceApplication:
    ll = db.scalar(
        select(LearnerLicenceApplication)
        .options(selectinload(LearnerLicenceApplication.student), selectinload(LearnerLicenceApplication.rto_office))
        .where(LearnerLicenceApplication.id == ll_id)
    )
    if ll is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LL application not found.")
    return ll


def update_ll_application(
    db: Session, ll_id: int, payload: LLApplicationUpdate, actor: User, request: Request | None = None
) -> LLApplicationOut:
    ll = _load_ll(db, ll_id)
    settings = get_settings()

    if payload.status is not None and payload.status != ll.status:
        if payload.status not in LL_TRANSITIONS.get(ll.status, set()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid LL status transition from '{ll.status.value}' to '{payload.status.value}'.",
            )
        ll.status = payload.status

    if payload.rto_office_id is not None:
        ll.rto_office_id = payload.rto_office_id
    if payload.submission_date is not None:
        ll.submission_date = payload.submission_date
    if payload.ll_number is not None:
        ll_norm = payload.ll_number.strip().upper()
        dup = db.scalar(
            select(LearnerLicenceApplication.id).where(
                LearnerLicenceApplication.ll_number == ll_norm, LearnerLicenceApplication.id != ll.id
            )
        )
        if dup is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="LL number already recorded.")
        ll.ll_number = ll_norm
    if payload.issue_date is not None:
        ll.issue_date = payload.issue_date
    if payload.expiry_date is not None:
        ll.expiry_date = payload.expiry_date
    if payload.notes is not None:
        ll.notes = payload.notes.strip() if payload.notes else None

    if ll.status == LLStatus.ISSUED:
        if not ll.ll_number or not ll.issue_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Official ll_number and issue_date are required to mark an LL as issued.",
            )
        ll.earliest_dl_test_date = ll.issue_date + timedelta(days=settings.LL_MIN_WAIT_DAYS)
        if ll.expiry_date is None:
            ll.expiry_date = _add_months(ll.issue_date, settings.LL_VALIDITY_MONTHS)
        elif ll.expiry_date <= ll.issue_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="LL expiry_date must be after issue_date."
            )

    if payload.status is not None:
        get_notification_provider().send(
            db,
            event_type="rto.ll_status_changed",
            subject=f"LL Application {ll.application_ref} Updated",
            message=f"Learner's Licence status is now {ll.status.value}.",
            recipient_user_id=ll.student.user_id if ll.student else None,
            recipient_email=ll.student.email if ll.student else None,
        )

    record_audit(
        db,
        action="rto.ll_updated",
        resource_type="learner_licence",
        actor_user_id=actor.id,
        resource_id=str(ll.id),
        request=request,
        details={"status": ll.status.value},
    )
    db.commit()
    return _serialize_ll(_load_ll(db, ll.id))


# --- Permanent Driving Licence Applications ---
def create_dl_application(
    db: Session, payload: DLApplicationCreate, actor: User, request: Request | None = None
) -> DLApplicationOut:
    student = db.get(Student, payload.student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    ll = db.get(LearnerLicenceApplication, payload.ll_application_id)
    if ll is None or ll.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Valid LL application for this student not found."
        )
    if ll.status != LLStatus.ISSUED or not ll.ll_number or not ll.issue_date or not ll.expiry_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Permanent DL application requires an issued, valid Learner's Licence.",
        )
    if ll.expiry_date < datetime.now(timezone.utc).date():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Linked Learner's Licence has expired."
        )

    dl = DrivingLicenceApplication(
        application_ref=_gen_ref(db, DrivingLicenceApplication, DrivingLicenceApplication.application_ref, "DL"),
        student_id=student.id,
        ll_application_id=ll.id,
        rto_office_id=payload.rto_office_id or ll.rto_office_id,
        vehicle_categories=[v.value for v in payload.vehicle_categories],
        status=DLStatus.DRAFT,
        notes=payload.notes.strip() if payload.notes else None,
        created_by_user_id=actor.id,
    )
    db.add(dl)
    db.flush()
    record_audit(
        db,
        action="rto.dl_created",
        resource_type="driving_licence",
        actor_user_id=actor.id,
        resource_id=str(dl.id),
        request=request,
        details={"ref": dl.application_ref},
    )
    db.commit()
    return _serialize_dl(_load_dl(db, dl.id))


def _load_dl(db: Session, dl_id: int) -> DrivingLicenceApplication:
    dl = db.scalar(
        select(DrivingLicenceApplication)
        .options(
            selectinload(DrivingLicenceApplication.student),
            selectinload(DrivingLicenceApplication.ll_application),
            selectinload(DrivingLicenceApplication.rto_office),
        )
        .where(DrivingLicenceApplication.id == dl_id)
    )
    if dl is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DL application not found.")
    return dl


def update_dl_application(
    db: Session, dl_id: int, payload: DLApplicationUpdate, actor: User, request: Request | None = None
) -> DLApplicationOut:
    dl = _load_dl(db, dl_id)

    if payload.status is not None and payload.status != dl.status:
        if payload.status not in DL_TRANSITIONS.get(dl.status, set()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid DL status transition from '{dl.status.value}' to '{payload.status.value}'.",
            )
        dl.status = payload.status

    if payload.rto_office_id is not None:
        dl.rto_office_id = payload.rto_office_id
    if payload.submission_date is not None:
        dl.submission_date = payload.submission_date
    if payload.dl_number is not None:
        dl_norm = payload.dl_number.strip().upper()
        dup = db.scalar(
            select(DrivingLicenceApplication.id).where(
                DrivingLicenceApplication.dl_number == dl_norm, DrivingLicenceApplication.id != dl.id
            )
        )
        if dup is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="DL number already recorded.")
        dl.dl_number = dl_norm
    if payload.issue_date is not None:
        dl.issue_date = payload.issue_date
    if payload.expiry_date is not None:
        dl.expiry_date = payload.expiry_date
    if payload.notes is not None:
        dl.notes = payload.notes.strip() if payload.notes else None

    if dl.status == DLStatus.ISSUED and (not dl.dl_number or not dl.issue_date):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Official dl_number and issue_date are required to mark a DL as issued.",
        )

    record_audit(
        db,
        action="rto.dl_updated",
        resource_type="driving_licence",
        actor_user_id=actor.id,
        resource_id=str(dl.id),
        request=request,
        details={"status": dl.status.value},
    )
    db.commit()
    return _serialize_dl(_load_dl(db, dl.id))


# --- RTO Test Scheduling & Retests ---
def _validate_ll_for_test(ll: LearnerLicenceApplication, test_date: date) -> None:
    if ll.status != LLStatus.ISSUED or not ll.issue_date or not ll.expiry_date or not ll.earliest_dl_test_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An issued Learner's Licence is required before scheduling an RTO test.",
        )
    if test_date < ll.earliest_dl_test_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"RTO test cannot be booked before {ll.earliest_dl_test_date} (minimum waiting period).",
        )
    if test_date > ll.expiry_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"RTO test date {test_date} exceeds Learner's Licence expiry ({ll.expiry_date}).",
        )


def schedule_rto_test(
    db: Session, payload: RTOTestCreate, actor: User, request: Request | None = None
) -> RTOTestOut:
    student = db.get(Student, payload.student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    ll = db.get(LearnerLicenceApplication, payload.ll_application_id)
    if ll is None or ll.student_id != student.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="LL application not found for student.")
    _validate_ll_for_test(ll, payload.test_date)

    office = db.get(RTOOffice, payload.rto_office_id)
    if office is None or not office.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Active RTO office not found.")

    if payload.assigned_vehicle_id is not None:
        veh = db.get(Vehicle, payload.assigned_vehicle_id)
        if veh is None or veh.category != payload.vehicle_category:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid assigned vehicle.")

    prior_attempts = (
        db.scalar(
            select(func.count(RTOTest.id)).where(
                RTOTest.student_id == student.id, RTOTest.vehicle_category == payload.vehicle_category
            )
        )
        or 0
    )

    test = RTOTest(
        booking_ref=_gen_ref(db, RTOTest, RTOTest.booking_ref, "RTO"),
        student_id=student.id,
        ll_application_id=ll.id,
        dl_application_id=payload.dl_application_id,
        rto_office_id=office.id,
        test_type=payload.test_type,
        vehicle_category=payload.vehicle_category,
        assigned_vehicle_id=payload.assigned_vehicle_id,
        test_date=payload.test_date,
        test_time=payload.test_time,
        attempt_number=prior_attempts + 1,
        outcome=RTOTestOutcome.PENDING,
        preparation_notes=payload.preparation_notes.strip() if payload.preparation_notes else None,
        created_by_user_id=actor.id,
    )
    db.add(test)
    db.flush()
    get_notification_provider().send(
        db,
        event_type="rto.test_scheduled",
        subject=f"RTO Test Scheduled ({test.booking_ref})",
        message=f"RTO test scheduled on {test.test_date} at {office.name}.",
        recipient_user_id=student.user_id,
        recipient_email=student.email,
    )
    record_audit(
        db,
        action="rto.test_scheduled",
        resource_type="rto_test",
        actor_user_id=actor.id,
        resource_id=str(test.id),
        request=request,
        details={"booking_ref": test.booking_ref, "test_date": test.test_date.isoformat()},
    )
    db.commit()
    return _serialize_test(_load_test(db, test.id))


def _load_test(db: Session, test_id: int) -> RTOTest:
    t = db.scalar(
        select(RTOTest)
        .options(selectinload(RTOTest.student), selectinload(RTOTest.rto_office))
        .where(RTOTest.id == test_id)
    )
    if t is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RTO test not found.")
    return t


def _instructor_assigned_student_ids(db: Session, actor: User) -> set[int]:
    instructor = db.scalar(
        select(Instructor).where(
            or_(Instructor.user_id == actor.id, Instructor.email == actor.email)
        )
    )
    if instructor is None:
        return set()
    return set(
        db.scalars(
            select(StudentInstructorAssignment.student_id).where(
                StudentInstructorAssignment.instructor_id == instructor.id,
                StudentInstructorAssignment.is_active.is_(True),
            )
        ).all()
    )


def update_rto_test_outcome(
    db: Session, test_id: int, payload: RTOTestOutcomeUpdate, actor: User, request: Request | None = None
) -> RTOTestOut:
    t = _load_test(db, test_id)
    if actor.role == UserRole.INSTRUCTOR:
        if t.student_id not in _instructor_assigned_student_ids(db, actor):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Instructors can only update RTO test outcomes for assigned students.",
            )
    t.outcome = payload.outcome
    if payload.instructor_notes is not None:
        t.instructor_notes = payload.instructor_notes.strip() if payload.instructor_notes else None

    if payload.outcome == RTOTestOutcome.FAILED:
        get_notification_provider().send(
            db,
            event_type="rto.retest_reminder",
            subject=f"RTO Retest Required ({t.booking_ref})",
            message="Your recent RTO test was marked failed. Please coordinate with the office to schedule a retest.",
            recipient_user_id=t.student.user_id if t.student else None,
            recipient_email=t.student.email if t.student else None,
        )

    record_audit(
        db,
        action="rto.test_outcome_updated",
        resource_type="rto_test",
        actor_user_id=actor.id,
        resource_id=str(t.id),
        request=request,
        details={"outcome": t.outcome.value},
    )
    db.commit()
    return _serialize_test(_load_test(db, t.id))


def schedule_retest(
    db: Session, test_id: int, payload: RTORetestCreate, actor: User, request: Request | None = None
) -> RTOTestOut:
    prev = _load_test(db, test_id)
    if prev.outcome not in (RTOTestOutcome.FAILED, RTOTestOutcome.CANCELLED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Retest can only be scheduled after a failed or cancelled test.",
        )

    ll = db.get(LearnerLicenceApplication, prev.ll_application_id)
    if ll is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked LL not found.")
    _validate_ll_for_test(ll, payload.test_date)

    retest = RTOTest(
        booking_ref=_gen_ref(db, RTOTest, RTOTest.booking_ref, "RTO"),
        student_id=prev.student_id,
        ll_application_id=prev.ll_application_id,
        dl_application_id=prev.dl_application_id,
        rto_office_id=payload.rto_office_id or prev.rto_office_id,
        test_type=prev.test_type,
        vehicle_category=prev.vehicle_category,
        assigned_vehicle_id=payload.assigned_vehicle_id or prev.assigned_vehicle_id,
        test_date=payload.test_date,
        test_time=payload.test_time,
        attempt_number=prev.attempt_number + 1,
        rescheduled_from_test_id=prev.id,
        outcome=RTOTestOutcome.PENDING,
        preparation_notes=payload.preparation_notes.strip() if payload.preparation_notes else None,
        created_by_user_id=actor.id,
    )
    db.add(retest)
    db.flush()
    record_audit(
        db,
        action="rto.retest_scheduled",
        resource_type="rto_test",
        actor_user_id=actor.id,
        resource_id=str(retest.id),
        request=request,
        details={"attempt": retest.attempt_number, "previous_test_id": prev.id},
    )
    db.commit()
    return _serialize_test(_load_test(db, retest.id))


# --- Licence Documents ---
async def upload_licence_document(
    db: Session,
    *,
    student_id: int,
    doc_type: str,
    ll_application_id: int | None,
    dl_application_id: int | None,
    expiry_date: date | None,
    file: UploadFile,
    actor: User,
    request: Request | None = None,
) -> LicenceDocument:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    if actor.role == UserRole.STUDENT and student.user_id != actor.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    saved = await save_validated_document(file, subdir=f"licence_student_{student.id}")
    doc = LicenceDocument(
        student_id=student.id,
        ll_application_id=ll_application_id,
        dl_application_id=dl_application_id,
        doc_type=doc_type.strip()[:50],
        original_filename=saved.original_filename,
        stored_filename=saved.stored_rel,
        content_type=saved.content_type,
        file_size_bytes=saved.size_bytes,
        expiry_date=expiry_date,
        status=DocumentStatus.PENDING,
        uploaded_by_user_id=actor.id,
    )
    try:
        db.add(doc)
        db.flush()
        record_audit(
            db,
            action="rto.document_uploaded",
            resource_type="licence_document",
            actor_user_id=actor.id,
            resource_id=str(doc.id),
            request=request,
        )
        db.commit()
    except Exception:
        db.rollback()
        cleanup_upload_file(saved.target_path)
        raise
    db.refresh(doc)
    return doc


def get_licence_document_download(
    db: Session, doc_id: int, actor: User
) -> tuple[LicenceDocument, Path]:
    doc = db.get(LicenceDocument, doc_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    student = db.get(Student, doc.student_id)
    if actor.role == UserRole.STUDENT and (student is None or student.user_id != actor.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if actor.role == UserRole.INSTRUCTOR:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Instructors cannot download licence documents.")

    return doc, resolve_safe_upload_path(doc.stored_filename)


def verify_licence_document(
    db: Session, doc_id: int, payload: LicenceDocumentVerify, actor: User, request: Request | None = None
) -> LicenceDocument:
    doc = db.get(LicenceDocument, doc_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    doc.status = payload.status
    doc.rejection_reason = (
        payload.rejection_reason.strip()
        if payload.rejection_reason and payload.status == DocumentStatus.REJECTED
        else None
    )
    doc.verified_by_user_id = actor.id
    doc.verified_at = datetime.now(timezone.utc)
    record_audit(
        db,
        action="rto.document_verified",
        resource_type="licence_document",
        actor_user_id=actor.id,
        resource_id=str(doc.id),
        request=request,
        details={"status": doc.status.value},
    )
    db.commit()
    db.refresh(doc)
    return doc


# --- Government Fee Integration (via Phase 6 Finance) ---
def create_govt_fee_invoice(
    db: Session, payload: GovtFeeInvoiceCreate, actor: User, request: Request | None = None
):
    inv = create_invoice(
        db,
        InvoiceCreate(
            student_id=payload.student_id,
            items=[
                InvoiceItemCreate(
                    item_type=InvoiceItemType.GOVT_FEE,
                    description=f"[{payload.fee_category.upper()}] {payload.description}",
                    quantity=1,
                    unit_price=payload.amount,
                    tax_rate_percent=Decimal("0.00"),
                )
            ],
            notes=payload.reference_notes,
        ),
        actor=actor,
        request=request,
        auto_commit=False,
    )
    if payload.ll_application_id:
        ll = db.get(LearnerLicenceApplication, payload.ll_application_id)
        if ll:
            ll.govt_fee_invoice_id = inv.id
    if payload.dl_application_id:
        dl = db.get(DrivingLicenceApplication, payload.dl_application_id)
        if dl:
            dl.govt_fee_invoice_id = inv.id
    if payload.rto_test_id:
        t = db.get(RTOTest, payload.rto_test_id)
        if t:
            t.govt_fee_invoice_id = inv.id

    db.commit()
    return inv


# --- Lists & Dashboard ---
def list_ll_applications(db: Session, actor: User, student_id: int | None = None) -> list[LLApplicationOut]:
    stmt = select(LearnerLicenceApplication).options(
        selectinload(LearnerLicenceApplication.student),
        selectinload(LearnerLicenceApplication.rto_office),
    )
    if actor.role == UserRole.STUDENT:
        st = db.scalar(select(Student).where(Student.user_id == actor.id))
        if st is None:
            return []
        stmt = stmt.where(LearnerLicenceApplication.student_id == st.id)
    elif actor.role == UserRole.INSTRUCTOR:
        assigned = _instructor_assigned_student_ids(db, actor)
        if not assigned:
            return []
        stmt = stmt.where(LearnerLicenceApplication.student_id.in_(assigned))
        if student_id is not None:
            stmt = stmt.where(LearnerLicenceApplication.student_id == student_id)
    elif student_id is not None:
        stmt = stmt.where(LearnerLicenceApplication.student_id == student_id)
    rows = list(db.scalars(stmt.order_by(LearnerLicenceApplication.id.desc())).all())
    return [_serialize_ll(r) for r in rows]


def list_dl_applications(db: Session, actor: User, student_id: int | None = None) -> list[DLApplicationOut]:
    stmt = select(DrivingLicenceApplication).options(
        selectinload(DrivingLicenceApplication.student),
        selectinload(DrivingLicenceApplication.ll_application),
        selectinload(DrivingLicenceApplication.rto_office),
    )
    if actor.role == UserRole.STUDENT:
        st = db.scalar(select(Student).where(Student.user_id == actor.id))
        if st is None:
            return []
        stmt = stmt.where(DrivingLicenceApplication.student_id == st.id)
    elif actor.role == UserRole.INSTRUCTOR:
        assigned = _instructor_assigned_student_ids(db, actor)
        if not assigned:
            return []
        stmt = stmt.where(DrivingLicenceApplication.student_id.in_(assigned))
        if student_id is not None:
            stmt = stmt.where(DrivingLicenceApplication.student_id == student_id)
    elif student_id is not None:
        stmt = stmt.where(DrivingLicenceApplication.student_id == student_id)
    rows = list(db.scalars(stmt.order_by(DrivingLicenceApplication.id.desc())).all())
    return [_serialize_dl(r) for r in rows]


def list_rto_tests(db: Session, actor: User, student_id: int | None = None) -> list[RTOTestOut]:
    stmt = select(RTOTest).options(
        selectinload(RTOTest.student),
        selectinload(RTOTest.rto_office),
    )
    if actor.role == UserRole.STUDENT:
        st = db.scalar(select(Student).where(Student.user_id == actor.id))
        if st is None:
            return []
        stmt = stmt.where(RTOTest.student_id == st.id)
    elif actor.role == UserRole.INSTRUCTOR:
        assigned = _instructor_assigned_student_ids(db, actor)
        if not assigned:
            return []
        stmt = stmt.where(RTOTest.student_id.in_(assigned))
        if student_id is not None:
            stmt = stmt.where(RTOTest.student_id == student_id)
    elif student_id is not None:
        stmt = stmt.where(RTOTest.student_id == student_id)
    rows = list(db.scalars(stmt.order_by(RTOTest.test_date.desc(), RTOTest.id.desc())).all())
    return [_serialize_test(r) for r in rows]


def list_licence_documents(db: Session, actor: User, student_id: int | None = None) -> list[LicenceDocument]:
    stmt = select(LicenceDocument)
    if actor.role == UserRole.STUDENT:
        st = db.scalar(select(Student).where(Student.user_id == actor.id))
        if st is None:
            return []
        stmt = stmt.where(LicenceDocument.student_id == st.id)
    elif actor.role == UserRole.INSTRUCTOR:
        return []
    elif student_id is not None:
        stmt = stmt.where(LicenceDocument.student_id == student_id)
    return list(db.scalars(stmt.order_by(LicenceDocument.id.desc())).all())


def get_rto_dashboard(db: Session) -> RTODashboardOut:
    today = datetime.now(timezone.utc).date()
    exp_cutoff = today + timedelta(days=30)

    total_ll = db.scalar(select(func.count(LearnerLicenceApplication.id))) or 0
    pending_ll = (
        db.scalar(
            select(func.count(LearnerLicenceApplication.id)).where(
                LearnerLicenceApplication.status.in_(
                    [LLStatus.DRAFT, LLStatus.DOCUMENTS_PENDING, LLStatus.READY_FOR_SUBMISSION]
                )
            )
        )
        or 0
    )
    submitted_ll = (
        db.scalar(
            select(func.count(LearnerLicenceApplication.id)).where(
                LearnerLicenceApplication.status.in_([LLStatus.SUBMITTED, LLStatus.UNDER_REVIEW, LLStatus.APPROVED])
            )
        )
        or 0
    )
    issued_ll = (
        db.scalar(
            select(func.count(LearnerLicenceApplication.id)).where(
                LearnerLicenceApplication.status == LLStatus.ISSUED
            )
        )
        or 0
    )
    pending_dl = (
        db.scalar(
            select(func.count(DrivingLicenceApplication.id)).where(
                DrivingLicenceApplication.status != DLStatus.ISSUED,
                DrivingLicenceApplication.status != DLStatus.REJECTED,
            )
        )
        or 0
    )
    upcoming_tests = (
        db.scalar(
            select(func.count(RTOTest.id)).where(
                RTOTest.outcome == RTOTestOutcome.PENDING, RTOTest.test_date >= today
            )
        )
        or 0
    )
    failed_tests = (
        db.scalar(select(func.count(RTOTest.id)).where(RTOTest.outcome == RTOTestOutcome.FAILED))
        or 0
    )

    expiring = list(
        db.scalars(
            select(LearnerLicenceApplication)
            .options(
                selectinload(LearnerLicenceApplication.student),
                selectinload(LearnerLicenceApplication.rto_office),
            )
            .where(
                LearnerLicenceApplication.status == LLStatus.ISSUED,
                LearnerLicenceApplication.expiry_date.is_not(None),
                LearnerLicenceApplication.expiry_date <= exp_cutoff,
            )
            .order_by(LearnerLicenceApplication.expiry_date.asc())
        ).all()
    )
    recent_dl = list(
        db.scalars(
            select(DrivingLicenceApplication)
            .options(
                selectinload(DrivingLicenceApplication.student),
                selectinload(DrivingLicenceApplication.ll_application),
                selectinload(DrivingLicenceApplication.rto_office),
            )
            .where(DrivingLicenceApplication.status == DLStatus.ISSUED)
            .order_by(DrivingLicenceApplication.id.desc())
            .limit(5)
        ).all()
    )

    return RTODashboardOut(
        total_ll_applications=total_ll,
        pending_ll_applications=pending_ll,
        submitted_ll_applications=submitted_ll,
        issued_lls=issued_ll,
        pending_dl_applications=pending_dl,
        upcoming_rto_tests=upcoming_tests,
        failed_tests_followup=failed_tests,
        expiring_lls=[_serialize_ll(x) for x in expiring],
        recent_completed_applications=[_serialize_dl(x) for x in recent_dl],
    )
