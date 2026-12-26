"""Phase 3 tests: instructors, duplicates, availability, leaves, attendance, assignments, salaries, and RBAC."""

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _instructor_payload(
    email: str = "instructor.test@drivex.app",
    phone: str = "+919876590001",
    licence: str = "GJ01-2020-0011223",
    vehicles: list[str] | None = None,
) -> dict:
    return {
        "full_name": "Vikram Mehta",
        "email": email,
        "phone": phone,
        "licence_number": licence,
        "licence_expiry": (date.today() + timedelta(days=365)).isoformat(),
        "qualified_vehicles": vehicles or ["car"],
        "monthly_salary_inr": 30000,
        "specialization": "Dual-Control Highway & City",
    }


def test_instructor_creation_duplicates_updates_and_rbac(
    client: TestClient, seeded_users: dict
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

    # Student and Instructor cannot create instructors
    assert (
        client.post(
            "/api/v1/instructors",
            json=_instructor_payload(),
            headers={"Authorization": f"Bearer {stud_tok}"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/instructors",
            json=_instructor_payload(),
            headers={"Authorization": f"Bearer {instr_tok}"},
        ).status_code
        == 403
    )

    # Admin creates instructor (auto-links to seeded instructor.test@drivex.app)
    res = client.post(
        "/api/v1/instructors",
        json=_instructor_payload(),
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert res.status_code == 201, res.text
    inst = res.json()
    assert inst["instructor_code"].startswith("INST-")
    assert inst["user_id"] == seeded_users["instructor"].id

    # Duplicate email, phone, or licence blocked
    assert (
        client.post(
            "/api/v1/instructors",
            json=_instructor_payload(email="instructor.test@drivex.app", phone="+919876590099", licence="GJ01-999"),
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/instructors",
            json=_instructor_payload(email="other.inst@drivex.app", phone="+919876590001", licence="GJ01-999"),
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/instructors",
            json=_instructor_payload(email="other.inst@drivex.app", phone="+919876590088", licence="GJ01-2020-0011223"),
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 409
    )

    # Student cannot view instructor records or list
    assert (
        client.get("/api/v1/instructors", headers={"Authorization": f"Bearer {stud_tok}"}).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/instructors/{inst['id']}",
            headers={"Authorization": f"Bearer {stud_tok}"},
        ).status_code
        == 403
    )

    # Instructor can self-update permitted fields
    self_upd = client.patch(
        f"/api/v1/instructors/{inst['id']}/self",
        json={"specialization": "Parking & Hill Start"},
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert self_upd.status_code == 200
    assert self_upd.json()["specialization"] == "Parking & Hill Start"

    # Admin can deactivate instructor
    deact = client.patch(
        f"/api/v1/instructors/{inst['id']}",
        json={"employment_status": "inactive"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert deact.status_code == 200
    assert deact.json()["employment_status"] == "inactive"


def test_availability_leaves_and_attendance(client: TestClient, seeded_users: dict) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")

    inst = client.post(
        "/api/v1/instructors",
        json=_instructor_payload(),
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    # Default 7-day availability seeded
    avail = client.get(
        f"/api/v1/instructors/{inst['id']}/availability",
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert avail.status_code == 200
    assert len(avail.json()) == 7

    # Invalid working hours rejected
    bad_avail = client.put(
        f"/api/v1/instructors/{inst['id']}/availability",
        json=[
            {
                "day_of_week": 0,
                "is_working_day": True,
                "start_time": "18:00:00",
                "end_time": "09:00:00",
            }
        ],
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert bad_avail.status_code == 400

    # Leave request & overlap check & Admin approval
    start_d = (date.today() + timedelta(days=5)).isoformat()
    end_d = (date.today() + timedelta(days=6)).isoformat()
    lv = client.post(
        f"/api/v1/instructors/{inst['id']}/leaves",
        json={"start_date": start_d, "end_date": end_d, "reason": "Family event"},
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert lv.status_code == 201
    leave_id = lv.json()["id"]

    # Overlapping leave blocked
    assert (
        client.post(
            f"/api/v1/instructors/{inst['id']}/leaves",
            json={"start_date": start_d, "end_date": end_d, "reason": "Duplicate"},
            headers={"Authorization": f"Bearer {instr_tok}"},
        ).status_code
        == 409
    )

    # Admin approves leave
    rev = client.patch(
        f"/api/v1/instructors/leaves/{leave_id}/review",
        json={"status": "approved"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "approved"

    # Attendance check-in & check-out + monthly summary
    ci = client.post(
        f"/api/v1/instructors/{inst['id']}/attendance/check-in",
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert ci.status_code == 200
    assert ci.json()["check_in_at"] is not None

    co = client.post(
        f"/api/v1/instructors/{inst['id']}/attendance/check-out",
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert co.status_code == 200
    assert co.json()["check_out_at"] is not None

    month_str = date.today().strftime("%Y-%m")
    att_rep = client.get(
        f"/api/v1/instructors/{inst['id']}/attendance?month={month_str}",
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert att_rep.status_code == 200
    assert att_rep.json()["present_days"] == 1


def test_student_assignment_vehicle_validation_and_salaries(
    client: TestClient, seeded_users: dict
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")

    # Car-only instructor
    inst1 = client.post(
        "/api/v1/instructors",
        json=_instructor_payload(vehicles=["car"]),
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    inst2 = client.post(
        "/api/v1/instructors",
        json=_instructor_payload(
            email="inst2@drivex.app",
            phone="+919876590002",
            licence="GJ01-2021-0099887",
            vehicles=["car", "two_wheeler"],
        ),
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    student = client.post(
        "/api/v1/students",
        json={
            "full_name": "Karan Joshi",
            "email": "karan@drivex.app",
            "phone": "+919876544444",
            "emergency_contact_name": "Suresh Joshi",
            "emergency_contact_phone": "+919876544445",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    # Assigning two_wheeler to car-only instructor fails
    bad_assign = client.post(
        f"/api/v1/instructors/{inst1['id']}/assign-student",
        json={"student_id": student["id"], "vehicle_category": "two_wheeler"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert bad_assign.status_code == 400

    # Assign car to inst1 -> then reassign car to inst2
    a1 = client.post(
        f"/api/v1/instructors/{inst1['id']}/assign-student",
        json={"student_id": student["id"], "vehicle_category": "car"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert a1.status_code == 201

    a2 = client.post(
        f"/api/v1/instructors/{inst2['id']}/assign-student",
        json={"student_id": student["id"], "vehicle_category": "car"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert a2.status_code == 201

    # inst1 active list should now be empty after reassignment
    inst1_students = client.get(
        f"/api/v1/instructors/{inst1['id']}/students",
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert inst1_students.status_code == 200
    assert len(inst1_students.json()) == 0

    # Salary creation, duplicate prevention, mark paid, and monthly payout report
    sal = client.post(
        f"/api/v1/instructors/{inst1['id']}/salaries",
        json={"salary_month": "2026-12", "bonus_inr": 2000, "deductions_inr": 500},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert sal.status_code == 201
    assert sal.json()["net_payable_inr"] == 31500
    salary_id = sal.json()["id"]

    assert (
        client.post(
            f"/api/v1/instructors/{inst1['id']}/salaries",
            json={"salary_month": "2026-12"},
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 409
    )

    paid = client.patch(
        f"/api/v1/instructors/salaries/{salary_id}/pay",
        json={"payment_reference": "NEFT-2026-1201"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"

    rep = client.get(
        "/api/v1/instructors/reports/payouts?month=2026-12",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert rep.status_code == 200
    assert rep.json()["total_paid_inr"] == 31500
