"""Financial management REST endpoints: invoices, payments, refunds, adjustments, and reports."""

from datetime import date

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.finance import (
    AdditionalLessonPurchase,
    FinancialAdjustment,
    InvoiceStatus,
    Payment,
    Refund,
)
from app.models.user import User, UserRole
from app.schemas.finance import (
    AdditionalLessonPurchaseCreate,
    AdditionalLessonPurchaseOut,
    AdjustmentCreate,
    AdjustmentOut,
    FinanceDashboardOut,
    InvoiceCreate,
    InvoiceOut,
    PaymentCreate,
    PaymentOut,
    RefundCreate,
    RefundOut,
)
from app.services.finance_service import (
    apply_adjustment,
    create_invoice,
    create_refund,
    get_finance_dashboard,
    get_invoice,
    issue_draft_invoice,
    list_invoices,
    purchase_additional_lessons,
    record_payment,
)

router = APIRouter(prefix="/finance", tags=["Finance & Payments"])


@router.get("/dashboard", response_model=FinanceDashboardOut)
def finance_dashboard(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    course_id: int | None = Query(default=None),
    _actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> FinanceDashboardOut:
    """Authoritative admin finance dashboard with optional date and course filters."""
    return get_finance_dashboard(db, date_from=date_from, date_to=date_to, course_id=course_id)


@router.get("/invoices", response_model=list[InvoiceOut])
def get_invoices(
    student_id: int | None = Query(default=None),
    status_filter: InvoiceStatus | None = Query(default=None, alias="status"),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InvoiceOut]:
    """List invoices (Admin: all/filtered, Student: own only, Instructor: 403)."""
    return list_invoices(db, actor, student_id=student_id, status_filter=status_filter)


@router.post("/invoices", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_new_invoice(
    payload: InvoiceCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InvoiceOut:
    """Create an itemized invoice with separated tuition, GST, and government fees (Admin only)."""
    return create_invoice(db, payload, actor=actor, request=request)


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice_detail(
    invoice_id: int,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvoiceOut:
    """Retrieve itemized invoice & payment receipt history (Admin or owning Student)."""
    return get_invoice(db, invoice_id, actor=actor)


@router.get("/invoices/{invoice_id}/gst-summary")
def get_gst_invoice_summary(
    invoice_id: int,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return configurable GST tax invoice breakdown (CGST/SGST or IGST) for printing/PDF."""
    from decimal import Decimal, ROUND_HALF_UP
    from app.core.config import get_settings
    from app.models.student import Student

    inv = get_invoice(db, invoice_id, actor=actor)
    student = db.get(Student, inv.student_id)
    settings = get_settings()

    gst_total = Decimal(inv.gst_total)
    if settings.GST_SUPPLY_MODE.lower() == "interstate":
        cgst = Decimal("0.00")
        sgst = Decimal("0.00")
        igst = gst_total
    else:
        cgst = (gst_total / Decimal("2")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        sgst = gst_total - cgst
        igst = Decimal("0.00")

    return {
        "invoice": inv.model_dump(),
        "school": {
            "legal_name": settings.SCHOOL_LEGAL_NAME,
            "address": settings.SCHOOL_ADDRESS or None,
            "gstin": settings.SCHOOL_GSTIN or None,
            "supply_mode": settings.GST_SUPPLY_MODE,
        },
        "student_billing": {
            "student_code": student.student_code if student else "",
            "full_name": student.full_name if student else "",
            "email": student.email if student else "",
            "phone": student.phone if student else "",
            "address": student.address if student else None,
        },
        "tax_breakdown": {
            "taxable_amount": str(inv.subtotal_tuition),
            "cgst_amount": str(cgst),
            "sgst_amount": str(sgst),
            "igst_amount": str(igst),
            "gst_total": str(gst_total),
            "govt_fee_total": str(inv.govt_fee_total),
            "discount_total": str(inv.discount_total),
            "adjustment_total": str(inv.adjustment_total),
            "grand_total": str(inv.total_amount),
            "amount_paid": str(inv.amount_paid),
            "balance_due": str(inv.balance_due),
        },
    }


@router.post("/invoices/{invoice_id}/issue", response_model=InvoiceOut)
def issue_invoice(
    invoice_id: int,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InvoiceOut:
    """Issue a draft invoice (Admin only)."""
    return issue_draft_invoice(db, invoice_id, actor=actor, request=request)


@router.post("/payments", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def add_payment(
    payload: PaymentCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Payment:
    """Record a partial or full payment against an invoice (Admin only)."""
    return record_payment(db, payload, actor=actor, request=request)


@router.post("/refunds", response_model=RefundOut, status_code=status.HTTP_201_CREATED)
def add_refund(
    payload: RefundCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Refund:
    """Process an explicit refund against a successful payment (Admin only)."""
    return create_refund(db, payload, actor=actor, request=request)


@router.post("/adjustments", response_model=AdjustmentOut, status_code=status.HTTP_201_CREATED)
def add_adjustment(
    payload: AdjustmentCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> FinancialAdjustment:
    """Apply a cancellation charge, credit note, or fee waiver to an invoice (Admin only)."""
    return apply_adjustment(db, payload, actor=actor, request=request)


@router.post(
    "/additional-lessons",
    response_model=AdditionalLessonPurchaseOut,
    status_code=status.HTTP_201_CREATED,
)
def buy_additional_lessons(
    payload: AdditionalLessonPurchaseCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdditionalLessonPurchase:
    """Allocate additional lessons to an active enrollment and optionally generate an invoice (Admin only)."""
    return purchase_additional_lessons(db, payload, actor=actor, request=request)
