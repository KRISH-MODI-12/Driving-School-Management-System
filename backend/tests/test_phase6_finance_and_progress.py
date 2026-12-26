"""Phase 6 tests: Decimal invoicing, GST/govt separation, payments, refunds, adjustments, extra lessons, progress, and RBAC."""

from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _create_student_and_enrollment(client: TestClient, admin_tok: str) -> tuple[dict, dict]:
    courses = {
        c["code"]: c
        for c in client.get("/api/v1/courses", headers={"Authorization": f"Bearer {admin_tok}"}).json()
    }
    st = client.post(
        "/api/v1/students",
        json={
            "full_name": "Meera Nair",
            "email": "student.test@drivex.app",
            "phone": "+919876570001",
            "emergency_contact_name": "Suresh Nair",
            "emergency_contact_phone": "+919876570002",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    enr = client.post(
        f"/api/v1/students/{st['id']}/enrollments",
        json={"course_id": courses["CAR_LICENCE"]["id"]},
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    return st, enr


def test_invoicing_gst_govt_separation_payments_refunds_and_rbac(
    client: TestClient, seeded_users: dict
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

    st, enr = _create_student_and_enrollment(client, admin_tok)

    # Other student for isolation check
    st_other = client.post(
        "/api/v1/students",
        json={
            "full_name": "Other Student",
            "email": "other.fin@drivex.app",
            "phone": "+919876570099",
            "emergency_contact_name": "Parent",
            "emergency_contact_phone": "+919876570098",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    # Create itemized invoice: Tuition ₹7,500 @ 18% GST (= ₹1,350) + Govt Fee ₹3,000 (0% GST) - Discount ₹500
    inv_res = client.post(
        "/api/v1/finance/invoices",
        json={
            "student_id": st["id"],
            "enrollment_id": enr["id"],
            "items": [
                {
                    "item_type": "tuition",
                    "description": "Car Learner Tuition",
                    "quantity": 1,
                    "unit_price": "7500.00",
                    "tax_rate_percent": "18.00",
                },
                {
                    "item_type": "govt_fee",
                    "description": "RTO Licence & Test Fee",
                    "quantity": 1,
                    "unit_price": "3000.00",
                    "tax_rate_percent": "18.00",  # Must be forced to 0% for govt_fee
                },
                {
                    "item_type": "discount",
                    "description": "Early Bird",
                    "quantity": 1,
                    "unit_price": "500.00",
                    "tax_rate_percent": "0.00",
                },
            ],
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert inv_res.status_code == 201, inv_res.text
    inv = inv_res.json()
    assert inv["subtotal_tuition"] == "7500.00"
    assert inv["gst_total"] == "1350.00"
    assert inv["govt_fee_total"] == "3000.00"
    assert inv["discount_total"] == "500.00"
    assert inv["total_amount"] == "11350.00"
    assert inv["balance_due"] == "11350.00"

    # RBAC: Instructor blocked from finance; Student can view own invoice, blocked from other's
    assert (
        client.get("/api/v1/finance/invoices", headers={"Authorization": f"Bearer {instr_tok}"}).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/finance/invoices/{inv['id']}", headers={"Authorization": f"Bearer {stud_tok}"}
        ).status_code
        == 200
    )

    other_inv = client.post(
        "/api/v1/finance/invoices",
        json={
            "student_id": st_other["id"],
            "items": [
                {
                    "item_type": "tuition",
                    "description": "Two-Wheeler",
                    "quantity": 1,
                    "unit_price": "3500.00",
                    "tax_rate_percent": "0.00",
                }
            ],
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    assert (
        client.get(
            f"/api/v1/finance/invoices/{other_inv['id']}",
            headers={"Authorization": f"Bearer {stud_tok}"},
        ).status_code
        == 403
    )

    # Partial payment ₹5,000
    p1 = client.post(
        "/api/v1/finance/payments",
        json={
            "invoice_id": inv["id"],
            "amount": "5000.00",
            "payment_method": "upi",
            "reference_number": "UPI-TXN-1001",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert p1.status_code == 201, p1.text
    pay1_id = p1.json()["id"]

    # Duplicate reference blocked (409)
    assert (
        client.post(
            "/api/v1/finance/payments",
            json={
                "invoice_id": inv["id"],
                "amount": "1000.00",
                "payment_method": "upi",
                "reference_number": "UPI-TXN-1001",
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 409
    )

    inv_after_p1 = client.get(
        f"/api/v1/finance/invoices/{inv['id']}", headers={"Authorization": f"Bearer {admin_tok}"}
    ).json()
    assert inv_after_p1["status"] == "partially_paid"
    assert inv_after_p1["balance_due"] == "6350.00"

    # Full remaining payment ₹6,350 -> status becomes paid
    p2 = client.post(
        "/api/v1/finance/payments",
        json={
            "invoice_id": inv["id"],
            "amount": "6350.00",
            "payment_method": "card",
            "reference_number": "CARD-TXN-1002",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert p2.status_code == 201
    inv_paid = client.get(
        f"/api/v1/finance/invoices/{inv['id']}", headers={"Authorization": f"Bearer {admin_tok}"}
    ).json()
    assert inv_paid["status"] == "paid"
    assert inv_paid["balance_due"] == "0.00"

    # Refund ₹1,000 against payment 1 -> balance_due becomes ₹1,000.00, status partially_paid
    rf = client.post(
        "/api/v1/finance/refunds",
        json={"payment_id": pay1_id, "amount": "1000.00", "reason": "Partial adjustment"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert rf.status_code == 201

    # Finance dashboard totals
    dash = client.get(
        "/api/v1/finance/dashboard", headers={"Authorization": f"Bearer {admin_tok}"}
    ).json()
    assert dash["total_revenue_collected"] == "10350.00"
    assert dash["total_refunds"] == "1000.00"
    assert dash["outstanding_receivables"] == "4500.00"  # 1000 on st + 3500 on st_other


def test_cancellation_adjustment_extra_lessons_and_progress(
    client: TestClient, seeded_users: dict
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

    st, enr = _create_student_and_enrollment(client, admin_tok)

    inst = client.post(
        "/api/v1/instructors",
        json={
            "full_name": "Coach Rao",
            "email": "instructor.test@drivex.app",
            "phone": "+919876570010",
            "licence_number": "GJ01-2020-777777",
            "licence_expiry": (date.today() + timedelta(days=365)).isoformat(),
            "qualified_vehicles": ["car"],
            "monthly_salary_inr": 30000,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    client.put(
        f"/api/v1/instructors/{inst['id']}/availability",
        json=[
            {"day_of_week": d, "is_working_day": True, "start_time": "00:00:00", "end_time": "23:59:00"}
            for d in range(7)
        ],
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    car = client.post(
        "/api/v1/vehicles",
        json={
            "registration_number": "GJ01FN0001",
            "brand": "Tata",
            "model": "Altroz",
            "manufacturing_year": 2024,
            "category": "car",
            "transmission_type": "manual",
            "fuel_type": "petrol",
            "seating_capacity": 4,
            "is_dual_control": True,
            "odometer_km": 500,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    # Create & cancel a booking at a deterministic daytime slot (10:00 IST) -> apply cancellation charge adjustment
    from zoneinfo import ZoneInfo

    ist_daytime = (
        (datetime.now(ZoneInfo("Asia/Kolkata")) + timedelta(days=2))
        .replace(hour=10, minute=0, second=0, microsecond=0)
        .isoformat()
    )
    bk = client.post(
        "/api/v1/bookings",
        json={
            "student_id": st["id"],
            "enrollment_id": enr["id"],
            "instructor_id": inst["id"],
            "vehicle_id": car["id"],
            "start_time": ist_daytime,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    client.post(
        f"/api/v1/bookings/{bk['id']}/cancel",
        json={"reason": "No show"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )

    inv = client.post(
        "/api/v1/finance/invoices",
        json={
            "student_id": st["id"],
            "enrollment_id": enr["id"],
            "items": [
                {
                    "item_type": "tuition",
                    "description": "Car + Licence",
                    "quantity": 1,
                    "unit_price": "10500.00",
                    "tax_rate_percent": "0.00",
                }
            ],
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    adj = client.post(
        "/api/v1/finance/adjustments",
        json={
            "invoice_id": inv["id"],
            "booking_id": bk["id"],
            "adjustment_type": "cancellation_charge",
            "amount": "250.00",
            "reason": "Late cancellation (<3h)",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert adj.status_code == 201
    inv_adj = client.get(
        f"/api/v1/finance/invoices/{inv['id']}", headers={"Authorization": f"Bearer {admin_tok}"}
    ).json()
    assert inv_adj["total_amount"] == "10750.00"
    assert inv_adj["adjustment_total"] == "250.00"

    # Additional lessons purchase updates allocated lessons (20 -> 23)
    extra = client.post(
        "/api/v1/finance/additional-lessons",
        json={
            "student_id": st["id"],
            "enrollment_id": enr["id"],
            "lessons_count": 3,
            "price_per_lesson": "700.00",
            "create_invoice": True,
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert extra.status_code == 201
    prof = client.get(
        f"/api/v1/students/{st['id']}", headers={"Authorization": f"Bearer {admin_tok}"}
    ).json()
    assert prof["attendance_summary"]["total_lessons_allocated"] == 23

    # Driving skill assessments (history preserved) & theory test
    a1 = client.post(
        "/api/v1/progress/assessments",
        json={
            "student_id": st["id"],
            "skill_name": "Hill start",
            "rating": "learning",
            "notes": "Needs smoother clutch release",
        },
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert a1.status_code == 201
    a2 = client.post(
        "/api/v1/progress/assessments",
        json={
            "student_id": st["id"],
            "skill_name": "Hill start",
            "rating": "competent",
            "notes": "Clean hill hold",
        },
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert a2.status_code == 201

    tt = client.post(
        "/api/v1/progress/theory-tests",
        json={"student_id": st["id"], "question_count": 30, "correct_answers": 25},
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert tt.status_code == 201
    assert tt.json()["passed"] is True
    assert tt.json()["score_percent"] == "83.33"

    # Student views own progress
    prog = client.get(
        f"/api/v1/progress/students/{st['id']}", headers={"Authorization": f"Bearer {stud_tok}"}
    )
    assert prog.status_code == 200
    assert prog.json()["latest_skills"]["Hill start"]["rating"] == "competent"
    assert len(prog.json()["assessment_history"]) == 2
