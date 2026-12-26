"""Pydantic v2 schemas for Phase 5 Booking & Scheduling."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.booking import BookingStatus


class BookingCreate(BaseModel):
    student_id: int
    enrollment_id: int
    instructor_id: int
    vehicle_id: int
    start_time: datetime
    duration_minutes: int | None = Field(default=None, ge=15, le=240)
    notes: str | None = Field(default=None, max_length=500)


class BookingReschedule(BaseModel):
    start_time: datetime
    duration_minutes: int | None = Field(default=None, ge=15, le=240)
    instructor_id: int | None = None
    vehicle_id: int | None = None
    notes: str | None = Field(default=None, max_length=500)


class BookingCancelRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=255)


class BookingStatusUpdate(BaseModel):
    status: BookingStatus
    notes: str | None = Field(default=None, max_length=500)


class LessonCompleteRequest(BaseModel):
    attendance_marked: bool = True
    instructor_notes: str | None = Field(default=None, max_length=1000)
    lesson_outcome: str = Field(default="satisfactory", min_length=2, max_length=60)


class DrivingSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_id: int
    actual_start_at: datetime | None
    actual_end_at: datetime | None
    attendance_marked: bool
    instructor_notes: str | None
    lesson_outcome: str | None


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_code: str
    student_id: int
    student_name: str | None = None
    student_code: str | None = None
    enrollment_id: int
    course_id: int
    course_name: str | None = None
    instructor_id: int
    instructor_name: str | None = None
    instructor_code: str | None = None
    vehicle_id: int
    vehicle_reg: str | None = None
    vehicle_label: str | None = None
    start_time: datetime
    end_time: datetime
    duration_minutes: int
    status: BookingStatus
    notes: str | None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    cancelled_within_cutoff: bool | None
    session: DrivingSessionOut | None = None
    created_at: datetime


class PaginatedBookingsOut(BaseModel):
    items: list[BookingOut]
    total: int
    page: int
    page_size: int


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    channel: str
    subject: str
    message: str
    booking_id: int | None
    status: str
    created_at: datetime
