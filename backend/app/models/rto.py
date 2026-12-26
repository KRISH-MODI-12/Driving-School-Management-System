"""Licence & RTO ORM models: RTO offices, LL/DL applications, licence documents, and RTO tests."""

import enum
from datetime import date, datetime, time, timezone

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Integer, JSON, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.course import VehicleCategory
from app.models.student import DocumentStatus


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class LLStatus(str, enum.Enum):
    DRAFT = "draft"
    DOCUMENTS_PENDING = "documents_pending"
    READY_FOR_SUBMISSION = "ready_for_submission"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    ISSUED = "issued"
    EXPIRED = "expired"


class DLStatus(str, enum.Enum):
    DRAFT = "draft"
    DOCUMENTS_PENDING = "documents_pending"
    READY_FOR_SUBMISSION = "ready_for_submission"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    ISSUED = "issued"


class RTOTestOutcome(str, enum.Enum):
    PENDING = "pending"
    PASSED = "passed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RESCHEDULED = "rescheduled"


class RTOOffice(Base):
    """Admin-managed RTO office directory."""

    __tablename__ = "rto_offices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    rto_code: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    state: Mapped[str] = mapped_column(String(80), nullable=False)
    contact_phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class LearnerLicenceApplication(Base):
    """Learner's Licence (LL) application, validity dates, and official LL number."""

    __tablename__ = "learner_licence_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    application_ref: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    rto_office_id: Mapped[int | None] = mapped_column(
        ForeignKey("rto_offices.id", ondelete="SET NULL"), nullable=True
    )
    vehicle_categories: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[LLStatus] = mapped_column(
        Enum(LLStatus, name="ll_status", values_callable=lambda e: [m.value for m in e]),
        default=LLStatus.DRAFT,
        index=True,
        nullable=False,
    )
    submission_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    ll_number: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, index=True, nullable=True)
    earliest_dl_test_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    govt_fee_invoice_id: Mapped[int | None] = mapped_column(
        ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    student = relationship("Student")
    rto_office = relationship("RTOOffice")


class DrivingLicenceApplication(Base):
    """Permanent Driving Licence (DL) application linked to a valid Learner's Licence."""

    __tablename__ = "driving_licence_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    application_ref: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ll_application_id: Mapped[int] = mapped_column(
        ForeignKey("learner_licence_applications.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    rto_office_id: Mapped[int | None] = mapped_column(
        ForeignKey("rto_offices.id", ondelete="SET NULL"), nullable=True
    )
    vehicle_categories: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[DLStatus] = mapped_column(
        Enum(DLStatus, name="dl_status", values_callable=lambda e: [m.value for m in e]),
        default=DLStatus.DRAFT,
        index=True,
        nullable=False,
    )
    submission_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    dl_number: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    govt_fee_invoice_id: Mapped[int | None] = mapped_column(
        ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    student = relationship("Student")
    ll_application = relationship("LearnerLicenceApplication")
    rto_office = relationship("RTOOffice")


class LicenceDocument(Base):
    """Protected licence application & test documents with verification."""

    __tablename__ = "licence_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ll_application_id: Mapped[int | None] = mapped_column(
        ForeignKey("learner_licence_applications.id", ondelete="SET NULL"), index=True, nullable=True
    )
    dl_application_id: Mapped[int | None] = mapped_column(
        ForeignKey("driving_licence_applications.id", ondelete="SET NULL"), index=True, nullable=True
    )
    doc_type: Mapped[str] = mapped_column(String(50), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[DocumentStatus] = mapped_column(
        Enum(
            DocumentStatus,
            name="document_status",
            create_type=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=DocumentStatus.PENDING,
        nullable=False,
    )
    rejection_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verified_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    uploaded_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RTOTest(Base):
    """RTO driving test booking, result, and retest history."""

    __tablename__ = "rto_tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    booking_ref: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ll_application_id: Mapped[int] = mapped_column(
        ForeignKey("learner_licence_applications.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    dl_application_id: Mapped[int | None] = mapped_column(
        ForeignKey("driving_licence_applications.id", ondelete="SET NULL"), index=True, nullable=True
    )
    rto_office_id: Mapped[int] = mapped_column(
        ForeignKey("rto_offices.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    test_type: Mapped[str] = mapped_column(String(30), nullable=False)  # two_wheeler, four_wheeler
    vehicle_category: Mapped[VehicleCategory] = mapped_column(
        Enum(
            VehicleCategory,
            name="vehicle_category",
            create_type=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    assigned_vehicle_id: Mapped[int | None] = mapped_column(
        ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True
    )
    test_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    test_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    rescheduled_from_test_id: Mapped[int | None] = mapped_column(
        ForeignKey("rto_tests.id", ondelete="SET NULL"), nullable=True
    )
    outcome: Mapped[RTOTestOutcome] = mapped_column(
        Enum(RTOTestOutcome, name="rto_test_outcome", values_callable=lambda e: [m.value for m in e]),
        default=RTOTestOutcome.PENDING,
        index=True,
        nullable=False,
    )
    instructor_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    preparation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    govt_fee_invoice_id: Mapped[int | None] = mapped_column(
        ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True
    )
    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    student = relationship("Student")
    ll_application = relationship("LearnerLicenceApplication")
    rto_office = relationship("RTOOffice")
    assigned_vehicle = relationship("Vehicle")
