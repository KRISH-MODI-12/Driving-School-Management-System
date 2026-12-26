"""Vehicle, document, maintenance, instructor assignment, and fuel expense ORM models."""

import enum
from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.course import VehicleCategory
from app.models.student import DocumentStatus


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class VehicleStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"
    UNAVAILABLE = "unavailable"


class TransmissionType(str, enum.Enum):
    MANUAL = "manual"
    AUTOMATIC = "automatic"


class FuelType(str, enum.Enum):
    PETROL = "petrol"
    DIESEL = "diesel"
    CNG = "cng"
    ELECTRIC = "electric"


class MaintenanceType(str, enum.Enum):
    ROUTINE_SERVICE = "routine_service"
    REPAIR = "repair"
    DAMAGE_REPORT = "damage_report"
    INSPECTION = "inspection"


class MaintenanceStatus(str, enum.Enum):
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Vehicle(Base):
    """Training vehicle (dual-control car or scooter)."""

    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    registration_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    brand: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    manufacturing_year: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[VehicleCategory] = mapped_column(
        Enum(
            VehicleCategory,
            name="vehicle_category",
            create_type=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    transmission_type: Mapped[TransmissionType] = mapped_column(
        Enum(TransmissionType, name="transmission_type", values_callable=lambda e: [m.value for m in e]),
        default=TransmissionType.MANUAL,
        nullable=False,
    )
    fuel_type: Mapped[FuelType] = mapped_column(
        Enum(FuelType, name="fuel_type", values_callable=lambda e: [m.value for m in e]),
        default=FuelType.PETROL,
        nullable=False,
    )
    seating_capacity: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    is_dual_control: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    odometer_km: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[VehicleStatus] = mapped_column(
        Enum(VehicleStatus, name="vehicle_status", values_callable=lambda e: [m.value for m in e]),
        default=VehicleStatus.ACTIVE,
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    documents: Mapped[list["VehicleDocument"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    maintenance_records: Mapped[list["VehicleMaintenance"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    assignments: Mapped[list["VehicleInstructorAssignment"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    fuel_expenses: Mapped[list["VehicleFuelExpense"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )


class VehicleDocument(Base):
    """Protected vehicle compliance documents (RC, Insurance, PUC, Fitness)."""

    __tablename__ = "vehicle_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    doc_type: Mapped[str] = mapped_column(String(40), nullable=False)  # rc, insurance, puc, fitness, other
    document_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, index=True, nullable=True)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    stored_filename: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[DocumentStatus] = mapped_column(
        Enum(
            DocumentStatus,
            name="document_status",
            create_type=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=DocumentStatus.VERIFIED,
        nullable=False,
    )
    uploaded_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="documents")


class VehicleMaintenance(Base):
    """Service, repair, and damage report history for a vehicle."""

    __tablename__ = "vehicle_maintenance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    maintenance_type: Mapped[MaintenanceType] = mapped_column(
        Enum(MaintenanceType, name="maintenance_type", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    status: Mapped[MaintenanceStatus] = mapped_column(
        Enum(MaintenanceStatus, name="maintenance_status", values_callable=lambda e: [m.value for m in e]),
        default=MaintenanceStatus.IN_PROGRESS,
        nullable=False,
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    odometer_km: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    workshop: Mapped[str | None] = mapped_column(String(150), nullable=True)
    cost_inr: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_service_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    next_service_due_km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reported_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    vehicle: Mapped["Vehicle"] = relationship(back_populates="maintenance_records")


class VehicleInstructorAssignment(Base):
    """Historical and active vehicle-to-instructor assignment with overlap prevention."""

    __tablename__ = "vehicle_instructor_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    instructor_id: Mapped[int] = mapped_column(
        ForeignKey("instructors.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    assigned_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    assigned_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    assigned_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="assignments")
    instructor = relationship("Instructor")


class VehicleFuelExpense(Base):
    """Fuel purchase and odometer log for vehicle expense tracking."""

    __tablename__ = "vehicle_fuel_expenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    expense_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    quantity_liters: Mapped[float] = mapped_column(Float, nullable=False)
    amount_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    odometer_km: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recorded_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="fuel_expenses")


class IncidentSeverity(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class IncidentStatus(str, enum.Enum):
    REPORTED = "reported"
    UNDER_INSPECTION = "under_inspection"
    REPAIRING = "repairing"
    RESOLVED = "resolved"


class VehicleIncident(Base):
    """Vehicle breakdown and incident report with optional photo, severity, and repair cost."""

    __tablename__ = "vehicle_incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    incident_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    severity: Mapped[IncidentSeverity] = mapped_column(
        Enum(IncidentSeverity, name="incident_severity", values_callable=lambda e: [m.value for m in e]),
        default=IncidentSeverity.MEDIUM,
        nullable=False,
    )
    status: Mapped[IncidentStatus] = mapped_column(
        Enum(IncidentStatus, name="incident_status", values_callable=lambda e: [m.value for m in e]),
        default=IncidentStatus.REPORTED,
        index=True,
        nullable=False,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    repair_cost_inr: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    photo_stored_name: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    photo_content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    reported_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    vehicle = relationship("Vehicle")
