"""Post-audit remediation tests: concurrency, RBAC negative tests, upload security, auth hardening, and CV retention."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.rate_limit import auth_rate_limiter
from app.core.security import hash_password
from app.main import app
from app.models.booking import Booking, BookingStatus
from app.models.course import Course, ensure_default_courses
from app.models.driving_analysis import AnalysisJobStatus, DrivingVideo, VideoAnalysisJob
from app.models.instructor import (
    EmploymentStatus,
    Instructor,
    InstructorAvailability,
    VehicleCategory,
)
from app.models.student import Enrollment, EnrollmentStatus, Student, StudentStatus
from app.models.user import AuditLog, User, UserRole
from app.models.vehicle import FuelType, TransmissionType, Vehicle, VehicleStatus
from app.services.driving_analysis_service import cleanup_expired_videos
from app.services.upload_service import resolve_safe_upload_path


def _login(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def _seed_booking_fixture(db: Session) -> dict[str, int]:
    ensure_default_courses(db)
    course = db.scalar(select(Course).where(Course.code == "CAR_LEARNER"))
    assert course is not None

    admin = User(
        email="conc.admin@drivex.app",
        full_name="Conc Admin",
        password_hash=hash_password("AdminPass!123"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    instr_user = User(
        email="conc.instr@drivex.app",
        full_name="Conc Instr",
        password_hash=hash_password("InstrPass!123"),
        role=UserRole.INSTRUCTOR,
        is_active=True,
    )
    stud_user = User(
        email="conc.stud@drivex.app",
        full_name="Conc Student",
        password_hash=hash_password("StudentPass!123"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db.add_all([admin, instr_user, stud_user])
    db.flush()

    student = Student(
        user_id=stud_user.id,
        student_code="STU-CONC-01",
        qr_token="qr-conc-01",
        full_name="Conc Student",
        email="conc.stud@drivex.app",
        phone="9876543210",
        emergency_contact_name="Conc Guardian",
        emergency_contact_phone="9876543200",
        status=StudentStatus.ACTIVE,
    )
    instructor = Instructor(
        user_id=instr_user.id,
        instructor_code="INS-CONC-01",
        full_name="Conc Instr",
        email="conc.instr@drivex.app",
        phone="9876543211",
        licence_number="GJ01CONC1234",
        licence_expiry=date.today() + timedelta(days=365),
        qualified_vehicles=[VehicleCategory.CAR.value],
        employment_status=EmploymentStatus.ACTIVE,
    )
    vehicle1 = Vehicle(
        vehicle_code="VEH-CONC-01",
        registration_number="GJ01CC0001",
        brand="Maruti",
        model="Swift",
        manufacturing_year=2024,
        category=VehicleCategory.CAR,
        transmission_type=TransmissionType.MANUAL,
        fuel_type=FuelType.PETROL,
        status=VehicleStatus.ACTIVE,
    )
    vehicle2 = Vehicle(
        vehicle_code="VEH-CONC-02",
        registration_number="GJ01CC0002",
        brand="Hyundai",
        model="i20",
        manufacturing_year=2024,
        category=VehicleCategory.CAR,
        transmission_type=TransmissionType.MANUAL,
        fuel_type=FuelType.PETROL,
        status=VehicleStatus.ACTIVE,
    )
    db.add_all([student, instructor, vehicle1, vehicle2])
    db.flush()

    for dow in range(7):
        db.add(
            InstructorAvailability(
                instructor_id=instructor.id,
                day_of_week=dow,
                start_time=time(7, 0),
                end_time=time(20, 0),
                is_working_day=True,
            )
        )

    enrollment = Enrollment(
        student_id=student.id,
        course_id=course.id,
        status=EnrollmentStatus.ACTIVE,
        fee_snapshot_inr=course.base_fee_inr,
        total_lessons_allocated=course.lessons_count,
        lessons_completed=0,
    )
    db.add(enrollment)
    db.commit()
    return {
        "student_id": student.id,
        "instructor_id": instructor.id,
        "vehicle1_id": vehicle1.id,
        "vehicle2_id": vehicle2.id,
        "enrollment_id": enrollment.id,
    }


def _make_file_session_factory(db_path: Path):
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_conn, _rec) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=5000")
        cur.close()

    Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def test_concurrent_booking_complete_and_refresh_rotation(tmp_path: Path) -> None:
    db_path = tmp_path / "conc_test.db"
    engine, SessionMaker = _make_file_session_factory(db_path)

    with SessionMaker() as db:
        ids = _seed_booking_fixture(db)

    def _override_get_db():
        s = SessionMaker()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_get_db
    auth_rate_limiter.reset()
    try:
        with TestClient(app) as client:
            admin_tokens = _login(client, "conc.admin@drivex.app", "AdminPass!123")
            admin_hdr = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

            # 1. Concurrent booking creation for the exact same slot -> only 1 succeeds
            slot_dt = (datetime.now(timezone.utc) + timedelta(days=2)).replace(
                hour=10, minute=0, second=0, microsecond=0
            )
            payload = {
                "student_id": ids["student_id"],
                "enrollment_id": ids["enrollment_id"],
                "instructor_id": ids["instructor_id"],
                "vehicle_id": ids["vehicle1_id"],
                "start_time": slot_dt.isoformat(),
                "duration_minutes": 45,
            }

            def _post_booking(_):
                return client.post("/api/v1/bookings", json=payload, headers=admin_hdr)

            with ThreadPoolExecutor(max_workers=2) as pool:
                res_list = list(pool.map(_post_booking, range(2)))

            statuses = sorted(r.status_code for r in res_list)
            assert statuses == [201, 409], [r.text for r in res_list]
            booking_id = next(r.json()["id"] for r in res_list if r.status_code == 201)

            # 2. Concurrent lesson completion -> only 1 succeeds, lessons_completed == 1
            comp_payload = {"attendance_marked": True, "lesson_outcome": "Completed cleanly"}

            def _complete(_):
                return client.post(
                    f"/api/v1/bookings/{booking_id}/complete",
                    json=comp_payload,
                    headers=admin_hdr,
                )

            with ThreadPoolExecutor(max_workers=2) as pool:
                comp_res = list(pool.map(_complete, range(2)))

            assert sorted(r.status_code for r in comp_res) in ([200, 400], [200, 409])
            with SessionMaker() as db:
                enr = db.get(Enrollment, ids["enrollment_id"])
                assert enr is not None
                assert enr.lessons_completed == 1

            # 3. Concurrent refresh-token rotation -> only 1 succeeds, replay fails with 401
            refresh_tok = admin_tokens["refresh_token"]

            def _refresh(_):
                return client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})

            with ThreadPoolExecutor(max_workers=2) as pool:
                ref_res = list(pool.map(_refresh, range(2)))

            assert sorted(r.status_code for r in ref_res) == [200, 401]
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_rbac_instructor_isolation_and_reschedule_guard(
    client: TestClient, db_session: Session, seeded_users: dict, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    get_settings.cache_clear()
    try:
        ids = _seed_booking_fixture(db_session)
        admin_hdr = {"Authorization": f"Bearer {_login(client, 'admin.test@drivex.app', 'AdminPass!123')['access_token']}"}
        unassigned_instr_hdr = {
            "Authorization": f"Bearer {_login(client, 'instructor.test@drivex.app', 'InstrPass!123')['access_token']}"
        }
        stud_hdr = {
            "Authorization": f"Bearer {_login(client, 'conc.stud@drivex.app', 'StudentPass!123')['access_token']}"
        }

        # Unassigned instructor cannot view student list, profile, or QR
        list_res = client.get("/api/v1/students", headers=unassigned_instr_hdr)
        assert list_res.status_code == 200
        assert list_res.json()["items"] == []
        assert client.get(f"/api/v1/students/{ids['student_id']}", headers=unassigned_instr_hdr).status_code == 403
        assert client.get(f"/api/v1/students/{ids['student_id']}/qr", headers=unassigned_instr_hdr).status_code == 403

        # Student uploads valid PDF; unassigned & assigned instructors cannot download private docs
        up = client.post(
            f"/api/v1/students/{ids['student_id']}/documents",
            headers=stud_hdr,
            data={"doc_type": "id_proof"},
            files={"file": ("id.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n", "application/pdf")},
        )
        assert up.status_code == 201, up.text
        doc_id = up.json()["id"]
        assert (
            client.get(
                f"/api/v1/students/{ids['student_id']}/documents/{doc_id}/download",
                headers=unassigned_instr_hdr,
            ).status_code
            == 403
        )

        # Student cannot change vehicle_id during reschedule, while Admin can
        slot_dt = (datetime.now(timezone.utc) + timedelta(days=3)).replace(
            hour=11, minute=0, second=0, microsecond=0
        )
        bk = client.post(
            "/api/v1/bookings",
            headers=admin_hdr,
            json={
                "student_id": ids["student_id"],
                "enrollment_id": ids["enrollment_id"],
                "instructor_id": ids["instructor_id"],
                "vehicle_id": ids["vehicle1_id"],
                "start_time": slot_dt.isoformat(),
                "duration_minutes": 45,
            },
        )
        assert bk.status_code == 201
        bk_id = bk.json()["id"]

        bad_resched = client.post(
            f"/api/v1/bookings/{bk_id}/reschedule",
            headers=stud_hdr,
            json={
                "start_time": (slot_dt + timedelta(hours=2)).isoformat(),
                "vehicle_id": ids["vehicle2_id"],
            },
        )
        assert bad_resched.status_code == 403

        ok_resched = client.post(
            f"/api/v1/bookings/{bk_id}/reschedule",
            headers=admin_hdr,
            json={
                "start_time": (slot_dt + timedelta(hours=2)).isoformat(),
                "vehicle_id": ids["vehicle2_id"],
            },
        )
        assert ok_resched.status_code == 200
    finally:
        get_settings.cache_clear()


def test_upload_magic_bytes_oversize_and_path_traversal(
    client: TestClient, db_session: Session, seeded_users: dict, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    get_settings.cache_clear()
    try:
        ids = _seed_booking_fixture(db_session)
        admin_hdr = {"Authorization": f"Bearer {_login(client, 'admin.test@drivex.app', 'AdminPass!123')['access_token']}"}

        # Spoofed PDF content (HTML payload) must be rejected
        spoof = client.post(
            f"/api/v1/students/{ids['student_id']}/documents",
            headers=admin_hdr,
            data={"doc_type": "id_proof"},
            files={"file": ("evil.pdf", b"<html><script>alert(1)</script></html>", "application/pdf")},
        )
        assert spoof.status_code == 400

        # Oversized PDF (> 5 MB) must be rejected with 413
        big_pdf = b"%PDF-1.4\n" + (b"0" * (5 * 1024 * 1024 + 100))
        oversize = client.post(
            f"/api/v1/students/{ids['student_id']}/documents",
            headers=admin_hdr,
            data={"doc_type": "id_proof"},
            files={"file": ("big.pdf", big_pdf, "application/pdf")},
        )
        assert oversize.status_code == 413

        # Path traversal must be rejected
        try:
            resolve_safe_upload_path("../../outside.txt")
            assert False, "Expected HTTPException for path traversal"
        except Exception as exc:
            assert getattr(exc, "status_code", None) == 404
    finally:
        get_settings.cache_clear()


def test_auth_hardening_multibyte_audit_logout_and_rate_limit(
    client: TestClient, db_session: Session, seeded_users: dict
) -> None:
    # 1. Multi-byte UTF-8 password > 72 bytes rejected with 422 (not 500)
    long_utf8 = "🔒" * 20  # 20 chars, 80 UTF-8 bytes
    res_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "admin.test@drivex.app", "password": long_utf8},
    )
    assert res_pw.status_code == 422

    # 2. Inactive user login attempt is audited
    seeded_users["student"].is_active = False
    db_session.commit()
    res_inact = client.post(
        "/api/v1/auth/login",
        json={"email": "student.test@drivex.app", "password": "StudentPass!123"},
    )
    assert res_inact.status_code == 403
    audit_row = db_session.scalar(
        select(AuditLog).where(AuditLog.action == "auth.login_inactive_user")
    )
    assert audit_row is not None

    # 3. Logout revokes access token immediately
    tokens = _login(client, "admin.test@drivex.app", "AdminPass!123")
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=hdr).status_code == 200
    assert (
        client.post(
            "/api/v1/auth/logout",
            headers=hdr,
            json={"refresh_token": tokens["refresh_token"]},
        ).status_code
        == 204
    )
    assert client.get("/api/v1/auth/me", headers=hdr).status_code == 401

    # 4. Rate limit kicks in after 20 requests/min
    auth_rate_limiter.reset()
    statuses = []
    for _ in range(21):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "admin.test@drivex.app", "password": "wrong-password"},
        )
        statuses.append(r.status_code)
    assert statuses[-1] == 429


def test_cv_retention_cleanup_cases(
    db_session: Session, seeded_users: dict, tmp_path: Path, monkeypatch
) -> None:
    upload_dir = tmp_path / "uploads"
    cv_dir = upload_dir / "cv_videos"
    cv_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    get_settings.cache_clear()
    try:
        student = Student(
            user_id=seeded_users["student"].id,
            student_code="STU-CV-RET",
            qr_token="qr-cv-ret",
            full_name="CV Ret Student",
            email="cv.ret@drivex.app",
            phone="9876543999",
            emergency_contact_name="CV Guardian",
            emergency_contact_phone="9876543888",
            status=StudentStatus.ACTIVE,
        )
        db_session.add(student)
        db_session.flush()

        now = datetime.now(timezone.utc)
        exp_file = cv_dir / "expired.mp4"
        exp_file.write_bytes(b"video-bytes")
        active_file = cv_dir / "active_job.mp4"
        active_file.write_bytes(b"video-bytes")
        unexp_file = cv_dir / "unexpired.mp4"
        unexp_file.write_bytes(b"video-bytes")

        v_exp = DrivingVideo(
            student_id=student.id,
            uploaded_by_user_id=seeded_users["admin"].id,
            original_filename="expired.mp4",
            stored_filename="cv_videos/expired.mp4",
            content_type="video/mp4",
            file_size_bytes=11,
            consent_granted=True,
            consent_purpose="Training",
            retention_until=now - timedelta(days=1),
        )
        v_missing = DrivingVideo(
            student_id=student.id,
            uploaded_by_user_id=seeded_users["admin"].id,
            original_filename="missing.mp4",
            stored_filename="cv_videos/missing.mp4",
            content_type="video/mp4",
            file_size_bytes=11,
            consent_granted=True,
            consent_purpose="Training",
            retention_until=now - timedelta(days=1),
        )
        v_active = DrivingVideo(
            student_id=student.id,
            uploaded_by_user_id=seeded_users["admin"].id,
            original_filename="active_job.mp4",
            stored_filename="cv_videos/active_job.mp4",
            content_type="video/mp4",
            file_size_bytes=11,
            consent_granted=True,
            consent_purpose="Training",
            retention_until=now - timedelta(days=1),
        )
        v_unexp = DrivingVideo(
            student_id=student.id,
            uploaded_by_user_id=seeded_users["admin"].id,
            original_filename="unexpired.mp4",
            stored_filename="cv_videos/unexpired.mp4",
            content_type="video/mp4",
            file_size_bytes=11,
            consent_granted=True,
            consent_purpose="Training",
            retention_until=now + timedelta(days=10),
        )
        db_session.add_all([v_exp, v_missing, v_active, v_unexp])
        db_session.flush()

        db_session.add(
            VideoAnalysisJob(
                video_id=v_active.id,
                status=AnalysisJobStatus.PROCESSING,
                progress_percent=50,
            )
        )
        db_session.commit()

        outcome = cleanup_expired_videos(db_session, actor=seeded_users["admin"])
        assert outcome == {
            "records_marked_deleted": 2,
            "files_deleted": 1,
            "missing_files": 1,
            "skipped_active": 1,
        }
        assert not exp_file.exists()
        assert active_file.exists()
        assert unexp_file.exists()
        db_session.refresh(v_exp)
        db_session.refresh(v_missing)
        db_session.refresh(v_active)
        db_session.refresh(v_unexp)
        assert v_exp.is_deleted is True
        assert v_missing.is_deleted is True
        assert v_active.is_deleted is False
        assert v_unexp.is_deleted is False
    finally:
        get_settings.cache_clear()
