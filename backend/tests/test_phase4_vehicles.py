"""Phase 4 tests: vehicles, duplicates, documents, expiry, maintenance, assignments, expenses, and RBAC."""

from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import get_settings


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _car_payload(reg: str = "GJ01AB1234") -> dict:
    return {
        "registration_number": reg,
        "brand": "Maruti Suzuki",
        "model": "Swift",
        "manufacturing_year": 2024,
        "category": "car",
        "transmission_type": "manual",
        "fuel_type": "petrol",
        "seating_capacity": 4,
        "is_dual_control": True,
        "odometer_km": 12000,
    }


def test_vehicle_creation_duplicates_updates_and_rbac(
    client: TestClient, seeded_users: dict
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

    # Student and Instructor cannot create vehicles
    assert (
        client.post(
            "/api/v1/vehicles",
            json=_car_payload(),
            headers={"Authorization": f"Bearer {stud_tok}"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/vehicles",
            json=_car_payload(),
            headers={"Authorization": f"Bearer {instr_tok}"},
        ).status_code
        == 403
    )

    # Admin creates vehicle (normalized registration number)
    res = client.post(
        "/api/v1/vehicles",
        json=_car_payload("gj01 ab 1234"),
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert res.status_code == 201, res.text
    veh = res.json()
    assert veh["vehicle_code"].startswith("VEH-")
    assert veh["registration_number"] == "GJ01AB1234"

    # Duplicate registration blocked
    assert (
        client.post(
            "/api/v1/vehicles",
            json=_car_payload("GJ01AB1234"),
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 409
    )

    # Student blocked from reading fleet/vehicles
    assert (
        client.get("/api/v1/vehicles", headers={"Authorization": f"Bearer {stud_tok}"}).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/vehicles/{veh['id']}", headers={"Authorization": f"Bearer {stud_tok}"}
        ).status_code
        == 403
    )

    # Update status
    upd = client.patch(
        f"/api/v1/vehicles/{veh['id']}",
        json={"status": "unavailable", "odometer_km": 12500},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "unavailable"
    assert upd.json()["odometer_km"] == 12500


def test_vehicle_documents_and_expiry_tracking(
    client: TestClient, seeded_users: dict, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    get_settings.cache_clear()
    try:
        admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
        veh = client.post(
            "/api/v1/vehicles",
            json=_car_payload("GJ01XY9999"),
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).json()

        # Upload insurance expiring in 10 days
        soon = (date.today() + timedelta(days=10)).isoformat()
        doc_res = client.post(
            f"/api/v1/vehicles/{veh['id']}/documents",
            data={
                "doc_type": "insurance",
                "document_number": "POL-2026-01",
                "issue_date": date.today().isoformat(),
                "expiry_date": soon,
            },
            files={"file": ("insurance.pdf", b"%PDF-1.4 policy", "application/pdf")},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert doc_res.status_code == 201, doc_res.text
        doc_id = doc_res.json()["id"]

        # Download protected document
        dl = client.get(
            f"/api/v1/vehicles/{veh['id']}/documents/{doc_id}/download",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert dl.status_code == 200
        assert dl.content.startswith(b"%PDF-1.4")

        # Expiring documents endpoint returns it
        exp = client.get(
            "/api/v1/vehicles/documents/expiring?within_days=30",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert exp.status_code == 200
        assert any(d["id"] == doc_id for d in exp.json())
    finally:
        get_settings.cache_clear()


def test_maintenance_assignments_conflicts_and_expenses(
    client: TestClient, seeded_users: dict
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")

    # Car-only instructor
    inst = client.post(
        "/api/v1/instructors",
        json={
            "full_name": "Rohan Desai",
            "email": "rohan.fleet@drivex.app",
            "phone": "+919876588881",
            "licence_number": "GJ01-2022-555555",
            "licence_expiry": (date.today() + timedelta(days=365)).isoformat(),
            "qualified_vehicles": ["car"],
            "monthly_salary_inr": 28000,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    car = client.post(
        "/api/v1/vehicles",
        json=_car_payload("GJ01CAR001"),
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    scooter = client.post(
        "/api/v1/vehicles",
        json={
            "registration_number": "GJ01SC001",
            "brand": "Honda",
            "model": "Activa",
            "manufacturing_year": 2024,
            "category": "two_wheeler",
            "transmission_type": "automatic",
            "fuel_type": "petrol",
            "seating_capacity": 2,
            "is_dual_control": False,
            "odometer_km": 2000,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    # Qualification mismatch: car-only instructor cannot be assigned scooter
    assert (
        client.post(
            f"/api/v1/vehicles/{scooter['id']}/assignments",
            json={"instructor_id": inst["id"]},
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 400
    )

    # Maintenance in_progress sets vehicle status to maintenance -> blocks assignment
    maint = client.post(
        f"/api/v1/vehicles/{car['id']}/maintenance",
        json={
            "maintenance_type": "routine_service",
            "status": "in_progress",
            "service_date": date.today().isoformat(),
            "odometer_km": 12800,
            "description": "Clutch plate inspection",
            "cost_inr": 3500,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert maint.status_code == 201
    maint_id = maint.json()["id"]

    assert (
        client.post(
            f"/api/v1/vehicles/{car['id']}/assignments",
            json={"instructor_id": inst["id"]},
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 400
    )

    # Complete maintenance -> restores vehicle to active -> assignment succeeds
    comp = client.patch(
        f"/api/v1/vehicles/maintenance/{maint_id}",
        json={"status": "completed"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert comp.status_code == 200

    a1 = client.post(
        f"/api/v1/vehicles/{car['id']}/assignments",
        json={"instructor_id": inst["id"]},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert a1.status_code == 201
    assignment_id = a1.json()["id"]

    # Overlapping assignment blocked (409)
    assert (
        client.post(
            f"/api/v1/vehicles/{car['id']}/assignments",
            json={"instructor_id": inst["id"]},
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 409
    )

    # Ending assignment preserves history and allows new assignment
    end_res = client.patch(
        f"/api/v1/vehicles/assignments/{assignment_id}/end",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert end_res.status_code == 200
    assert end_res.json()["is_active"] is False

    # Fuel expense + transparent summary
    fuel = client.post(
        f"/api/v1/vehicles/{car['id']}/fuel",
        json={
            "expense_date": date.today().isoformat(),
            "quantity_liters": 15.5,
            "amount_inr": 1500,
            "odometer_km": 13000,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert fuel.status_code == 201

    detail = client.get(
        f"/api/v1/vehicles/{car['id']}",
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    assert detail["expense_summary"]["total_fuel_inr"] == 1500
    assert detail["expense_summary"]["total_maintenance_inr"] == 3500
    assert detail["expense_summary"]["total_expense_inr"] == 5000

    fleet = client.get(
        "/api/v1/vehicles/fleet-dashboard",
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    assert fleet["total_vehicles"] == 2
    assert fleet["total_fleet_expense_inr"] == 5000
