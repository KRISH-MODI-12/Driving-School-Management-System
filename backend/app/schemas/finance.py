"""Pydantic v2 schemas for Phase 6 Financial Management."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.finance import (
    AdjustmentType,
    InvoiceItemType,
    InvoiceStatus,
    PaymentMethod,
    PaymentStatus,
)


class InvoiceItemCreate(BaseModel):
    item_type: InvoiceItemType
    description: str = Field(min_length=2, max_length=255)
    quantity: int = Field(default=1, ge=1, le=100)
    unit_price: Decimal = Field(gt=Decimal("0.00"), max_digits=12, decimal_places=2)
    tax_rate_percent: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("28.00"))


class InvoiceCreate(BaseModel):
    student_id: int
    enrollment_id: int | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    issue_immediately: bool = True
    items: list[InvoiceItemCreate] = Field(min_length=1)
    notes: str | None = Field(default=None, max_length=1000)


class InvoiceItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_type: InvoiceItemType
    description: str
    quantity: int
    unit_price: Decimal
    tax_rate_percent: Decimal
    tax_amount: Decimal
    line_total: Decimal


class PaymentCreate(BaseModel):
    invoice_id: int
    amount: Decimal = Field(gt=Decimal("0.00"), max_digits=12, decimal_places=2)
    payment_method: PaymentMethod
    reference_number: str | None = Field(default=None, max_length=100)
    payment_date: date | None = None
    notes: str | None = Field(default=None, max_length=500)


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receipt_number: str
    invoice_id: int
    student_id: int
    amount: Decimal
    payment_method: PaymentMethod
    status: PaymentStatus
    reference_number: str | None
    payment_date: date
    notes: str | None
    created_at: datetime


class RefundCreate(BaseModel):
    payment_id: int
    amount: Decimal = Field(gt=Decimal("0.00"), max_digits=12, decimal_places=2)
    reason: str = Field(min_length=3, max_length=255)
    refund_date: date | None = None


class RefundOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    refund_number: str
    payment_id: int
    invoice_id: int
    student_id: int
    amount: Decimal
    reason: str
    refund_date: date
    created_at: datetime


class AdjustmentCreate(BaseModel):
    invoice_id: int
    booking_id: int | None = None
    adjustment_type: AdjustmentType
    amount: Decimal = Field(gt=Decimal("0.00"), max_digits=12, decimal_places=2)
    reason: str = Field(min_length=3, max_length=255)


class AdjustmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_id: int
    booking_id: int | None
    adjustment_type: AdjustmentType
    amount: Decimal
    reason: str
    created_at: datetime


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_number: str
    student_id: int
    student_name: str | None = None
    student_code: str | None = None
    enrollment_id: int | None
    invoice_date: date
    due_date: date | None
    status: InvoiceStatus
    subtotal_tuition: Decimal
    gst_total: Decimal
    govt_fee_total: Decimal
    discount_total: Decimal
    adjustment_total: Decimal
    total_amount: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    notes: str | None
    items: list[InvoiceItemOut] = []
    payments: list[PaymentOut] = []
    adjustments: list[AdjustmentOut] = []
    created_at: datetime


class AdditionalLessonPurchaseCreate(BaseModel):
    student_id: int
    enrollment_id: int
    lessons_count: int = Field(ge=1, le=50)
    price_per_lesson: Decimal = Field(gt=Decimal("0.00"), max_digits=10, decimal_places=2)
    tax_rate_percent: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("28.00"))
    create_invoice: bool = True
    notes: str | None = Field(default=None, max_length=255)


class AdditionalLessonPurchaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    enrollment_id: int
    invoice_id: int | None
    lessons_count: int
    price_per_lesson: Decimal
    total_price: Decimal
    notes: str | None
    created_at: datetime


class FinanceDashboardOut(BaseModel):
    total_revenue_collected: Decimal
    outstanding_receivables: Decimal
    total_refunds: Decimal
    total_invoices: int
    paid_invoices: int
    partially_paid_invoices: int
    overdue_invoices: int
    course_wise_revenue: list[dict]
    monthly_revenue: list[dict]
    payment_method_summary: list[dict]
    student_outstanding: list[dict]
