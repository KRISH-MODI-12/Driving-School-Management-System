"""Pydantic v2 schemas for Phase 3 Instructor Management."""

from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.course import VehicleCategory
from app.models.instructor import (
    AttendanceStatus,
    EmploymentStatus,
    LeaveStatus,
    SalaryStatus,
)


class InstructorCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=20)
    licence_number: str = Field(min_length=4, max_length=64)
    licence_expiry: date
    qualified_vehicles: list[VehicleCategory] = Field(min_length=1)
    monthly_salary_inr: int = Field(default=25000, ge=0, le=500000)
    joining_date: date | None = None
    specialization: str | None = Field(default=None, max_length=150)
    notes: str | None = Field(default=None, max_length=1000)
    assigned_vehicle_id: int | None = None


class InstructorUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=20)
    licence_number: str | None = Field(default=None, min_length=4, max_length=64)
    licence_expiry: date | None = None
    qualified_vehicles: list[VehicleCategory] | None = Field(default=None, min_length=1)
    monthly_salary_inr: int | None = Field(default=None, ge=0, le=500000)
    employment_status: EmploymentStatus | None = None
    joining_date: date | None = None
    specialization: str | None = Field(default=None, max_length=150)
    notes: str | None = Field(default=None, max_length=1000)
    assigned_vehicle_id: int | None = None


class InstructorSelfUpdate(BaseModel):
    phone: str | None = Field(default=None, min_length=7, max_length=20)
    specialization: str | None = Field(default=None, max_length=150)
    notes: str | None = Field(default=None, max_length=1000)


class InstructorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    instructor_code: str
    full_name: str
    email: EmailStr
    phone: str
    licence_number: str
    licence_expiry: date
    qualified_vehicles: list[str]
    monthly_salary_inr: int
    employment_status: EmploymentStatus
    joining_date: date | None
    specialization: str | None
    notes: str | None
    assigned_vehicle_id: int | None = None
    assigned_vehicle_label: str | None = None
    created_at: datetime
    updated_at: datetime


class PaginatedInstructorsOut(BaseModel):
    items: list[InstructorOut]
    total: int
    page: int
    page_size: int


class AvailabilitySlotIn(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    is_working_day: bool = True
    start_time: time | None = None
    end_time: time | None = None
    break_start: time | None = None
    break_end: time | None = None


class AvailabilitySlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    instructor_id: int
    day_of_week: int
    is_working_day: bool
    start_time: time | None
    end_time: time | None
    break_start: time | None
    break_end: time | None


class LeaveCreate(BaseModel):
    start_date: date
    end_date: date
    reason: str = Field(min_length=3, max_length=255)


class LeaveReview(BaseModel):
    status: LeaveStatus


class LeaveOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    instructor_id: int
    start_date: date
    end_date: date
    reason: str
    status: LeaveStatus
    reviewed_by_user_id: int | None
    reviewed_at: datetime | None
    created_at: datetime


class AttendanceMarkRequest(BaseModel):
    attendance_date: date
    status: AttendanceStatus
    notes: str | None = Field(default=None, max_length=255)


class AttendanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    instructor_id: int
    attendance_date: date
    status: AttendanceStatus
    check_in_at: datetime | None
    check_out_at: datetime | None
    notes: str | None


class MonthlyAttendanceSummaryOut(BaseModel):
    month: str
    present_days: int
    half_days: int
    absent_days: int
    leave_days: int
    total_completed_lessons: int = 0
    total_teaching_hours: float = 0.0
    monthly_completed_lessons: int = 0
    monthly_teaching_hours: float = 0.0
    records: list[AttendanceOut]


class AssignStudentRequest(BaseModel):
    student_id: int
    vehicle_category: VehicleCategory
    enrollment_id: int | None = None
    notes: str | None = Field(default=None, max_length=255)


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    student_name: str | None = None
    student_code: str | None = None
    instructor_id: int
    instructor_name: str | None = None
    instructor_code: str | None = None
    enrollment_id: int | None
    vehicle_category: VehicleCategory
    is_active: bool
    assigned_at: datetime
    unassigned_at: datetime | None
    notes: str | None


class SalaryCreateRequest(BaseModel):
    salary_month: str = Field(pattern=r"^\d{4}-\d{2}$")
    base_salary_inr: int | None = Field(default=None, ge=0, le=500000)
    bonus_inr: int = Field(default=0, ge=0, le=200000)
    deductions_inr: int = Field(default=0, ge=0, le=200000)
    notes: str | None = Field(default=None, max_length=255)

    @field_validator("salary_month")
    @classmethod
    def validate_month(cls, v: str) -> str:
        month_num = int(v.split("-")[1])
        if not 1 <= month_num <= 12:
            raise ValueError("Invalid month in YYYY-MM.")
        return v


class SalaryPayRequest(BaseModel):
    payment_reference: str = Field(min_length=2, max_length=120)
    notes: str | None = Field(default=None, max_length=255)


class SalaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    instructor_id: int
    instructor_name: str | None = None
    instructor_code: str | None = None
    salary_month: str
    base_salary_inr: int
    bonus_inr: int
    deductions_inr: int
    net_payable_inr: int
    status: SalaryStatus
    payment_reference: str | None
    paid_at: datetime | None
    notes: str | None
    created_at: datetime


class MonthlyPayoutReportOut(BaseModel):
    salary_month: str
    total_records: int
    total_payable_inr: int
    total_paid_inr: int
    total_pending_inr: int
    records: list[SalaryOut]
