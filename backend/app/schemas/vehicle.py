"""Pydantic v2 schemas for Phase 4 Vehicle & Fleet Management."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.course import VehicleCategory
from app.models.student import DocumentStatus
from app.models.vehicle import (
    FuelType,
    MaintenanceStatus,
    MaintenanceType,
    TransmissionType,
    VehicleStatus,
)


class VehicleCreate(BaseModel):
    registration_number: str = Field(min_length=4, max_length=32)
    brand: str = Field(min_length=2, max_length=80)
    model: str = Field(min_length=1, max_length=80)
    manufacturing_year: int = Field(ge=1995, le=2030)
    category: VehicleCategory
    transmission_type: TransmissionType = TransmissionType.MANUAL
    fuel_type: FuelType = FuelType.PETROL
    seating_capacity: int = Field(default=4, ge=1, le=12)
    is_dual_control: bool = True
    odometer_km: int = Field(default=0, ge=0, le=2000000)
    notes: str | None = Field(default=None, max_length=1000)


class VehicleUpdate(BaseModel):
    brand: str | None = Field(default=None, min_length=2, max_length=80)
    model: str | None = Field(default=None, min_length=1, max_length=80)
    manufacturing_year: int | None = Field(default=None, ge=1995, le=2030)
    transmission_type: TransmissionType | None = None
    fuel_type: FuelType | None = None
    seating_capacity: int | None = Field(default=None, ge=1, le=12)
    is_dual_control: bool | None = None
    odometer_km: int | None = Field(default=None, ge=0, le=2000000)
    status: VehicleStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)


class VehicleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_code: str
    registration_number: str
    brand: str
    model: str
    manufacturing_year: int
    category: VehicleCategory
    transmission_type: TransmissionType
    fuel_type: FuelType
    seating_capacity: int
    is_dual_control: bool
    odometer_km: int
    status: VehicleStatus
    notes: str | None
    created_at: datetime
    updated_at: datetime


class PaginatedVehiclesOut(BaseModel):
    items: list[VehicleOut]
    total: int
    page: int
    page_size: int


class VehicleDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: int
    doc_type: str
    document_number: str | None
    issue_date: date | None
    expiry_date: date | None
    original_filename: str | None
    content_type: str | None
    file_size_bytes: int | None
    status: DocumentStatus
    created_at: datetime


class ExpiringVehicleDocumentOut(BaseModel):
    id: int
    vehicle_id: int
    vehicle_code: str
    registration_number: str
    doc_type: str
    document_number: str | None
    expiry_date: date
    days_remaining: int
    is_expired: bool


class MaintenanceCreate(BaseModel):
    maintenance_type: MaintenanceType
    status: MaintenanceStatus = MaintenanceStatus.IN_PROGRESS
    service_date: date
    odometer_km: int = Field(ge=0, le=2000000)
    description: str = Field(min_length=3, max_length=1000)
    workshop: str | None = Field(default=None, max_length=150)
    cost_inr: int = Field(default=0, ge=0, le=1000000)
    next_service_due_date: date | None = None
    next_service_due_km: int | None = Field(default=None, ge=0, le=2500000)


class MaintenanceUpdate(BaseModel):
    status: MaintenanceStatus | None = None
    cost_inr: int | None = Field(default=None, ge=0, le=1000000)
    workshop: str | None = Field(default=None, max_length=150)
    description: str | None = Field(default=None, min_length=3, max_length=1000)
    next_service_due_date: date | None = None
    next_service_due_km: int | None = Field(default=None, ge=0, le=2500000)


class MaintenanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: int
    vehicle_code: str | None = None
    registration_number: str | None = None
    maintenance_type: MaintenanceType
    status: MaintenanceStatus
    service_date: date
    odometer_km: int
    description: str
    workshop: str | None
    cost_inr: int
    next_service_due_date: date | None
    next_service_due_km: int | None
    created_at: datetime


class VehicleAssignInstructorRequest(BaseModel):
    instructor_id: int
    assigned_from: datetime | None = None
    assigned_until: datetime | None = None
    notes: str | None = Field(default=None, max_length=255)


class VehicleAssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: int
    vehicle_code: str | None = None
    registration_number: str | None = None
    instructor_id: int
    instructor_name: str | None = None
    instructor_code: str | None = None
    assigned_from: datetime
    assigned_until: datetime | None
    is_active: bool
    notes: str | None
    created_at: datetime


class FuelExpenseCreate(BaseModel):
    expense_date: date
    quantity_liters: float = Field(gt=0, le=500)
    amount_inr: int = Field(gt=0, le=200000)
    odometer_km: int = Field(ge=0, le=2000000)
    notes: str | None = Field(default=None, max_length=255)


class FuelExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: int
    expense_date: date
    quantity_liters: float
    amount_inr: int
    odometer_km: int
    notes: str | None
    created_at: datetime


class VehicleExpenseSummaryOut(BaseModel):
    vehicle_id: int
    total_fuel_liters: float
    total_fuel_inr: int
    total_maintenance_inr: int
    total_expense_inr: int


class VehicleDetailOut(BaseModel):
    vehicle: VehicleOut
    documents: list[VehicleDocumentOut]
    maintenance_records: list[MaintenanceOut]
    assignments: list[VehicleAssignmentOut]
    fuel_expenses: list[FuelExpenseOut]
    expense_summary: VehicleExpenseSummaryOut


class FleetDashboardOut(BaseModel):
    total_vehicles: int
    active_vehicles: int
    maintenance_vehicles: int
    unavailable_vehicles: int
    inactive_vehicles: int
    expiring_documents: list[ExpiringVehicleDocumentOut]
    recent_maintenance: list[MaintenanceOut]
    total_fleet_fuel_inr: int
    total_fleet_maintenance_inr: int
    total_fleet_expense_inr: int
