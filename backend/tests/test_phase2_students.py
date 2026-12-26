"""Phase 2 tests: students, duplicates, profiles, enquiries, courses, enrollments, documents, and QR IDs."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import get_settings


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _student_payload(email: str = "aarav@drivex.app", phone: str = "+919876500001") -> dict:
    return {
        "full_name": "Aarav Sharma",
        "email": email,
        "phone": phone,
        "date_of_birth": "2002-05-14",
        "address": "MG Road, Ahmedabad",
        "emergency_contact_name": "Rajesh Sharma",
        "emergency_contact_phone": "+919876500009",
        "emergency_contact_relation": "Father",
    }


def test_courses_seeded_with_business_rules(client: TestClient, seeded_users: dict) -> None:
    tok = _login(client, "student.test@drivex.app", "StudentPass!123")
    resp = client.get("/api/v1/courses", headers={"Authorization": f"Bearer {tok}"})
    assert resp.status_code == 200, resp.text
    courses = {c["code"]: c for c in resp.json()}
    assert set(courses.keys()) == {"TWO_WHEELER", "CAR_LEARNER", "CAR_LICENCE", "REFRESHER"}
    assert courses["TWO_WHEELER"]["base_fee_inr"] == 3500
    assert courses["TWO_WHEELER"]["lessons_count"] == 10
    assert courses["CAR_LEARNER"]["base_fee_inr"] == 7500
    assert courses["CAR_LEARNER"]["lessons_count"] == 20
    assert courses["CAR_LICENCE"]["base_fee_inr"] == 10500
    assert courses["CAR_LICENCE"]["includes_rto"] is True
    assert courses["REFRESHER"]["base_fee_inr"] == 700


def test_student_creation_duplicate_prevention_profile_and_update(
    client: TestClient, seeded_users: dict
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

    # Student cannot create students (403)
    forbid = client.post(
        "/api/v1/students",
        json=_student_payload(),
        headers={"Authorization": f"Bearer {stud_tok}"},
    )
    assert forbid.status_code == 403

    # Instructor cannot create students (403)
    assert (
        client.post(
            "/api/v1/students",
            json=_student_payload(),
            headers={"Authorization": f"Bearer {instr_tok}"},
        ).status_code
        == 403
    )

    # Admin creates student
    create_resp = client.post(
        "/api/v1/students",
        json=_student_payload(),
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert create_resp.status_code == 201, create_resp.text
    student = create_resp.json()
    assert student["student_code"].startswith("DX-")
    assert student["status"] == "active"

    # Duplicate email or phone blocked with 409
    dup_email = client.post(
        "/api/v1/students",
        json=_student_payload(email="aarav@drivex.app", phone="+919999900001"),
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert dup_email.status_code == 409

    dup_phone = client.post(
        "/api/v1/students",
        json=_student_payload(email="other@drivex.app", phone="+919876500001"),
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert dup_phone.status_code == 409

    # Search & pagination (Admin sees all; unassigned instructor isolation tested in remediation suite)
    list_resp = client.get(
        "/api/v1/students?search=Aarav&page=1&page_size=10",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    # Profile retrieval (allowed for admin/instructor, blocked for unrelated student)
    assert (
        client.get(
            f"/api/v1/students/{student['id']}",
            headers={"Authorization": f"Bearer {stud_tok}"},
        ).status_code
        == 403
    )
    prof_resp = client.get(
        f"/api/v1/students/{student['id']}",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert prof_resp.status_code == 200
    assert prof_resp.json()["student"]["student_code"] == student["student_code"]

    # Update student status
    patch_resp = client.patch(
        f"/api/v1/students/{student['id']}",
        json={"status": "completed", "address": "Navrangpura, Ahmedabad"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "completed"


def test_enquiry_creation_and_conversion(client: TestClient, seeded_users: dict) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")

    courses = client.get("/api/v1/courses", headers={"Authorization": f"Bearer {admin_tok}"}).json()
    car_course_id = next(c["id"] for c in courses if c["code"] == "CAR_LEARNER")

    enq_resp = client.post(
        "/api/v1/enquiries",
        json={
            "full_name": "Priya Patel",
            "phone": "+919876511111",
            "interested_course_id": car_course_id,
            "follow_up_date": "2026-12-30",
            "source": "Walk-in",
        },
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert enq_resp.status_code == 201, enq_resp.text
    enq = enq_resp.json()

    # Instructor cannot convert enquiry (admin only)
    assert (
        client.post(
            f"/api/v1/enquiries/{enq['id']}/convert",
            json={
                "email": "priya@drivex.app",
                "emergency_contact_name": "Meena Patel",
                "emergency_contact_phone": "+919876522222",
            },
            headers={"Authorization": f"Bearer {instr_tok}"},
        ).status_code
        == 403
    )

    # Admin converts enquiry -> student + automatic enrollment
    conv_resp = client.post(
        f"/api/v1/enquiries/{enq['id']}/convert",
        json={
            "email": "priya@drivex.app",
            "emergency_contact_name": "Meena Patel",
            "emergency_contact_phone": "+919876522222",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert conv_resp.status_code == 201, conv_resp.text
    student = conv_resp.json()

    prof = client.get(
        f"/api/v1/students/{student['id']}",
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    assert len(prof["enrollments"]) == 1
    assert prof["enrollments"][0]["course_code"] == "CAR_LEARNER"
    assert prof["payment_summary"]["total_fee_inr"] == 7500


def test_course_enrollment_documents_and_qr_id(
    client: TestClient, seeded_users: dict, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    get_settings.cache_clear()

    try:
        admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
        stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

        # Create student matching seeded student.test@drivex.app so user_id auto-links
        st_resp = client.post(
            "/api/v1/students",
            json=_student_payload(email="student.test@drivex.app", phone="+919876533333"),
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert st_resp.status_code == 201
        student = st_resp.json()
        assert student["user_id"] == seeded_users["student"].id

        # Enroll in Car + Licence
        courses = client.get("/api/v1/courses", headers={"Authorization": f"Bearer {admin_tok}"}).json()
        car_lic_id = next(c["id"] for c in courses if c["code"] == "CAR_LICENCE")
        enr_resp = client.post(
            f"/api/v1/students/{student['id']}/enrollments",
            json={"course_id": car_lic_id, "extra_lessons": 2},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert enr_resp.status_code == 201
        assert enr_resp.json()["total_lessons_allocated"] == 22

        # Duplicate active enrollment rejected
        assert (
            client.post(
                f"/api/v1/students/{student['id']}/enrollments",
                json={"course_id": car_lic_id},
                headers={"Authorization": f"Bearer {admin_tok}"},
            ).status_code
            == 409
        )

        # Invalid document MIME rejected
        bad_doc = client.post(
            f"/api/v1/students/{student['id']}/documents",
            data={"doc_type": "learner_licence"},
            files={"file": ("malware.exe", b"MZ...", "application/x-msdownload")},
            headers={"Authorization": f"Bearer {stud_tok}"},
        )
        assert bad_doc.status_code == 400

        # Valid PDF uploaded by owning student
        good_doc = client.post(
            f"/api/v1/students/{student['id']}/documents",
            data={"doc_type": "learner_licence", "expiry_date": "2027-06-26"},
            files={"file": ("ll.pdf", b"%PDF-1.4 test content", "application/pdf")},
            headers={"Authorization": f"Bearer {stud_tok}"},
        )
        assert good_doc.status_code == 201, good_doc.text
        doc_id = good_doc.json()["id"]

        # Admin verifies document
        ver_resp = client.patch(
            f"/api/v1/students/{student['id']}/documents/{doc_id}/verify",
            json={"status": "verified"},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert ver_resp.status_code == 200
        assert ver_resp.json()["status"] == "verified"

        # Download protected document
        dl_resp = client.get(
            f"/api/v1/students/{student['id']}/documents/{doc_id}/download",
            headers={"Authorization": f"Bearer {stud_tok}"},
        )
        assert dl_resp.status_code == 200
        assert dl_resp.content.startswith(b"%PDF-1.4")

        # QR SVG generation & privacy check (no PII in SVG)
        qr_resp = client.get(
            f"/api/v1/students/{student['id']}/qr",
            headers={"Authorization": f"Bearer {stud_tok}"},
        )
        assert qr_resp.status_code == 200
        assert qr_resp.headers["content-type"].startswith("image/svg+xml")
        svg_text = qr_resp.text
        assert "<svg" in svg_text
        assert "Aarav" not in svg_text
        assert "9876533333" not in svg_text

        # QR token verification (Admin/Instructor)
        verify_qr = client.get(
            f"/api/v1/students/verify-qr/{student['qr_token']}",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert verify_qr.status_code == 200
        assert verify_qr.json()["student_code"] == student["student_code"]
        assert "Car + Licence" in verify_qr.json()["active_courses"]
    finally:
        get_settings.cache_clear()
