"""Pydantic v2 schemas for Phase 10 Vehicle Intelligence & AI Business Assistant."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.intelligence import AlertSeverity, DTCStatus


class TelemetryIngestRequest(BaseModel):
    adapter_name: str = Field(default="manual_obd_read", max_length=60)
    odometer_km: int | None = Field(default=None, ge=0, le=2000000)
    engine_rpm: int | None = Field(default=None, ge=0, le=12000)
    coolant_temp_c: float | None = Field(default=None, ge=-40.0, le=160.0)
    battery_voltage: float | None = Field(default=None, ge=0.0, le=30.0)
    fuel_level_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    dtcs: list[dict] = []


class TelemetrySnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: int
    adapter_name: str
    odometer_km: int | None
    engine_rpm: int | None
    coolant_temp_c: float | None
    battery_voltage: float | None
    fuel_level_percent: float | None
    recorded_at: datetime


class DiagnosticCodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: int
    vehicle_reg: str | None = None
    dtc_code: str
    description: str
    severity: AlertSeverity
    status: DTCStatus
    source: str
    technician_notes: str | None
    detected_at: datetime
    resolved_at: datetime | None


class DTCStatusUpdate(BaseModel):
    status: DTCStatus
    technician_notes: str | None = Field(default=None, max_length=1000)


class MaintenanceAlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: int
    vehicle_reg: str | None = None
    alert_type: str
    severity: AlertSeverity
    message: str
    is_acknowledged: bool
    created_at: datetime


class FuelEfficiencyOut(BaseModel):
    vehicle_id: int
    registration_number: str
    distance_tracked_km: int
    total_fuel_liters: float
    total_fuel_cost_inr: Decimal
    km_per_liter: float | None
    cost_per_km_inr: Decimal | None


class VehicleDetailSummary(BaseModel):
    id: int
    vehicle_code: str
    registration_number: str
    brand: str
    model: str
    category: str
    assigned_instructor: str | None = None
    registration_date: str | None = None
    insurance_expiry: str | None = None
    puc_expiry: str | None = None
    last_service_date: str | None = None
    next_service_date: str | None = None
    status: str
    odometer_km: int
    health_status: str
    is_simulated_demo: bool = False


class IntelligenceDashboardOut(BaseModel):
    total_vehicles: int
    healthy_vehicles: int
    vehicles_with_indications: int
    vehicles_with_confirmed_faults: int
    unacknowledged_alerts: int
    active_dtcs: list[DiagnosticCodeOut]
    alerts: list[MaintenanceAlertOut]
    fuel_efficiency: list[FuelEfficiencyOut]
    vehicle_details: list[VehicleDetailSummary] = []
    monthly_usage: list[dict] = []
    maintenance_cost_trends: list[dict] = []
    health_distribution: list[dict] = []


class BusinessAssistantQuery(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    confirm_action: bool = False


class BusinessAssistantResponse(BaseModel):
    answer: str
    tools_used: list[str]
    data_grounded: dict
    role_scope: str
