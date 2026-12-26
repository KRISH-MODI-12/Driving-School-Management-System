"""Phase 10 tests: Read-only OBD-II, DTC lifecycle, fuel efficiency, AI Business Assistant RBAC & deployment config."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.instructor import VehicleCategory
from app.models.vehicle import FuelType, TransmissionType, Vehicle, VehicleFuelExpense, VehicleStatus
from app.services.obd_adapter import MockOBDIIAdapter


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _seed_vehicle(db: Session, reg: str = "GJ01DX1001") -> Vehicle:
    v = Vehicle(
        vehicle_code="VEH-1001",
        registration_number=reg,
        brand="Maruti",
        model="Swift",
        manufacturing_year=2023,
        category=VehicleCategory.CAR,
        transmission_type=TransmissionType.MANUAL,
        fuel_type=FuelType.PETROL,
        seating_capacity=5,
        is_dual_control=True,
        odometer_km=12000,
        status=VehicleStatus.ACTIVE,
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return v


def test_obd_mock_read_and_no_fabricated_sensors(
    client: TestClient, db_session: Session, seeded_users: dict
) -> None:
    admin_headers = _login(client, "admin.test@drivex.app", "AdminPass!123")
    vehicle = _seed_vehicle(db_session)

    # 1. Mock OBD-II read via API
    res = client.post(
        f"/api/v1/intelligence/vehicles/{vehicle.id}/obd-mock-read",
        headers=admin_headers,
    )
    assert res.status_code == 201
    snap = res.json()
    assert snap["adapter_name"] == "mock_obd2_readonly"
    assert snap["vehicle_id"] == vehicle.id

    # 2. Manual telemetry with missing sensors must preserve None (never fabricate readings)
    res_partial = client.post(
        f"/api/v1/intelligence/vehicles/{vehicle.id}/telemetry",
        headers=admin_headers,
        json={
            "adapter_name": "partial_sensor_test",
            "odometer_km": 12050,
            "engine_rpm": None,
            "coolant_temp_c": None,
            "battery_voltage": 11.4,
            "fuel_level_percent": None,
            "dtcs": [],
        },
    )
    assert res_partial.status_code == 201
    partial = res_partial.json()
    assert partial["engine_rpm"] is None
    assert partial["coolant_temp_c"] is None
    assert partial["fuel_level_percent"] is None
    assert partial["battery_voltage"] == 11.4

    # Low battery voltage (< 11.8V) should create an unacknowledged maintenance alert
    dash = client.get("/api/v1/intelligence/dashboard", headers=admin_headers)
    assert dash.status_code == 200
    assert dash.json()["unacknowledged_alerts"] >= 1


def test_dtc_lifecycle_and_no_auto_clear(
    client: TestClient, db_session: Session, seeded_users: dict
) -> None:
    admin_headers = _login(client, "admin.test@drivex.app", "AdminPass!123")
    vehicle = _seed_vehicle(db_session, reg="GJ01DX1002")

    # Ingest telemetry with a DTC -> recorded as 'indication', NOT 'confirmed_fault'
    res = client.post(
        f"/api/v1/intelligence/vehicles/{vehicle.id}/telemetry",
        headers=admin_headers,
        json={
            "adapter_name": "obd_test",
            "odometer_km": 15000,
            "dtcs": [
                {
                    "dtc_code": "P0420",
                    "description": "Catalyst System Efficiency Below Threshold",
                    "severity": "medium",
                }
            ],
        },
    )
    assert res.status_code == 201

    dash1 = client.get("/api/v1/intelligence/dashboard", headers=admin_headers).json()
    assert dash1["vehicles_with_indications"] == 1
    assert dash1["vehicles_with_confirmed_faults"] == 0
    dtc_id = dash1["active_dtcs"][0]["id"]
    assert dash1["active_dtcs"][0]["status"] == "indication"

    # Subsequent telemetry with empty dtcs list must NOT auto-clear existing DTCs
    client.post(
        f"/api/v1/intelligence/vehicles/{vehicle.id}/telemetry",
        headers=admin_headers,
        json={"adapter_name": "obd_test", "odometer_km": 15010, "dtcs": []},
    )
    dash2 = client.get("/api/v1/intelligence/dashboard", headers=admin_headers).json()
    assert len(dash2["active_dtcs"]) == 1

    # Human technician confirms fault, then resolves it
    confirm_res = client.patch(
        f"/api/v1/intelligence/dtcs/{dtc_id}",
        headers=admin_headers,
        json={"status": "confirmed_fault", "technician_notes": "Verified at workshop"},
    )
    assert confirm_res.status_code == 200
    assert confirm_res.json()["status"] == "confirmed_fault"

    resolve_res = client.patch(
        f"/api/v1/intelligence/dtcs/{dtc_id}",
        headers=admin_headers,
        json={"status": "resolved", "technician_notes": "Catalytic converter serviced"},
    )
    assert resolve_res.status_code == 200
    assert resolve_res.json()["status"] == "resolved"
    assert resolve_res.json()["resolved_at"] is not None


def test_fuel_efficiency_decimal_and_alert_acknowledge(
    client: TestClient, db_session: Session, seeded_users: dict
) -> None:
    admin_headers = _login(client, "admin.test@drivex.app", "AdminPass!123")
    vehicle = _seed_vehicle(db_session, reg="GJ01DX1003")

    # Add two fuel logs spanning 300 km and 20.0 L costing ₹2000
    db_session.add_all(
        [
            VehicleFuelExpense(
                vehicle_id=vehicle.id,
                expense_date=date(2026, 1, 10),
                quantity_liters=10.0,
                amount_inr=1000,
                odometer_km=12000,
                recorded_by_user_id=seeded_users["admin"].id,
            ),
            VehicleFuelExpense(
                vehicle_id=vehicle.id,
                expense_date=date(2026, 1, 20),
                quantity_liters=10.0,
                amount_inr=1000,
                odometer_km=12300,
                recorded_by_user_id=seeded_users["admin"].id,
            ),
        ]
    )
    db_session.commit()

    dash = client.get("/api/v1/intelligence/dashboard", headers=admin_headers).json()
    eff = dash["fuel_efficiency"][0]
    assert eff["distance_tracked_km"] == 300
    assert eff["km_per_liter"] == 15.0
    assert Decimal(eff["cost_per_km_inr"]) == Decimal("6.67")


def test_ai_business_assistant_rbac_scoping(
    client: TestClient, db_session: Session, seeded_users: dict
) -> None:
    admin_headers = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_headers = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    student_headers = _login(client, "student.test@drivex.app", "StudentPass!123")

    # Student cannot view fleet intelligence dashboard
    assert client.get("/api/v1/intelligence/dashboard", headers=student_headers).status_code == 403
    # Instructor can view dashboard
    assert client.get("/api/v1/intelligence/dashboard", headers=instr_headers).status_code == 200

    # Student asking about revenue/fleet gets student-scoped refusal
    st_res = client.post(
        "/api/v1/intelligence/assistant/query",
        headers=student_headers,
        json={"question": "Show me total school revenue and fleet alerts"},
    )
    assert st_res.status_code == 200
    assert st_res.json()["role_scope"] == "student"
    assert "total_revenue_collected" not in st_res.json()["data_grounded"]

    # Instructor asking about revenue does not receive financial totals
    in_res = client.post(
        "/api/v1/intelligence/assistant/query",
        headers=instr_headers,
        json={"question": "What is the total revenue and fleet health?"},
    )
    assert in_res.status_code == 200
    assert in_res.json()["role_scope"] == "instructor"
    assert "total_revenue_collected" not in in_res.json()["data_grounded"]

    # Admin receives grounded revenue summary
    ad_res = client.post(
        "/api/v1/intelligence/assistant/query",
        headers=admin_headers,
        json={"question": "What is the total revenue?"},
    )
    assert ad_res.status_code == 200
    assert ad_res.json()["role_scope"] == "admin"
    assert "total_revenue_collected" in ad_res.json()["data_grounded"]


def test_postgresql_and_production_config_validation() -> None:
    # Production environment must reject placeholder SECRET_KEY
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            SECRET_KEY="CHANGE_ME_TO_A_LONG_RANDOM_SECRET_KEY",
            DATABASE_URL="postgresql+psycopg://drivex:pass@db:5432/drivex",
        )

    # Valid production PostgreSQL configuration succeeds
    prod_settings = Settings(
        APP_ENV="production",
        SECRET_KEY="super-long-random-production-secret-key-for-drivex-testing",
        DATABASE_URL="postgresql+psycopg://drivex:pass@db:5432/drivex",
        REDIS_URL="redis://:pass@127.0.0.1:6379/0",
        CORS_ORIGINS="https://drivex.example.com",
    )
    assert prod_settings.DATABASE_URL.startswith("postgresql+psycopg://")
    assert prod_settings.cors_origins_list == ["https://drivex.example.com"]
    assert MockOBDIIAdapter().name == "mock_obd2_readonly"
