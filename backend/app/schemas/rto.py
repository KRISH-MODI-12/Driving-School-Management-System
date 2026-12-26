"""Pydantic v2 schemas for Phase 7 Driving Licence & RTO Management."""

from datetime import date, datetime, time
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.course import VehicleCategory
from app.models.rto import DLStatus, LLStatus, RTOTestOutcome
from app.models.student import DocumentStatus


class RTOOfficeCreate(BaseModel):
    rto_code: str = Field(min_length=2, max_length=20)
    name: str = Field(min_length=2, max_length=150)
    address: str = Field(min_length=3, max_length=500)
    city: str = Field(min_length=2, max_length=80)
    state: str = Field(min_length=2, max_length=80)
    contact_phone: str | None = Field(default=None, max_length=30)
    contact_email: EmailStr | None = None


class RTOOfficeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    address: str | None = Field(default=None, min_length=3, max_length=500)
    contact_phone: str | None = Field(default=None, max_length=30)
    contact_email: EmailStr | None = None
    is_active: bool | None = None


class RTOOfficeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rto_code: str
    name: str
    address: str
    city: str
    state: str
    contact_phone: str | None
    contact_email: str | None
    is_active: bool
    created_at: datetime


class LLApplicationCreate(BaseModel):
    student_id: int
    rto_office_id: int | None = None
    vehicle_categories: list[VehicleCategory] = Field(min_length=1)
    notes: str | None = Field(default=None, max_length=1000)


class LLApplicationUpdate(BaseModel):
    status: LLStatus | None = None
    rto_office_id: int | None = None
    submission_date: date | None = None
    ll_number: str | None = Field(default=None, min_length=4, max_length=64)
    issue_date: date | None = None
    expiry_date: date | None = None
    notes: str | None = Field(default=None, max_length=1000)


class LLApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_ref: str
    student_id: int
    student_name: str | None = None
    student_code: str | None = None
    rto_office_id: int | None
    rto_office_name: str | None = None
    vehicle_categories: list[str]
    status: LLStatus
    submission_date: date | None
    ll_number: str | None
    issue_date: date | None
    expiry_date: date | None
    earliest_dl_test_date: date | None
    govt_fee_invoice_id: int | None
    notes: str | None
    created_at: datetime


class DLApplicationCreate(BaseModel):
    student_id: int
    ll_application_id: int
    rto_office_id: int | None = None
    vehicle_categories: list[VehicleCategory] = Field(min_length=1)
    notes: str | None = Field(default=None, max_length=1000)


class DLApplicationUpdate(BaseModel):
    status: DLStatus | None = None
    rto_office_id: int | None = None
    submission_date: date | None = None
    dl_number: str | None = Field(default=None, min_length=4, max_length=64)
    issue_date: date | None = None
    expiry_date: date | None = None
    notes: str | None = Field(default=None, max_length=1000)


class DLApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_ref: str
    student_id: int
    student_name: str | None = None
    student_code: str | None = None
    ll_application_id: int
    ll_number: str | None = None
    rto_office_id: int | None
    rto_office_name: str | None = None
    vehicle_categories: list[str]
    status: DLStatus
    submission_date: date | None
    dl_number: str | None
    issue_date: date | None
    expiry_date: date | None
    govt_fee_invoice_id: int | None
    notes: str | None
    created_at: datetime


class LicenceDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    ll_application_id: int | None
    dl_application_id: int | None
    doc_type: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    expiry_date: date | None
    status: DocumentStatus
    rejection_reason: str | None
    created_at: datetime


class LicenceDocumentVerify(BaseModel):
    status: DocumentStatus
    rejection_reason: str | None = Field(default=None, max_length=255)


class RTOTestCreate(BaseModel):
    student_id: int
    ll_application_id: int
    dl_application_id: int | None = None
    rto_office_id: int
    test_type: str = Field(pattern=r"^(two_wheeler|four_wheeler)$")
    vehicle_category: VehicleCategory
    assigned_vehicle_id: int | None = None
    test_date: date
    test_time: time | None = None
    preparation_notes: str | None = Field(default=None, max_length=1000)


class RTOTestOutcomeUpdate(BaseModel):
    outcome: RTOTestOutcome
    instructor_notes: str | None = Field(default=None, max_length=1000)


class RTORetestCreate(BaseModel):
    test_date: date
    test_time: time | None = None
    rto_office_id: int | None = None
    assigned_vehicle_id: int | None = None
    preparation_notes: str | None = Field(default=None, max_length=1000)


class RTOTestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_ref: str
    student_id: int
    student_name: str | None = None
    student_code: str | None = None
    ll_application_id: int
    dl_application_id: int | None
    rto_office_id: int
    rto_office_name: str | None = None
    test_type: str
    vehicle_category: VehicleCategory
    assigned_vehicle_id: int | None
    test_date: date
    test_time: time | None
    attempt_number: int
    rescheduled_from_test_id: int | None
    outcome: RTOTestOutcome
    instructor_notes: str | None
    preparation_notes: str | None
    govt_fee_invoice_id: int | None
    created_at: datetime


class GovtFeeInvoiceCreate(BaseModel):
    student_id: int
    fee_category: str = Field(pattern=r"^(ll_fee|dl_fee|rto_test_fee|retest_fee|other_govt_fee)$")
    amount: Decimal = Field(gt=Decimal("0.00"), max_digits=12, decimal_places=2)
    description: str = Field(min_length=3, max_length=255)
    ll_application_id: int | None = None
    dl_application_id: int | None = None
    rto_test_id: int | None = None
    reference_notes: str | None = Field(default=None, max_length=255)


class RTODashboardOut(BaseModel):
    total_ll_applications: int
    pending_ll_applications: int
    submitted_ll_applications: int
    issued_lls: int
    pending_dl_applications: int
    upcoming_rto_tests: int
    failed_tests_followup: int
    expiring_lls: list[LLApplicationOut]
    recent_completed_applications: list[DLApplicationOut]
