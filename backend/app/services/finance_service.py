"""Financial services: Decimal invoicing, GST/govt fee separation, payments, refunds, adjustments, and reports."""

from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit
from app.models.booking import Booking, BookingStatus
from app.models.course import Course
from app.models.finance import (
    AdditionalLessonPurchase,
    AdjustmentType,
    FinancialAdjustment,
    Invoice,
    InvoiceItem,
    InvoiceItemType,
    InvoiceStatus,
    Payment,
    PaymentStatus,
    Refund,
)
from app.models.student import Enrollment, EnrollmentStatus, Student
from app.models.user import User, UserRole
from app.schemas.finance import (
    AdditionalLessonPurchaseCreate,
    AdjustmentCreate,
    FinanceDashboardOut,
    InvoiceCreate,
    InvoiceOut,
    PaymentCreate,
    RefundCreate,
)

TWO_PLACES = Decimal("0.01")


def _q(val: Decimal) -> Decimal:
    return val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _generate_seq_code(db: Session, model_cls, column, prefix: str) -> str:
    year = datetime.now(timezone.utc).year
    full_prefix = f"{prefix}-{year}-"
    count = db.scalar(select(func.count(model_cls.id)).where(column.like(f"{full_prefix}%"))) or 0
    seq = count + 1
    while True:
        candidate = f"{full_prefix}{seq:05d}"
        if db.scalar(select(model_cls.id).where(column == candidate)) is None:
            return candidate
        seq += 1


def _serialize_invoice(inv: Invoice) -> InvoiceOut:
    return InvoiceOut(
        id=inv.id,
        invoice_number=inv.invoice_number,
        student_id=inv.student_id,
        student_name=inv.student.full_name if inv.student else None,
        student_code=inv.student.student_code if inv.student else None,
        enrollment_id=inv.enrollment_id,
        invoice_date=inv.invoice_date,
        due_date=inv.due_date,
        status=inv.status,
        subtotal_tuition=inv.subtotal_tuition,
        gst_total=inv.gst_total,
        govt_fee_total=inv.govt_fee_total,
        discount_total=inv.discount_total,
        adjustment_total=inv.adjustment_total,
        total_amount=inv.total_amount,
        amount_paid=inv.amount_paid,
        balance_due=inv.balance_due,
        notes=inv.notes,
        items=list(inv.items),
        payments=list(inv.payments),
        adjustments=list(inv.adjustments),
        created_at=inv.created_at,
    )


def _recalculate_invoice_balances(inv: Invoice) -> None:
    inv.balance_due = max(_q(Decimal(inv.total_amount) - Decimal(inv.amount_paid)), Decimal("0.00"))
    if inv.status == InvoiceStatus.CANCELLED:
        return
    if inv.status == InvoiceStatus.DRAFT:
        return
    if inv.balance_due == Decimal("0.00") and Decimal(inv.total_amount) > Decimal("0.00"):
        inv.status = InvoiceStatus.PAID
    elif Decimal(inv.amount_paid) > Decimal("0.00"):
        inv.status = InvoiceStatus.PARTIALLY_PAID
    else:
        inv.status = InvoiceStatus.ISSUED


def _sync_enrollment_paid(db: Session, enrollment_id: int | None) -> None:
    if enrollment_id is None:
        return
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None:
        return
    total_paid = db.scalar(
        select(func.coalesce(func.sum(Invoice.amount_paid), Decimal("0.00"))).where(
            Invoice.enrollment_id == enrollment_id,
            Invoice.status != InvoiceStatus.CANCELLED,
        )
    ) or Decimal("0.00")
    enrollment.amount_paid_inr = int(_q(Decimal(total_paid)))


def create_invoice(
    db: Session,
    payload: InvoiceCreate,
    actor: User,
    request: Request | None = None,
    *,
    auto_commit: bool = True,
) -> InvoiceOut:
    student = db.get(Student, payload.student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    if payload.enrollment_id is not None:
        enrollment = db.get(Enrollment, payload.enrollment_id)
        if enrollment is None or enrollment.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Enrollment does not belong to this student.",
            )

    inv_date = payload.invoice_date or datetime.now(timezone.utc).date()
    if payload.due_date and payload.due_date < inv_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Due date cannot be before invoice date."
        )

    subtotal_tuition = Decimal("0.00")
    gst_total = Decimal("0.00")
    govt_fee_total = Decimal("0.00")
    discount_total = Decimal("0.00")
    built_items: list[InvoiceItem] = []

    for item in payload.items:
        line_base = _q(Decimal(item.unit_price) * Decimal(item.quantity))
        if item.item_type == InvoiceItemType.GOVT_FEE:
            # Government/RTO fees are never subject to GST and stay strictly separated
            tax_rate = Decimal("0.00")
            tax_amt = Decimal("0.00")
            line_total = line_base
            govt_fee_total += line_base
        elif item.item_type == InvoiceItemType.DISCOUNT:
            tax_rate = Decimal("0.00")
            tax_amt = Decimal("0.00")
            line_total = -line_base
            discount_total += line_base
        else:
            tax_rate = _q(Decimal(item.tax_rate_percent))
            tax_amt = _q(line_base * tax_rate / Decimal("100"))
            line_total = _q(line_base + tax_amt)
            subtotal_tuition += line_base
            gst_total += tax_amt

        built_items.append(
            InvoiceItem(
                item_type=item.item_type,
                description=item.description.strip(),
                quantity=item.quantity,
                unit_price=_q(Decimal(item.unit_price)),
                tax_rate_percent=tax_rate,
                tax_amount=tax_amt,
                line_total=line_total,
            )
        )

    total_amount = max(
        _q(subtotal_tuition + gst_total + govt_fee_total - discount_total), Decimal("0.00")
    )

    invoice = Invoice(
        invoice_number=_generate_seq_code(db, Invoice, Invoice.invoice_number, "INV"),
        student_id=student.id,
        enrollment_id=payload.enrollment_id,
        invoice_date=inv_date,
        due_date=payload.due_date,
        status=InvoiceStatus.ISSUED if payload.issue_immediately else InvoiceStatus.DRAFT,
        subtotal_tuition=_q(subtotal_tuition),
        gst_total=_q(gst_total),
        govt_fee_total=_q(govt_fee_total),
        discount_total=_q(discount_total),
        adjustment_total=Decimal("0.00"),
        total_amount=total_amount,
        amount_paid=Decimal("0.00"),
        balance_due=total_amount,
        notes=payload.notes.strip() if payload.notes else None,
        created_by_user_id=actor.id,
        items=built_items,
    )
    db.add(invoice)
    db.flush()
    record_audit(
        db,
        action="finance.invoice_created",
        resource_type="invoice",
        actor_user_id=actor.id,
        resource_id=str(invoice.id),
        request=request,
        details={"invoice_number": invoice.invoice_number, "total_amount": str(total_amount)},
    )
    if auto_commit:
        db.commit()
    return get_invoice(db, invoice.id, actor=actor)


def _load_invoice(db: Session, invoice_id: int) -> Invoice:
    inv = db.scalar(
        select(Invoice)
        .options(
            selectinload(Invoice.student),
            selectinload(Invoice.items),
            selectinload(Invoice.payments),
            selectinload(Invoice.adjustments),
        )
        .where(Invoice.id == invoice_id)
    )
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
    return inv


def get_invoice(db: Session, invoice_id: int, actor: User) -> InvoiceOut:
    inv = _load_invoice(db, invoice_id)
    if actor.role == UserRole.STUDENT:
        if not inv.student or inv.student.user_id != actor.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this invoice.",
            )
    elif actor.role == UserRole.INSTRUCTOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Instructors cannot access student financial invoices.",
        )
    return _serialize_invoice(inv)


def list_invoices(
    db: Session,
    actor: User,
    *,
    student_id: int | None = None,
    status_filter: InvoiceStatus | None = None,
) -> list[InvoiceOut]:
    stmt = select(Invoice).options(
        selectinload(Invoice.student),
        selectinload(Invoice.items),
        selectinload(Invoice.payments),
        selectinload(Invoice.adjustments),
    )
    if actor.role == UserRole.STUDENT:
        st = db.scalar(select(Student).where(Student.user_id == actor.id))
        if st is None:
            return []
        stmt = stmt.where(Invoice.student_id == st.id)
    elif actor.role == UserRole.INSTRUCTOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Instructors cannot access financial records.",
        )
    elif student_id is not None:
        stmt = stmt.where(Invoice.student_id == student_id)

    if status_filter is not None:
        stmt = stmt.where(Invoice.status == status_filter)

    rows = list(stmt.order_by(Invoice.id.desc()).all() if False else db.scalars(stmt.order_by(Invoice.id.desc())).all())
    return [_serialize_invoice(r) for r in rows]


def issue_draft_invoice(db: Session, invoice_id: int, actor: User, request: Request | None = None) -> InvoiceOut:
    inv = _load_invoice(db, invoice_id)
    if inv.status != InvoiceStatus.DRAFT:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft invoices can be issued.")
    inv.status = InvoiceStatus.ISSUED
    _recalculate_invoice_balances(inv)
    record_audit(
        db,
        action="finance.invoice_issued",
        resource_type="invoice",
        actor_user_id=actor.id,
        resource_id=str(inv.id),
        request=request,
    )
    db.commit()
    return _serialize_invoice(_load_invoice(db, inv.id))


def record_payment(
    db: Session, payload: PaymentCreate, actor: User, request: Request | None = None
) -> Payment:
    inv = _load_invoice(db, payload.invoice_id)
    if inv.status in (InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot record payment for a '{inv.status.value}' invoice.",
        )

    amt = _q(Decimal(payload.amount))
    if amt > Decimal(inv.balance_due):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payment amount ({amt}) exceeds invoice balance due ({inv.balance_due}).",
        )

    ref_norm = payload.reference_number.strip() if payload.reference_number else None
    if ref_norm:
        dup = db.scalar(select(Payment.id).where(Payment.reference_number == ref_norm))
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate payment reference number.",
            )

    pay_date = payload.payment_date or datetime.now(timezone.utc).date()
    payment = Payment(
        receipt_number=_generate_seq_code(db, Payment, Payment.receipt_number, "RCPT"),
        invoice_id=inv.id,
        student_id=inv.student_id,
        amount=amt,
        payment_method=payload.payment_method,
        status=PaymentStatus.SUCCESSFUL,
        reference_number=ref_norm,
        payment_date=pay_date,
        notes=payload.notes.strip() if payload.notes else None,
        recorded_by_user_id=actor.id,
    )
    db.add(payment)

    inv.amount_paid = _q(Decimal(inv.amount_paid) + amt)
    _recalculate_invoice_balances(inv)
    _sync_enrollment_paid(db, inv.enrollment_id)

    db.flush()
    record_audit(
        db,
        action="finance.payment_recorded",
        resource_type="payment",
        actor_user_id=actor.id,
        resource_id=str(payment.id),
        request=request,
        details={"receipt": payment.receipt_number, "amount": str(amt)},
    )
    db.commit()
    db.refresh(payment)
    return payment


def create_refund(
    db: Session, payload: RefundCreate, actor: User, request: Request | None = None
) -> Refund:
    payment = db.get(Payment, payload.payment_id)
    if payment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
    if payment.status != PaymentStatus.SUCCESSFUL:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Only successful payments can be refunded."
        )

    prior_refunded = db.scalar(
        select(func.coalesce(func.sum(Refund.amount), Decimal("0.00"))).where(
            Refund.payment_id == payment.id
        )
    ) or Decimal("0.00")
    remaining_refundable = _q(Decimal(payment.amount) - Decimal(prior_refunded))
    amt = _q(Decimal(payload.amount))
    if amt > remaining_refundable:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Refund exceeds remaining refundable amount ({remaining_refundable}).",
        )

    inv = _load_invoice(db, payment.invoice_id)
    refund = Refund(
        refund_number=_generate_seq_code(db, Refund, Refund.refund_number, "RFND"),
        payment_id=payment.id,
        invoice_id=inv.id,
        student_id=payment.student_id,
        amount=amt,
        reason=payload.reason.strip(),
        refund_date=payload.refund_date or datetime.now(timezone.utc).date(),
        processed_by_user_id=actor.id,
    )
    db.add(refund)

    if amt == remaining_refundable:
        payment.status = PaymentStatus.REFUNDED

    inv.amount_paid = max(_q(Decimal(inv.amount_paid) - amt), Decimal("0.00"))
    _recalculate_invoice_balances(inv)
    _sync_enrollment_paid(db, inv.enrollment_id)

    db.flush()
    record_audit(
        db,
        action="finance.refund_processed",
        resource_type="refund",
        actor_user_id=actor.id,
        resource_id=str(refund.id),
        request=request,
        details={"refund_number": refund.refund_number, "amount": str(amt)},
    )
    db.commit()
    db.refresh(refund)
    return refund


def apply_adjustment(
    db: Session, payload: AdjustmentCreate, actor: User, request: Request | None = None
) -> FinancialAdjustment:
    inv = _load_invoice(db, payload.invoice_id)
    if inv.status == InvoiceStatus.CANCELLED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invoice is cancelled.")

    if payload.booking_id is not None:
        bk = db.get(Booking, payload.booking_id)
        if bk is None or bk.student_id != inv.student_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid booking reference.")
        if payload.adjustment_type == AdjustmentType.CANCELLATION_CHARGE and bk.status != BookingStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cancellation charge can only be linked to a cancelled booking.",
            )

    amt = _q(Decimal(payload.amount))
    signed_amt = (
        amt
        if payload.adjustment_type in (AdjustmentType.CANCELLATION_CHARGE, AdjustmentType.OTHER)
        else -amt
    )
    new_total = _q(Decimal(inv.total_amount) + signed_amt)
    if new_total < Decimal("0.00"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Credit adjustment cannot make invoice total negative.",
        )

    adj = FinancialAdjustment(
        invoice_id=inv.id,
        booking_id=payload.booking_id,
        adjustment_type=payload.adjustment_type,
        amount=amt,
        reason=payload.reason.strip(),
        created_by_user_id=actor.id,
    )
    db.add(adj)

    inv.adjustment_total = _q(Decimal(inv.adjustment_total) + signed_amt)
    inv.total_amount = new_total
    _recalculate_invoice_balances(inv)

    db.flush()
    record_audit(
        db,
        action="finance.adjustment_applied",
        resource_type="financial_adjustment",
        actor_user_id=actor.id,
        resource_id=str(adj.id),
        request=request,
        details={"type": adj.adjustment_type.value, "amount": str(amt)},
    )
    db.commit()
    db.refresh(adj)
    return adj


def purchase_additional_lessons(
    db: Session,
    payload: AdditionalLessonPurchaseCreate,
    actor: User,
    request: Request | None = None,
) -> AdditionalLessonPurchase:
    enrollment = db.get(Enrollment, payload.enrollment_id)
    if (
        enrollment is None
        or enrollment.student_id != payload.student_id
        or enrollment.status != EnrollmentStatus.ACTIVE
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Active enrollment not found for this student.",
        )

    total_price = _q(Decimal(payload.price_per_lesson) * Decimal(payload.lessons_count))
    invoice_id = None

    if payload.create_invoice:
        from app.schemas.finance import InvoiceItemCreate

        inv_out = create_invoice(
            db,
            InvoiceCreate(
                student_id=payload.student_id,
                enrollment_id=enrollment.id,
                items=[
                    InvoiceItemCreate(
                        item_type=InvoiceItemType.ADDITIONAL_LESSON,
                        description=f"Additional Driving Lessons ({payload.lessons_count})",
                        quantity=payload.lessons_count,
                        unit_price=_q(Decimal(payload.price_per_lesson)),
                        tax_rate_percent=_q(Decimal(payload.tax_rate_percent)),
                    )
                ],
                notes=payload.notes,
            ),
            actor=actor,
            request=request,
            auto_commit=False,
        )
        invoice_id = inv_out.id

    purchase = AdditionalLessonPurchase(
        student_id=payload.student_id,
        enrollment_id=enrollment.id,
        invoice_id=invoice_id,
        lessons_count=payload.lessons_count,
        price_per_lesson=_q(Decimal(payload.price_per_lesson)),
        total_price=total_price,
        notes=payload.notes.strip() if payload.notes else None,
        purchased_by_user_id=actor.id,
    )
    db.add(purchase)

    enrollment.extra_lessons += payload.lessons_count
    enrollment.total_lessons_allocated += payload.lessons_count

    db.flush()
    record_audit(
        db,
        action="finance.additional_lessons_purchased",
        resource_type="additional_lesson_purchase",
        actor_user_id=actor.id,
        resource_id=str(purchase.id),
        request=request,
        details={"lessons_count": payload.lessons_count, "enrollment_id": enrollment.id},
    )
    db.commit()
    db.refresh(purchase)
    return purchase


def get_finance_dashboard(
    db: Session,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    course_id: int | None = None,
) -> FinanceDashboardOut:
    inv_stmt = (
        select(Invoice)
        .options(selectinload(Invoice.student), selectinload(Invoice.enrollment))
    )
    if date_from:
        inv_stmt = inv_stmt.where(Invoice.invoice_date >= date_from)
    if date_to:
        inv_stmt = inv_stmt.where(Invoice.invoice_date <= date_to)

    invoices = list(db.scalars(inv_stmt).all())
    if course_id is not None:
        invoices = [i for i in invoices if i.enrollment and i.enrollment.course_id == course_id]

    non_cancelled = [i for i in invoices if i.status != InvoiceStatus.CANCELLED]
    inv_ids = {i.id for i in non_cancelled}

    pay_stmt = select(Payment).where(Payment.status.in_([PaymentStatus.SUCCESSFUL, PaymentStatus.REFUNDED]))
    if inv_ids:
        pay_stmt = pay_stmt.where(Payment.invoice_id.in_(inv_ids))
        payments = list(db.scalars(pay_stmt).all())
    else:
        payments = []

    ref_stmt = select(Refund)
    if inv_ids:
        ref_stmt = ref_stmt.where(Refund.invoice_id.in_(inv_ids))
        refunds = list(db.scalars(ref_stmt).all())
    else:
        refunds = []

    gross_collected = sum((Decimal(p.amount) for p in payments), Decimal("0.00"))
    total_refunds = sum((Decimal(r.amount) for r in refunds), Decimal("0.00"))
    net_collected = max(_q(gross_collected - total_refunds), Decimal("0.00"))
    outstanding = sum((Decimal(i.balance_due) for i in non_cancelled), Decimal("0.00"))

    # Course-wise revenue
    courses = {c.id: c.name for c in db.scalars(select(Course)).all()}
    course_rev: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for i in non_cancelled:
        c_name = courses.get(i.enrollment.course_id, "Other") if i.enrollment else "General"
        course_rev[c_name] += Decimal(i.amount_paid)

    # Monthly revenue
    monthly_rev: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for p in payments:
        key = p.payment_date.strftime("%Y-%m")
        monthly_rev[key] += Decimal(p.amount)
    for r in refunds:
        key = r.refund_date.strftime("%Y-%m")
        monthly_rev[key] -= Decimal(r.amount)

    # Payment method summary
    method_totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for p in payments:
        method_totals[p.payment_method.value] += Decimal(p.amount)

    # Student-wise outstanding
    stud_out: dict[int, dict] = {}
    for i in non_cancelled:
        if Decimal(i.balance_due) > Decimal("0.00"):
            entry = stud_out.setdefault(
                i.student_id,
                {
                    "student_id": i.student_id,
                    "student_name": i.student.full_name if i.student else "",
                    "student_code": i.student.student_code if i.student else "",
                    "outstanding": Decimal("0.00"),
                },
            )
            entry["outstanding"] += Decimal(i.balance_due)

    return FinanceDashboardOut(
        total_revenue_collected=_q(net_collected),
        outstanding_receivables=_q(outstanding),
        total_refunds=_q(total_refunds),
        total_invoices=len(non_cancelled),
        paid_invoices=sum(1 for i in non_cancelled if i.status == InvoiceStatus.PAID),
        partially_paid_invoices=sum(
            1 for i in non_cancelled if i.status == InvoiceStatus.PARTIALLY_PAID
        ),
        overdue_invoices=sum(1 for i in non_cancelled if i.status == InvoiceStatus.OVERDUE),
        course_wise_revenue=[
            {"course": k, "revenue": str(_q(v))} for k, v in sorted(course_rev.items())
        ],
        monthly_revenue=[
            {"month": k, "revenue": str(_q(v))} for k, v in sorted(monthly_rev.items())
        ],
        payment_method_summary=[
            {"method": k, "amount": str(_q(v))} for k, v in sorted(method_totals.items())
        ],
        student_outstanding=[
            {
                "student_id": v["student_id"],
                "student_name": v["student_name"],
                "student_code": v["student_code"],
                "outstanding": str(_q(v["outstanding"])),
            }
            for v in stud_out.values()
        ],
    )
