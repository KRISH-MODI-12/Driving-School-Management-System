"""Read-only OBD-II integration interface and safe mock adapter for testing."""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class OBDTelemetryReading:
    adapter_name: str
    odometer_km: int | None = None
    engine_rpm: int | None = None
    coolant_temp_c: float | None = None
    battery_voltage: float | None = None
    fuel_level_percent: float | None = None
    raw_metadata: dict = field(default_factory=dict)


@dataclass(frozen=True)
class OBDDTCReading:
    dtc_code: str
    description: str
    severity: str = "warning"


class OBDIIAdapter(Protocol):
    """Strictly read-only OBD-II interface (no ECU writes, no DTC clearing)."""

    name: str

    def read_telemetry(self, vehicle_reg: str) -> OBDTelemetryReading: ...

    def read_dtcs(self, vehicle_reg: str) -> list[OBDDTCReading]: ...


class MockOBDIIAdapter:
    """Deterministic read-only mock OBD-II adapter for testing and offline simulation."""

    name = "mock_obd2_readonly"

    def __init__(
        self,
        *,
        telemetry: OBDTelemetryReading | None = None,
        dtcs: list[OBDDTCReading] | None = None,
    ) -> None:
        self._telemetry = telemetry
        self._dtcs = dtcs or []

    def read_telemetry(self, vehicle_reg: str) -> OBDTelemetryReading:
        if self._telemetry is not None:
            return self._telemetry
        # Return only available readings; unavailable sensors remain None (never fabricated)
        return OBDTelemetryReading(
            adapter_name=self.name,
            odometer_km=None,
            engine_rpm=None,
            coolant_temp_c=88.5,
            battery_voltage=12.6,
            fuel_level_percent=None,
            raw_metadata={"vehicle_reg": vehicle_reg, "note": "Partial sensor availability"},
        )

    def read_dtcs(self, vehicle_reg: str) -> list[OBDDTCReading]:
        return list(self._dtcs)
