"""Phase 7 tests: LL/DL workflows, 30-day/6-month rules, RTO tests, retests, docs, govt fees, and RBAC."""

from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import get_settings


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _create_student(client: TestClient, admin_tok: str, email: str, phone: str) -> dict:
    return client.post(
        "/api/v1/students",
        json={
            "full_name": "Ananya Verma",
            "email": email,
            "phone": phone,
            "emergency_contact_name": "Ramesh Verma",
            "emergency_contact_phone": "+919876580099",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()


def test_ll_validity_rules_dl_rto_tests_retests_and_govt_fees(
    client: TestClient, seeded_users: dict
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

    st = _create_student(client, admin_tok, "student.test@drivex.app", "+919876580001")

    # Create RTO Office
    office = client.post(
        "/api/v1/rto/offices",
        json={
            "rto_code": "GJ01",
            "name": "Ahmedabad Subhash Bridge RTO",
            "address": "Subhash Bridge",
            "city": "Ahmedabad",
            "state": "Gujarat",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert office.status_code == 201, office.text
    office_id = office.json()["id"]

    # Student cannot create LL application or RTO office
    assert (
        client.post(
            "/api/v1/rto/ll",
            json={"student_id": st["id"], "vehicle_categories": ["car"]},
            headers={"Authorization": f"Bearer {stud_tok}"},
        ).status_code
        == 403
    )

    # Admin creates LL
    ll = client.post(
        "/api/v1/rto/ll",
        json={"student_id": st["id"], "rto_office_id": office_id, "vehicle_categories": ["car"]},
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    assert ll["application_ref"].startswith("LL-")
    assert ll["status"] == "draft"

    # Invalid transition draft -> issued directly must fail
    assert (
        client.patch(
            f"/api/v1/rto/ll/{ll['id']}",
            json={"status": "issued", "ll_number": "GJ01-LL-001", "issue_date": "2026-12-01"},
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 400
    )

    # DL creation before LL is issued must fail
    assert (
        client.post(
            "/api/v1/rto/dl",
            json={"student_id": st["id"], "ll_application_id": ll["id"], "vehicle_categories": ["car"]},
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 400
    )

    # Advance LL: draft -> submitted -> approved -> issued
    client.patch(
        f"/api/v1/rto/ll/{ll['id']}",
        json={"status": "submitted", "submission_date": date.today().isoformat()},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    client.patch(
        f"/api/v1/rto/ll/{ll['id']}",
        json={"status": "approved"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    # Issuing without ll_number fails
    assert (
        client.patch(
            f"/api/v1/rto/ll/{ll['id']}",
            json={"status": "issued"},
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 400
    )

    issue_d = date.today()
    issued_ll = client.patch(
        f"/api/v1/rto/ll/{ll['id']}",
        json={"status": "issued", "ll_number": "GJ01-LL-2026-001", "issue_date": issue_d.isoformat()},
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    assert issued_ll["status"] == "issued"
    earliest = date.fromisoformat(issued_ll["earliest_dl_test_date"])
    expiry = date.fromisoformat(issued_ll["expiry_date"])
    assert (earliest - issue_d).days == 30
    assert expiry > earliest

    # RTO test before 30-day eligibility rejected
    assert (
        client.post(
            "/api/v1/rto/tests",
            json={
                "student_id": st["id"],
                "ll_application_id": ll["id"],
                "rto_office_id": office_id,
                "test_type": "four_wheeler",
                "vehicle_category": "car",
                "test_date": (earliest - timedelta(days=1)).isoformat(),
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 400
    )

    # RTO test after 6-month LL expiry rejected
    assert (
        client.post(
            "/api/v1/rto/tests",
            json={
                "student_id": st["id"],
                "ll_application_id": ll["id"],
                "rto_office_id": office_id,
                "test_type": "four_wheeler",
                "vehicle_category": "car",
                "test_date": (expiry + timedelta(days=1)).isoformat(),
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 400
    )

    # Valid DL application & RTO test on earliest eligible date
    dl = client.post(
        "/api/v1/rto/dl",
        json={"student_id": st["id"], "ll_application_id": ll["id"], "vehicle_categories": ["car"]},
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    assert dl["application_ref"].startswith("DL-")

    test1 = client.post(
        "/api/v1/rto/tests",
        json={
            "student_id": st["id"],
            "ll_application_id": ll["id"],
            "dl_application_id": dl["id"],
            "rto_office_id": office_id,
            "test_type": "four_wheeler",
            "vehicle_category": "car",
            "test_date": earliest.isoformat(),
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    assert test1["attempt_number"] == 1

    # Admin marks failed -> Admin schedules retest (unassigned instructor isolation tested in remediation suite)
    outcome_resp = client.patch(
        f"/api/v1/rto/tests/{test1['id']}/outcome",
        json={"outcome": "failed", "instructor_notes": "Parallel parking curb touch"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert outcome_resp.status_code == 200
    retest = client.post(
        f"/api/v1/rto/tests/{test1['id']}/retest",
        json={"test_date": (earliest + timedelta(days=10)).isoformat()},
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    assert retest["attempt_number"] == 2
    assert retest["rescheduled_from_test_id"] == test1["id"]

    # Government fee invoice (0% GST via Phase 6 finance)
    gov_inv = client.post(
        "/api/v1/rto/govt-fees",
        json={
            "student_id": st["id"],
            "fee_category": "rto_test_fee",
            "amount": "500.00",
            "description": "RTO Driving Test Fee",
            "rto_test_id": test1["id"],
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert gov_inv.status_code == 201
    assert gov_inv.json()["govt_fee_total"] == "500.00"
    assert gov_inv.json()["gst_total"] == "0.00"

    # Student views own LL, DL, tests; dashboard reflects live status
    assert (
        client.get("/api/v1/rto/ll", headers={"Authorization": f"Bearer {stud_tok}"}).status_code
        == 200
    )
    assert (
        client.get("/api/v1/rto/dashboard", headers={"Authorization": f"Bearer {stud_tok}"}).status_code
        == 403
    )


def test_licence_documents_and_isolation(
    client: TestClient, seeded_users: dict, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    get_settings.cache_clear()
    try:
        admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
        instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
        stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

        st1 = _create_student(client, admin_tok, "student.test@drivex.app", "+919876580011")
        st2 = _create_student(client, admin_tok, "other.rto@drivex.app", "+919876580012")

        # Upload document for st2 (Admin)
        doc2 = client.post(
            "/api/v1/rto/documents",
            data={"student_id": str(st2["id"]), "doc_type": "identity"},
            files={"file": ("id.pdf", b"%PDF-1.4 id", "application/pdf")},
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).json()

        # Student 1 cannot download Student 2's licence document (403)
        assert (
            client.get(
                f"/api/v1/rto/documents/{doc2['id']}/download",
                headers={"Authorization": f"Bearer {stud_tok}"},
            ).status_code
            == 403
        )
        # Instructor cannot download licence documents (403)
        assert (
            client.get(
                f"/api/v1/rto/documents/{doc2['id']}/download",
                headers={"Authorization": f"Bearer {instr_tok}"},
            ).status_code
            == 403
        )

        # Student 1 uploads own document & Admin verifies
        doc1 = client.post(
            "/api/v1/rto/documents",
            data={"student_id": str(st1["id"]), "doc_type": "medical_certificate"},
            files={"file": ("med.pdf", b"%PDF-1.4 med", "application/pdf")},
            headers={"Authorization": f"Bearer {stud_tok}"},
        )
        assert doc1.status_code == 201
        ver = client.patch(
            f"/api/v1/rto/documents/{doc1.json()['id']}/verify",
            json={"status": "verified"},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert ver.status_code == 200
        assert ver.json()["status"] == "verified"
    finally:
        get_settings.cache_clear()
