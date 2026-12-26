"""Tests for simulated Driving Analysis demo seeding, student ownership, and instructor RBAC."""

from datetime import date

from fastapi.testclient import TestClient

from app.models.instructor import (
    EmploymentStatus,
    Instructor,
    StudentInstructorAssignment,
    VehicleCategory,
)
from app.models.student import Student, StudentStatus
from app.models.user import User, UserRole
from app.services.auth_service import hash_password
from app.services.demo_analysis_seed import seed_simulated_driving_analysis_reports


def _token(client: TestClient, email: str, pw: str) -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_simulated_driving_analysis_demo_seeding_and_rbac(client: TestClient, db_session) -> None:
    pw = "TestPass!2026"
    admin = User(email="da.admin@drivex.app", full_name="DA Admin", password_hash=hash_password(pw), role=UserRole.ADMIN, is_active=True)
    inst1_u = User(email="da.inst1@drivex.app", full_name="DA Inst 1", password_hash=hash_password(pw), role=UserRole.INSTRUCTOR, is_active=True)
    inst2_u = User(email="da.inst2@drivex.app", full_name="DA Inst 2", password_hash=hash_password(pw), role=UserRole.INSTRUCTOR, is_active=True)
    stu1_u = User(email="demo.student@drivex.app", full_name="Demo Showcase Student", password_hash=hash_password(pw), role=UserRole.STUDENT, is_active=True)
    stu2_u = User(email="da.other@drivex.app", full_name="Other Student", password_hash=hash_password(pw), role=UserRole.STUDENT, is_active=True)
    db_session.add_all([admin, inst1_u, inst2_u, stu1_u, stu2_u])
    db_session.flush()

    inst1 = Instructor(user_id=inst1_u.id, instructor_code="DEMO-INST-001", full_name="DA Inst 1", email=inst1_u.email, phone="9000000001", licence_number="MH12INST001", licence_expiry=date(2028, 12, 31), employment_status=EmploymentStatus.ACTIVE)
    inst2 = Instructor(user_id=inst2_u.id, instructor_code="DEMO-INST-002", full_name="DA Inst 2", email=inst2_u.email, phone="9000000002", licence_number="MH12INST002", licence_expiry=date(2028, 12, 31), employment_status=EmploymentStatus.ACTIVE)
    stu1 = Student(user_id=stu1_u.id, student_code="STU-00006", qr_token="QR-DA-1", full_name="Demo Showcase Student", email=stu1_u.email, phone="9000000003", emergency_contact_name="EC", emergency_contact_phone="9000000099", status=StudentStatus.ACTIVE)
    stu2 = Student(user_id=stu2_u.id, student_code="DEMO-STU-001", qr_token="QR-DA-2", full_name="Other Student", email=stu2_u.email, phone="9000000004", emergency_contact_name="EC", emergency_contact_phone="9000000098", status=StudentStatus.ACTIVE)
    db_session.add_all([inst1, inst2, stu1, stu2])
    db_session.flush()

    db_session.add_all([
        StudentInstructorAssignment(student_id=stu1.id, instructor_id=inst1.id, vehicle_category=VehicleCategory.CAR, is_active=True),
        StudentInstructorAssignment(student_id=stu2.id, instructor_id=inst2.id, vehicle_category=VehicleCategory.CAR, is_active=True),
    ])
    db_session.commit()

    # Idempotent seeding
    first = seed_simulated_driving_analysis_reports(db_session)
    second = seed_simulated_driving_analysis_reports(db_session)
    assert first == 4  # 3 for demo.student@drivex.app + 1 for DEMO-STU-001
    assert second == 0

    stu1_tok = _token(client, stu1_u.email, pw)
    stu2_tok = _token(client, stu2_u.email, pw)
    inst1_tok = _token(client, inst1_u.email, pw)
    inst2_tok = _token(client, inst2_u.email, pw)
    admin_tok = _token(client, admin.email, pw)

    # 1. Student 1 sees their 3 simulated reports with clear SIMULATED DEMO DATA labels
    r1 = client.get("/api/v1/driving-analysis/results/me", headers={"Authorization": f"Bearer {stu1_tok}"})
    assert r1.status_code == 200
    s1_results = r1.json()
    assert len(s1_results) == 3
    assert all(item["summary_json"]["is_simulated_demo"] is True for item in s1_results)
    assert all(item["summary_json"]["source_label"] == "SIMULATED DEMO DATA" for item in s1_results)

    # 2. Student 2 cannot view Student 1's report
    stu1_res_id = s1_results[0]["id"]
    forbidden_stu = client.get(f"/api/v1/driving-analysis/results/{stu1_res_id}", headers={"Authorization": f"Bearer {stu2_tok}"})
    assert forbidden_stu.status_code == 403

    # 3. Instructor 1 sees assigned Student 1's jobs & can open detail; Instructor 2 gets 403
    j1 = client.get("/api/v1/driving-analysis/jobs", headers={"Authorization": f"Bearer {inst1_tok}"})
    assert j1.status_code == 200
    assert all(job["student_id"] == stu1.id for job in j1.json())
    assert client.get(f"/api/v1/driving-analysis/results/{stu1_res_id}", headers={"Authorization": f"Bearer {inst1_tok}"}).status_code == 200
    assert client.get(f"/api/v1/driving-analysis/results/{stu1_res_id}", headers={"Authorization": f"Bearer {inst2_tok}"}).status_code == 403

    # 4. Instructor 2 cannot review unassigned Student 1's result
    rev_forbidden = client.post(
        f"/api/v1/driving-analysis/results/{stu1_res_id}/reviews",
        json={"comments": "Unauthorized"},
        headers={"Authorization": f"Bearer {inst2_tok}"},
    )
    assert rev_forbidden.status_code == 403

    # 5. Admin can view all jobs and dashboard
    assert client.get("/api/v1/driving-analysis/dashboard", headers={"Authorization": f"Bearer {admin_tok}"}).status_code == 200
    assert len(client.get("/api/v1/driving-analysis/jobs", headers={"Authorization": f"Bearer {admin_tok}"}).json()) == 4
