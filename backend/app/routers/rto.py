"""Driving Licence & RTO Management REST endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.rto import LicenceDocument, RTOOffice
from app.models.user import User, UserRole
from app.schemas.finance import InvoiceOut
from app.schemas.rto import (
    DLApplicationCreate,
    DLApplicationOut,
    DLApplicationUpdate,
    GovtFeeInvoiceCreate,
    LLApplicationCreate,
    LLApplicationOut,
    LLApplicationUpdate,
    LicenceDocumentOut,
    LicenceDocumentVerify,
    RTODashboardOut,
    RTOOfficeCreate,
    RTOOfficeOut,
    RTOOfficeUpdate,
    RTORetestCreate,
    RTOTestCreate,
    RTOTestOut,
    RTOTestOutcomeUpdate,
)
from app.services.rto_service import (
    create_dl_application,
    create_govt_fee_invoice,
    create_ll_application,
    create_rto_office,
    get_licence_document_download,
    get_rto_dashboard,
    list_dl_applications,
    list_licence_documents,
    list_ll_applications,
    list_rto_offices,
    list_rto_tests,
    schedule_retest,
    schedule_rto_test,
    update_dl_application,
    update_ll_application,
    update_rto_office,
    update_rto_test_outcome,
    upload_licence_document,
    verify_licence_document,
)

router = APIRouter(prefix="/rto", tags=["Licence & RTO Management"])


@router.get("/dashboard", response_model=RTODashboardOut)
def rto_dashboard(
    _actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> RTODashboardOut:
    """Admin application tracking & RTO dashboard."""
    return get_rto_dashboard(db)


@router.get("/expiries")
def list_licence_expiries(
    within_days: int = Query(default=30, ge=1, le=365),
    _actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Track LL & DL expiry dates using actual database records (expired, expiring_soon, valid)."""
    from datetime import timedelta
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from app.models.rto import DrivingLicenceApplication, LearnerLicenceApplication

    today = date.today()
    cutoff = today + timedelta(days=within_days)
    items: list[dict] = []

    for ll in db.scalars(
        select(LearnerLicenceApplication)
        .options(selectinload(LearnerLicenceApplication.student))
        .where(LearnerLicenceApplication.expiry_date.is_not(None))
        .order_by(LearnerLicenceApplication.expiry_date.asc())
    ).all():
        exp = ll.expiry_date
        assert exp is not None
        exp_status = "expired" if exp < today else ("expiring_soon" if exp <= cutoff else "valid")
        items.append(
            {
                "id": ll.id,
                "licence_type": "Learner's Licence",
                "application_ref": ll.application_ref,
                "licence_number": ll.ll_number,
                "student_id": ll.student_id,
                "student_code": ll.student.student_code if ll.student else "",
                "student_name": ll.student.full_name if ll.student else "",
                "issue_date": ll.issue_date.isoformat() if ll.issue_date else None,
                "expiry_date": exp.isoformat(),
                "expiry_status": exp_status,
                "days_remaining": (exp - today).days,
                "is_demo": ll.application_ref.startswith("DEMO-"),
            }
        )

    for dl in db.scalars(
        select(DrivingLicenceApplication)
        .options(selectinload(DrivingLicenceApplication.student))
        .where(DrivingLicenceApplication.expiry_date.is_not(None))
        .order_by(DrivingLicenceApplication.expiry_date.asc())
    ).all():
        exp = dl.expiry_date
        assert exp is not None
        exp_status = "expired" if exp < today else ("expiring_soon" if exp <= cutoff else "valid")
        items.append(
            {
                "id": dl.id,
                "licence_type": "Driving Licence",
                "application_ref": dl.application_ref,
                "licence_number": dl.dl_number,
                "student_id": dl.student_id,
                "student_code": dl.student.student_code if dl.student else "",
                "student_name": dl.student.full_name if dl.student else "",
                "issue_date": dl.issue_date.isoformat() if dl.issue_date else None,
                "expiry_date": exp.isoformat(),
                "expiry_status": exp_status,
                "days_remaining": (exp - today).days,
                "is_demo": dl.application_ref.startswith("DEMO-"),
            }
        )

    return {
        "within_days": within_days,
        "expired_count": sum(1 for x in items if x["expiry_status"] == "expired"),
        "expiring_soon_count": sum(1 for x in items if x["expiry_status"] == "expiring_soon"),
        "valid_count": sum(1 for x in items if x["expiry_status"] == "valid"),
        "items": items,
    }


@router.get("/offices", response_model=list[RTOOfficeOut])
def get_offices(
    active_only: bool = Query(default=False),
    _actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RTOOffice]:
    """List RTO offices."""
    return list_rto_offices(db, active_only=active_only)


@router.post("/offices", response_model=RTOOfficeOut, status_code=status.HTTP_201_CREATED)
def add_office(
    payload: RTOOfficeCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> RTOOffice:
    """Add an RTO office to the directory (Admin only)."""
    return create_rto_office(db, payload, actor=actor, request=request)


@router.patch("/offices/{office_id}", response_model=RTOOfficeOut)
def patch_office(
    office_id: int,
    payload: RTOOfficeUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> RTOOffice:
    """Update RTO office details or status (Admin only)."""
    return update_rto_office(db, office_id, payload, actor=actor, request=request)


# --- LL Applications ---
@router.get("/ll", response_model=list[LLApplicationOut])
def get_ll_list(
    student_id: int | None = Query(default=None),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LLApplicationOut]:
    """List LL applications (Admin/Instructor: all/filtered, Student: own only)."""
    return list_ll_applications(db, actor, student_id=student_id)


@router.post("/ll", response_model=LLApplicationOut, status_code=status.HTTP_201_CREATED)
def create_ll(
    payload: LLApplicationCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> LLApplicationOut:
    """Create a Learner's Licence application (Admin only)."""
    return create_ll_application(db, payload, actor=actor, request=request)


@router.patch("/ll/{ll_id}", response_model=LLApplicationOut)
def patch_ll(
    ll_id: int,
    payload: LLApplicationUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> LLApplicationOut:
    """Update LL status, submission date, or record official LL number & issue/expiry dates (Admin only)."""
    return update_ll_application(db, ll_id, payload, actor=actor, request=request)


# --- DL Applications ---
@router.get("/dl", response_model=list[DLApplicationOut])
def get_dl_list(
    student_id: int | None = Query(default=None),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DLApplicationOut]:
    """List DL applications (Admin/Instructor: all/filtered, Student: own only)."""
    return list_dl_applications(db, actor, student_id=student_id)


@router.post("/dl", response_model=DLApplicationOut, status_code=status.HTTP_201_CREATED)
def create_dl(
    payload: DLApplicationCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> DLApplicationOut:
    """Create a Permanent Driving Licence application linked to a valid LL (Admin only)."""
    return create_dl_application(db, payload, actor=actor, request=request)


@router.patch("/dl/{dl_id}", response_model=DLApplicationOut)
def patch_dl(
    dl_id: int,
    payload: DLApplicationUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> DLApplicationOut:
    """Update DL status or record official DL number (Admin only)."""
    return update_dl_application(db, dl_id, payload, actor=actor, request=request)


# --- RTO Tests & Retests ---
@router.get("/tests", response_model=list[RTOTestOut])
def get_tests(
    student_id: int | None = Query(default=None),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RTOTestOut]:
    """List RTO test bookings and results (role-scoped)."""
    return list_rto_tests(db, actor, student_id=student_id)


@router.post("/tests", response_model=RTOTestOut, status_code=status.HTTP_201_CREATED)
def book_rto_test(
    payload: RTOTestCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> RTOTestOut:
    """Schedule an RTO driving test validating 30-day wait and 6-month LL expiry (Admin only)."""
    return schedule_rto_test(db, payload, actor=actor, request=request)


@router.patch("/tests/{test_id}/outcome", response_model=RTOTestOut)
def record_test_outcome(
    test_id: int,
    payload: RTOTestOutcomeUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> RTOTestOut:
    """Record RTO test outcome and instructor notes."""
    return update_rto_test_outcome(db, test_id, payload, actor=actor, request=request)


@router.post("/tests/{test_id}/retest", response_model=RTOTestOut, status_code=status.HTTP_201_CREATED)
def book_retest(
    test_id: int,
    payload: RTORetestCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> RTOTestOut:
    """Schedule a retest after a failed or cancelled test (Admin only)."""
    return schedule_retest(db, test_id, payload, actor=actor, request=request)


# --- Licence Documents ---
@router.get("/documents", response_model=list[LicenceDocumentOut])
def get_documents(
    student_id: int | None = Query(default=None),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LicenceDocument]:
    """List licence documents (Admin: all, Student: own only)."""
    return list_licence_documents(db, actor, student_id=student_id)


@router.post("/documents", response_model=LicenceDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    student_id: int = Form(...),
    doc_type: str = Form(..., min_length=2, max_length=50),
    ll_application_id: int | None = Form(default=None),
    dl_application_id: int | None = Form(default=None),
    expiry_date: date | None = Form(default=None),
    file: UploadFile = File(...),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LicenceDocument:
    """Upload a protected licence document (Admin or owning Student)."""
    if actor.role == UserRole.INSTRUCTOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Instructors cannot upload licence documents.",
        )
    return await upload_licence_document(
        db,
        student_id=student_id,
        doc_type=doc_type,
        ll_application_id=ll_application_id,
        dl_application_id=dl_application_id,
        expiry_date=expiry_date,
        file=file,
        actor=actor,
        request=request,
    )


@router.get("/documents/{doc_id}/download")
def download_document(
    doc_id: int,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Download a protected licence document."""
    doc, path = get_licence_document_download(db, doc_id, actor=actor)
    return FileResponse(path=path, media_type=doc.content_type, filename=doc.original_filename)


@router.patch("/documents/{doc_id}/verify", response_model=LicenceDocumentOut)
def verify_document(
    doc_id: int,
    payload: LicenceDocumentVerify,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> LicenceDocument:
    """Verify or reject a licence document (Admin only)."""
    return verify_licence_document(db, doc_id, payload, actor=actor, request=request)


# --- Government Fee Invoices (via Phase 6 Finance) ---
@router.post("/govt-fees", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def invoice_govt_fee(
    payload: GovtFeeInvoiceCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InvoiceOut:
    """Create a 0%-GST government fee invoice via Phase 6 finance (Admin only)."""
    return create_govt_fee_invoice(db, payload, actor=actor, request=request)
