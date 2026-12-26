"""Pydantic v2 schemas for Phase 2 Student Management."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.course import VehicleCategory
from app.models.student import DocumentStatus, EnquiryStatus, EnrollmentStatus, StudentStatus


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    vehicle_type: VehicleCategory
    base_fee_inr: int
    lessons_count: int
    lesson_duration_minutes: int
    includes_rto: bool
    is_active: bool
    description: str | None


class StudentCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=20)
    date_of_birth: date | None = None
    address: str | None = Field(default=None, max_length=500)
    emergency_contact_name: str = Field(min_length=2, max_length=150)
    emergency_contact_phone: str = Field(min_length=7, max_length=20)
    emergency_contact_relation: str | None = Field(default=None, max_length=60)
    notes: str | None = Field(default=None, max_length=1000)


class StudentUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=20)
    date_of_birth: date | None = None
    address: str | None = Field(default=None, max_length=500)
    emergency_contact_name: str | None = Field(default=None, min_length=2, max_length=150)
    emergency_contact_phone: str | None = Field(default=None, min_length=7, max_length=20)
    emergency_contact_relation: str | None = Field(default=None, max_length=60)
    status: StudentStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    student_code: str
    qr_token: str
    full_name: str
    email: EmailStr
    phone: str
    date_of_birth: date | None
    address: str | None
    emergency_contact_name: str
    emergency_contact_phone: str
    emergency_contact_relation: str | None
    status: StudentStatus
    notes: str | None
    created_at: datetime
    updated_at: datetime


class PaginatedStudentsOut(BaseModel):
    items: list[StudentOut]
    total: int
    page: int
    page_size: int


class EnrollmentCreate(BaseModel):
    course_id: int
    extra_lessons: int = Field(default=0, ge=0, le=50)
    notes: str | None = Field(default=None, max_length=500)


class EnrollmentUpdate(BaseModel):
    status: EnrollmentStatus | None = None
    extra_lessons: int | None = Field(default=None, ge=0, le=50)
    notes: str | None = Field(default=None, max_length=500)


class EnrollmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    course_id: int
    course_name: str | None = None
    course_code: str | None = None
    status: EnrollmentStatus
    extra_lessons: int
    total_lessons_allocated: int
    lessons_completed: int
    fee_snapshot_inr: int
    amount_paid_inr: int
    enrolled_at: datetime
    completed_at: datetime | None
    notes: str | None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    doc_type: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    status: DocumentStatus
    expiry_date: date | None
    verified_by_user_id: int | None
    verified_at: datetime | None
    rejection_reason: str | None
    created_at: datetime


class DocumentVerifyRequest(BaseModel):
    status: DocumentStatus
    rejection_reason: str | None = Field(default=None, max_length=255)


class PaymentSummaryOut(BaseModel):
    total_fee_inr: int
    total_paid_inr: int
    outstanding_inr: int


class AttendanceSummaryOut(BaseModel):
    total_lessons_allocated: int
    lessons_completed: int
    completion_percent: float


class StudentProfileOut(BaseModel):
    student: StudentOut
    enrollments: list[EnrollmentOut]
    documents: list[DocumentOut]
    payment_summary: PaymentSummaryOut
    attendance_summary: AttendanceSummaryOut
    lesson_history: list[dict]


class EnquiryCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str = Field(min_length=7, max_length=20)
    interested_course_id: int | None = None
    follow_up_date: date | None = None
    source: str | None = Field(default=None, max_length=60)
    notes: str | None = Field(default=None, max_length=1000)


class EnquiryUpdate(BaseModel):
    status: EnquiryStatus | None = None
    interested_course_id: int | None = None
    follow_up_date: date | None = None
    notes: str | None = Field(default=None, max_length=1000)


class EnquiryConvertRequest(BaseModel):
    email: EmailStr
    emergency_contact_name: str = Field(min_length=2, max_length=150)
    emergency_contact_phone: str = Field(min_length=7, max_length=20)
    emergency_contact_relation: str | None = Field(default=None, max_length=60)
    date_of_birth: date | None = None
    address: str | None = Field(default=None, max_length=500)
    course_id: int | None = None


class EnquiryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr | None
    phone: str
    interested_course_id: int | None
    interested_course_name: str | None = None
    status: EnquiryStatus
    follow_up_date: date | None
    source: str | None
    notes: str | None
    converted_student_id: int | None
    converted_at: datetime | None
    created_at: datetime


class PaginatedEnquiriesOut(BaseModel):
    items: list[EnquiryOut]
    total: int
    page: int
    page_size: int


class QRVerifyOut(BaseModel):
    student_id: int
    student_code: str
    full_name: str
    status: StudentStatus
    active_courses: list[str]
