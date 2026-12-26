"""Phase 10 ORM models: VehicleTelemetrySnapshot, VehicleDiagnosticCode, VehicleMaintenanceAlert."""

import enum
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DTCStatus(str, enum.Enum):
    INDICATION = "indication"          # Raw diagnostic indication, not yet confirmed
    CONFIRMED_FAULT = "confirmed_fault"
    RESOLVED = "resolved"              # Manually marked resolved by technician/admin


class AlertSeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class VehicleTelemetrySnapshot(Base):
    """Read-only OBD-II telemetry snapshot (nullable fields when sensor unavailable)."""

    __tablename__ = "vehicle_telemetry_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    adapter_name: Mapped[str] = mapped_column(String(60), nullable=False)
    odometer_km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    engine_rpm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    coolant_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    battery_voltage: Mapped[float | None] = mapped_column(Float, nullable=True)
    fuel_level_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    vehicle = relationship("Vehicle")


class VehicleDiagnosticCode(Base):
    """Diagnostic Trouble Code (DTC) record — never auto-cleared."""

    __tablename__ = "vehicle_diagnostic_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    dtc_code: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    severity: Mapped[AlertSeverity] = mapped_column(
        Enum(AlertSeverity, name="alert_severity", values_callable=lambda e: [m.value for m in e]),
        default=AlertSeverity.WARNING,
        nullable=False,
    )
    status: Mapped[DTCStatus] = mapped_column(
        Enum(DTCStatus, name="dtc_status", values_callable=lambda e: [m.value for m in e]),
        default=DTCStatus.INDICATION,
        index=True,
        nullable=False,
    )
    source: Mapped[str] = mapped_column(String(40), default="obd_read", nullable=False)
    technician_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    vehicle = relationship("Vehicle")


class VehicleMaintenanceAlert(Base):
    """Proactive maintenance recommendation derived from odometer, service due, or DTCs."""

    __tablename__ = "vehicle_maintenance_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    alert_type: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[AlertSeverity] = mapped_column(
        Enum(
            AlertSeverity,
            name="alert_severity",
            create_type=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=AlertSeverity.WARNING,
        nullable=False,
    )
    message: Mapped[str] = mapped_column(String(255), nullable=False)
    is_acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    vehicle = relationship("Vehicle")
