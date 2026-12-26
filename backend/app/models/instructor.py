"""Instructor, availability, leave, attendance, student assignment, and salary ORM models."""

import enum
from datetime import date, datetime, time, timezone

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.course import VehicleCategory


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EmploymentStatus(str, enum.Enum):
    ACTIVE = "active"
    ON_LEAVE = "on_leave"
    INACTIVE = "inactive"


class LeaveStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class AttendanceStatus(str, enum.Enum):
    PRESENT = "present"
    HALF_DAY = "half_day"
    ABSENT = "absent"
    ON_LEAVE = "on_leave"


class SalaryStatus(str, enum.Enum):
    PENDING = "pending"
    PAID = "paid"


class Instructor(Base):
    """Driving instructor profile, qualifications, and employment details."""

    __tablename__ = "instructors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    instructor_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    licence_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    licence_expiry: Mapped[date] = mapped_column(Date, nullable=False)
    qualified_vehicles: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    monthly_salary_inr: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    employment_status: Mapped[EmploymentStatus] = mapped_column(
        Enum(EmploymentStatus, name="employment_status", values_callable=lambda e: [m.value for m in e]),
        default=EmploymentStatus.ACTIVE,
        nullable=False,
    )
    joining_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    specialization: Mapped[str | None] = mapped_column(String(150), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    availabilities: Mapped[list["InstructorAvailability"]] = relationship(
        back_populates="instructor", cascade="all, delete-orphan"
    )
    leaves: Mapped[list["InstructorLeave"]] = relationship(
        back_populates="instructor", cascade="all, delete-orphan"
    )
    attendance_records: Mapped[list["InstructorAttendance"]] = relationship(
        back_populates="instructor", cascade="all, delete-orphan"
    )
    salary_records: Mapped[list["InstructorSalaryRecord"]] = relationship(
        back_populates="instructor", cascade="all, delete-orphan"
    )


class InstructorAvailability(Base):
    """Weekly recurring working hours, breaks, and weekly holiday flags (0=Mon .. 6=Sun)."""

    __tablename__ = "instructor_availabilities"
    __table_args__ = (
        UniqueConstraint("instructor_id", "day_of_week", name="uq_instructor_day_of_week"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    instructor_id: Mapped[int] = mapped_column(
        ForeignKey("instructors.id", ondelete="CASCADE"), index=True, nullable=False
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    is_working_day: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    start_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    break_start: Mapped[time | None] = mapped_column(Time, nullable=True)
    break_end: Mapped[time | None] = mapped_column(Time, nullable=True)

    instructor: Mapped["Instructor"] = relationship(back_populates="availabilities")


class InstructorLeave(Base):
    """Leave requests and unavailable date ranges."""

    __tablename__ = "instructor_leaves"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    instructor_id: Mapped[int] = mapped_column(
        ForeignKey("instructors.id", ondelete="CASCADE"), index=True, nullable=False
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[LeaveStatus] = mapped_column(
        Enum(LeaveStatus, name="leave_status", values_callable=lambda e: [m.value for m in e]),
        default=LeaveStatus.PENDING,
        nullable=False,
    )
    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    instructor: Mapped["Instructor"] = relationship(back_populates="leaves")


class InstructorAttendance(Base):
    """Daily instructor attendance with check-in and check-out timestamps."""

    __tablename__ = "instructor_attendance"
    __table_args__ = (
        UniqueConstraint("instructor_id", "attendance_date", name="uq_instructor_attendance_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    instructor_id: Mapped[int] = mapped_column(
        ForeignKey("instructors.id", ondelete="CASCADE"), index=True, nullable=False
    )
    attendance_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    status: Mapped[AttendanceStatus] = mapped_column(
        Enum(AttendanceStatus, name="attendance_status", values_callable=lambda e: [m.value for m in e]),
        default=AttendanceStatus.PRESENT,
        nullable=False,
    )
    check_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    check_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)

    instructor: Mapped["Instructor"] = relationship(back_populates="attendance_records")


class StudentInstructorAssignment(Base):
    """Tracks instructor-to-student allocation with vehicle-category validation."""

    __tablename__ = "student_instructor_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    instructor_id: Mapped[int] = mapped_column(
        ForeignKey("instructors.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    enrollment_id: Mapped[int | None] = mapped_column(
        ForeignKey("enrollments.id", ondelete="SET NULL"), nullable=True
    )
    vehicle_category: Mapped[VehicleCategory] = mapped_column(
        Enum(
            VehicleCategory,
            name="vehicle_category",
            create_type=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    unassigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    assigned_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)

    student = relationship("Student")
    instructor = relationship("Instructor")


class InstructorSalaryRecord(Base):
    """Monthly instructor salary & payout record."""

    __tablename__ = "instructor_salary_records"
    __table_args__ = (
        UniqueConstraint("instructor_id", "salary_month", name="uq_instructor_salary_month"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    instructor_id: Mapped[int] = mapped_column(
        ForeignKey("instructors.id", ondelete="CASCADE"), index=True, nullable=False
    )
    salary_month: Mapped[str] = mapped_column(String(7), index=True, nullable=False)  # YYYY-MM
    base_salary_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    bonus_inr: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deductions_inr: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    net_payable_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[SalaryStatus] = mapped_column(
        Enum(SalaryStatus, name="salary_status", values_callable=lambda e: [m.value for m in e]),
        default=SalaryStatus.PENDING,
        nullable=False,
    )
    payment_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    instructor: Mapped["Instructor"] = relationship(back_populates="salary_records")
