"""Tests for Phases A-F: Document Queue, Reminders, GST Invoice, Incidents, Licence Expiries & Exam Analytics."""

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.course import VehicleCategory
from app.models.finance import Invoice, InvoiceItem, InvoiceItemType, InvoiceStatus
from app.models.progress import TheoryTest
from app.models.rto import LLStatus, LearnerLicenceApplication, RTOOffice, RTOTest, RTOTestOutcome
from app.models.student import Student, StudentStatus
from app.models.vehicle import FuelType, TransmissionType, Vehicle, VehicleStatus


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_phases_a_to_f_end_to_end(client: TestClient, db_session: Session, seeded_users) -> None:
    admin_h = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_h = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stu_h = _login(client, "student.test@drivex.app", "StudentPass!123")

    today = date.today()
    st = Student(
        user_id=seeded_users["student"].id,
        student_code="REM-STU-1",
        qr_token="rem-qr-1",
        full_name="Phase Test Student",
        email=seeded_users["student"].email,
        phone="9876543210",
        emergency_contact_name="Parent",
        emergency_contact_phone="9876543211",
        status=StudentStatus.ACTIVE,
    )
    veh = Vehicle(
        vehicle_code="REM-VEH-1",
        registration_number="MH12REM001",
        brand="Maruti",
        model="Swift",
        manufacturing_year=2024,
        category=VehicleCategory.CAR,
        transmission_type=TransmissionType.MANUAL,
        fuel_type=FuelType.PETROL,
        seating_capacity=5,
        status=VehicleStatus.ACTIVE,
    )
    off = RTOOffice(
        rto_code="REM-MH12",
        name="Pune Test RTO",
        address="Test Road",
        city="Pune",
        state="Maharashtra",
        is_active=True,
    )
    db_session.add_all([st, veh, off])
    db_session.flush()

    # Phase A: Student uploads document -> appears in queue -> Admin verifies
    up = client.post(
        f"/api/v1/students/{st.id}/documents",
        data={"doc_type": "id_proof"},
        files={"file": ("id.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32, "image/png")},
        headers=stu_h,
    )
    assert up.status_code == 201, up.text
    assert len(client.get("/api/v1/students/me/documents", headers=stu_h).json()) == 1
    assert len(client.get("/api/v1/students/documents/queue?status=pending", headers=admin_h).json()) == 1

    # Phase C: GST Invoice summary (Admin & owning student allowed, instructor blocked)
    inv = Invoice(
        invoice_number="REM-INV-001",
        student_id=st.id,
        invoice_date=today,
        status=InvoiceStatus.ISSUED,
        subtotal_tuition=Decimal("1000.00"),
        gst_total=Decimal("180.00"),
        total_amount=Decimal("1180.00"),
        amount_paid=Decimal("0.00"),
        balance_due=Decimal("1180.00"),
    )
    db_session.add(inv)
    db_session.flush()
    db_session.add(
        InvoiceItem(
            invoice_id=inv.id,
            item_type=InvoiceItemType.TUITION,
            description="Course",
            quantity=1,
            unit_price=Decimal("1000.00"),
            tax_rate_percent=Decimal("18.00"),
            tax_amount=Decimal("180.00"),
            line_total=Decimal("1180.00"),
        )
    )
    db_session.flush()

    gst_resp = client.get(f"/api/v1/finance/invoices/{inv.id}/gst-summary", headers=stu_h)
    assert gst_resp.status_code == 200
    assert gst_resp.json()["tax_breakdown"]["cgst_amount"] == "90.00"
    assert gst_resp.json()["tax_breakdown"]["sgst_amount"] == "90.00"
    assert client.get(f"/api/v1/finance/invoices/{inv.id}/gst-summary", headers=instr_h).status_code == 403

    # Phase D: Vehicle breakdown reporting -> vehicle marked unavailable -> Admin resolves
    inc = client.post(
        f"/api/v1/vehicles/{veh.id}/incidents",
        data={
            "incident_date": today.isoformat(),
            "severity": "high",
            "description": "Clutch cable snapped during training",
            "mark_unavailable": "true",
        },
        headers=instr_h,
    )
    assert inc.status_code == 201, inc.text
    inc_id = inc.json()["id"]
    db_session.refresh(veh)
    assert veh.status == VehicleStatus.UNAVAILABLE

    res_inc = client.patch(
        f"/api/v1/vehicles/incidents/{inc_id}",
        json={"status": "resolved", "repair_cost_inr": 2500, "restore_active": True},
        headers=admin_h,
    )
    assert res_inc.status_code == 200
    assert res_inc.json()["vehicle_status"] == "active"

    # Phase E & B: Expiring LL + Reminder sweep deduplication
    ll = LearnerLicenceApplication(
        application_ref="REM-LL-001",
        student_id=st.id,
        rto_office_id=off.id,
        vehicle_categories=["car"],
        status=LLStatus.ISSUED,
        ll_number="REM-LL-NUM-1",
        issue_date=today - timedelta(days=170),
        expiry_date=today + timedelta(days=10),
    )
    db_session.add(ll)
    db_session.flush()

    exp_resp = client.get("/api/v1/rto/expiries?within_days=30", headers=admin_h)
    assert exp_resp.status_code == 200
    assert exp_resp.json()["expiring_soon_count"] == 1
    assert client.get("/api/v1/rto/expiries", headers=stu_h).status_code == 403

    sweep1 = client.post("/api/v1/admin/reminders/run", headers=admin_h)
    assert sweep1.status_code == 200
    assert sweep1.json()["payment_reminders"] >= 1
    assert sweep1.json()["licence_expiry_reminders"] >= 1

    # Second sweep same day sends 0 duplicates
    sweep2 = client.post("/api/v1/admin/reminders/run", headers=admin_h)
    assert sweep2.status_code == 200
    assert sweep2.json()["payment_reminders"] == 0
    assert sweep2.json()["licence_expiry_reminders"] == 0

    # Phase F: Exam pass percentage analytics
    db_session.add(
        TheoryTest(
            student_id=st.id,
            test_date=today,
            question_count=20,
            correct_answers=18,
            score_percent=Decimal("90.00"),
            passing_threshold_percent=Decimal("60.00"),
            passed=True,
        )
    )
    db_session.add(
        RTOTest(
            booking_ref="REM-TEST-1",
            student_id=st.id,
            ll_application_id=ll.id,
            rto_office_id=off.id,
            test_type="four_wheeler",
            vehicle_category=VehicleCategory.CAR,
            test_date=today,
            attempt_number=1,
            outcome=RTOTestOutcome.PASSED,
        )
    )
    db_session.commit()

    exams = client.get("/api/v1/dashboards/exams/analytics", headers=admin_h)
    assert exams.status_code == 200
    assert exams.json()["theory_pass_percent"] == 100.0
    assert exams.json()["practical_pass_percent"] == 100.0
    assert client.get("/api/v1/dashboards/exams/analytics", headers=stu_h).status_code == 403
