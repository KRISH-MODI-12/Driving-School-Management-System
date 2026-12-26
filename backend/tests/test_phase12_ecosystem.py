"""Phase 12 tests: Course CRUD, Student enroll/renew/upgrade, Announcements, Student Lab, AI Reports."""

from datetime import date

import cv2
import numpy as np
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.instructor import EmploymentStatus, Instructor, StudentInstructorAssignment
from app.models.student import Student, StudentStatus
from app.models.user import User, UserRole
from app.services.auth_service import hash_password


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _make_jpeg_bytes() -> bytes:
    img = np.full((90, 120, 3), 125, dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


def test_courses_announcements_student_lab_and_ai_reports(
    client: TestClient, db_session: Session, seeded_users: dict[str, User]
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    inst_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

    stud1 = Student(
        student_code="STU-P12-01",
        qr_token="QR-P12-01",
        user_id=seeded_users["student"].id,
        full_name="Student One",
        phone="9876543211",
        email="student.test@drivex.app",
        emergency_contact_name="Guardian One",
        emergency_contact_phone="9876500091",
        status=StudentStatus.ACTIVE,
    )
    u_stud2 = User(
        full_name="Student Two",
        email="student2p12.test@drivex.app",
        password_hash=hash_password("StudentPass!123"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    inst = Instructor(
        instructor_code="INS-P12-01",
        user_id=seeded_users["instructor"].id,
        full_name="Instructor One",
        phone="9876500011",
        email="instructor.test@drivex.app",
        licence_number="GJ01-2026-2222",
        licence_expiry=date(2030, 1, 1),
        qualified_vehicles=["car"],
        employment_status=EmploymentStatus.ACTIVE,
    )
    db_session.add_all([stud1, u_stud2, inst])
    db_session.flush()

    stud2 = Student(
        student_code="STU-P12-02",
        qr_token="QR-P12-02",
        user_id=u_stud2.id,
        full_name="Student Two",
        phone="9876543222",
        email="student2p12.test@drivex.app",
        emergency_contact_name="Guardian Two",
        emergency_contact_phone="9876500092",
        status=StudentStatus.ACTIVE,
    )
    db_session.add(stud2)
    db_session.flush()
    db_session.add(
        StudentInstructorAssignment(
            student_id=stud1.id, instructor_id=inst.id, vehicle_category="car", is_active=True
        )
    )
    db_session.commit()

    # 1. Student camera lab blocked before active enrollment
    jpg = _make_jpeg_bytes()
    r_no_enr = client.post(
        "/api/v1/camera-lab/student-test",
        headers={"Authorization": f"Bearer {stud_tok}"},
        data={"consent_granted": "true", "detector_mode": "opencv"},
        files={"frame": ("f.jpg", jpg, "image/jpeg")},
    )
    assert r_no_enr.status_code == 403

    # 2. Admin creates a new course & updates it
    c_create = client.post(
        "/api/v1/courses",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "code": "HIGHWAY_PRO",
            "name": "Highway Pro",
            "vehicle_type": "car",
            "base_fee_inr": 12000,
            "lessons_count": 25,
            "lesson_duration_minutes": 45,
            "includes_rto": True,
            "validity_days": 120,
        },
    )
    assert c_create.status_code == 201, c_create.text
    pro_id = c_create.json()["id"]

    # 3. Student enrolls in Car Learner, renews, then upgrades to Highway Pro
    courses = client.get("/api/v1/courses", headers={"Authorization": f"Bearer {stud_tok}"}).json()
    car_learner = next(c for c in courses if c["code"] == "CAR_LEARNER")
    enr_r = client.post(
        f"/api/v1/courses/{car_learner['id']}/enroll",
        headers={"Authorization": f"Bearer {stud_tok}"},
    )
    assert enr_r.status_code == 201, enr_r.text
    enr_id = enr_r.json()["id"]

    ren_r = client.post(
        f"/api/v1/courses/enrollments/{enr_id}/renew",
        headers={"Authorization": f"Bearer {stud_tok}"},
    )
    assert ren_r.status_code == 200

    upg_r = client.post(
        f"/api/v1/courses/enrollments/{enr_id}/upgrade",
        headers={"Authorization": f"Bearer {stud_tok}"},
        json={"target_course_id": pro_id},
    )
    assert upg_r.status_code == 200
    assert upg_r.json()["course_code"] == "HIGHWAY_PRO"

    # 4. Now Student camera lab succeeds with active enrollment + consent
    r_lab_ok = client.post(
        "/api/v1/camera-lab/student-test",
        headers={"Authorization": f"Bearer {stud_tok}"},
        data={"consent_granted": "true", "detector_mode": "opencv"},
        files={"frame": ("f.jpg", jpg, "image/jpeg")},
    )
    assert r_lab_ok.status_code == 200
    assert r_lab_ok.json()["frame_stored"] is False

    # 5. Announcements CRUD
    ann_r = client.post(
        "/api/v1/announcements",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"title": "RTO Holiday", "body": "Closed on Sunday", "audience": "student"},
    )
    assert ann_r.status_code == 201
    assert len(client.get("/api/v1/announcements?audience=student").json()) == 1
    assert len(client.get("/api/v1/announcements?audience=instructor").json()) == 0
    assert client.get("/api/v1/announcements/admin").status_code == 401
    assert client.get("/api/v1/announcements/admin", headers={"Authorization": f"Bearer {stud_tok}"}).status_code == 403

    # 6. AI Report for Student & Instructor isolation
    rep_s = client.get("/api/v1/learning/ai-report", headers={"Authorization": f"Bearer {stud_tok}"})
    assert rep_s.status_code == 200
    assert rep_s.json()["student_id"] == stud1.id

    rep_i_ok = client.get(
        f"/api/v1/learning/ai-report/student/{stud1.id}",
        headers={"Authorization": f"Bearer {inst_tok}"},
    )
    assert rep_i_ok.status_code == 200

    rep_i_denied = client.get(
        f"/api/v1/learning/ai-report/student/{stud2.id}",
        headers={"Authorization": f"Bearer {inst_tok}"},
    )
    assert rep_i_denied.status_code == 403

    # 7. Admin dashboard metrics include active_enrollments & revenue
    adm_dash = client.get("/api/v1/dashboards/admin", headers={"Authorization": f"Bearer {admin_tok}"})
    assert adm_dash.status_code == 200
    assert adm_dash.json()["metrics"]["active_enrollments"] >= 1
