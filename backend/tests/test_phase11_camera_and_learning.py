"""Phase 11 tests: Camera & AI Detection Lab + AI Learning & Assessment System."""

from datetime import date

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.ai import mcq_provider
from app.models.instructor import EmploymentStatus, Instructor, StudentInstructorAssignment
from app.models.student import Student, StudentStatus
from app.models.user import User, UserRole
from app.schemas.learning import GeneratedMCQItem
from app.services import camera_lab_service
from app.services.auth_service import hash_password


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _make_jpeg_bytes(brightness: int = 120) -> bytes:
    img = np.full((120, 160, 3), brightness, dtype=np.uint8)
    cv2.rectangle(img, (20, 20), (140, 100), (200, 80, 40), 2)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


def test_camera_lab_rbac_consent_validation_and_opencv(
    client: TestClient, seeded_users: dict[str, User], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    inst_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

    jpg = _make_jpeg_bytes(110)

    # Non-admin denied
    for tok in (inst_tok, stud_tok):
        r = client.post(
            "/api/v1/camera-lab/test",
            headers={"Authorization": f"Bearer {tok}"},
            data={"consent_granted": "true", "detector_mode": "opencv"},
            files={"frame": ("f.jpg", jpg, "image/jpeg")},
        )
        assert r.status_code == 403

    # Consent required
    r_no_consent = client.post(
        "/api/v1/camera-lab/test",
        headers={"Authorization": f"Bearer {admin_tok}"},
        data={"consent_granted": "false", "detector_mode": "opencv"},
        files={"frame": ("f.jpg", jpg, "image/jpeg")},
    )
    assert r_no_consent.status_code == 400

    # Invalid magic bytes rejected
    r_bad_sig = client.post(
        "/api/v1/camera-lab/test",
        headers={"Authorization": f"Bearer {admin_tok}"},
        data={"consent_granted": "true", "detector_mode": "opencv"},
        files={"frame": ("fake.jpg", b"not-a-jpeg-file", "image/jpeg")},
    )
    assert r_bad_sig.status_code == 400

    # OpenCV frame + motion comparison succeeds with frame_stored=False
    jpg2 = _make_jpeg_bytes(180)
    r_ok = client.post(
        "/api/v1/camera-lab/test",
        headers={"Authorization": f"Bearer {admin_tok}"},
        data={"consent_granted": "true", "detector_mode": "opencv"},
        files={
            "frame": ("f2.jpg", jpg2, "image/jpeg"),
            "prev_frame": ("f1.jpg", jpg, "image/jpeg"),
        },
    )
    assert r_ok.status_code == 200, r_ok.text
    body = r_ok.json()
    assert body["frame_stored"] is False
    assert body["opencv"]["width"] == 160
    assert body["opencv"]["height"] == 120
    assert body["opencv"]["motion_detected"] is True

    # Simulate unavailable YOLO & MediaPipe -> never fabricate detections
    class _StubPipeline:
        class object_detector:
            name = "yolov8n"
            use_gpu = False

            @staticmethod
            def _ensure_loaded() -> bool:
                return False

            _model = None

        class pose_estimator:
            @staticmethod
            def _ensure_loaded() -> bool:
                return False

            @staticmethod
            def estimate(_frame, _conf):
                return {"available": False, "landmarks": None}

    monkeypatch.setattr(camera_lab_service, "get_cv_pipeline", lambda: _StubPipeline())
    r_comb = client.post(
        "/api/v1/camera-lab/test",
        headers={"Authorization": f"Bearer {admin_tok}"},
        data={"consent_granted": "true", "detector_mode": "combined"},
        files={"frame": ("f.jpg", jpg, "image/jpeg")},
    )
    assert r_comb.status_code == 200, r_comb.text
    comb = r_comb.json()
    assert comb["yolo"]["available"] is False
    assert comb["yolo"]["detections"] == []
    assert comb["mediapipe"]["available"] is False
    assert comb["mediapipe"]["visible_landmarks_count"] == 0


def test_mcq_schema_rejects_malformed_and_gemini_fallback(
    client: TestClient, seeded_users: dict[str, User], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Malformed MCQ item rejected by Pydantic
    with pytest.raises(ValidationError):
        GeneratedMCQItem(
            question_text="Short?",
            options=["Only one"],
            correct_option_index=0,
            explanation="Too short",
            source_reference="IRC",
        )

    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    topics = client.get(
        "/api/v1/learning/topics", headers={"Authorization": f"Bearer {admin_tok}"}
    ).json()
    assert len(topics) >= 10

    # Simulate Gemini returning malformed JSON -> falls back cleanly to rule-based fallback
    class _FakeResp:
        status_code = 200

        @staticmethod
        def json():
            return {"candidates": [{"content": {"parts": [{"text": "{bad_json"}]}}]}

    class _FakeClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def post(self, *_args, **_kwargs):
            return _FakeResp()

    monkeypatch.setattr(mcq_provider.httpx, "Client", _FakeClient)
    monkeypatch.setattr(
        mcq_provider,
        "get_settings",
        lambda: type("S", (), {"AI_PROVIDER": "gemini", "AI_API_KEY": "fake-key", "AI_MODEL_NAME": "gemini-2.0-flash"})(),
    )

    gen_resp = client.post(
        "/api/v1/learning/admin/questions/generate",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "topic_id": topics[0]["id"],
            "difficulty": "beginner",
            "question_count": 3,
            "language": "en",
            "include_explanation": True,
        },
    )
    assert gen_resp.status_code == 200, gen_resp.text
    gen_data = gen_resp.json()
    assert gen_data["created_count"] == 3
    assert gen_data["generation_source"] == "rule_based_fallback"
    assert gen_data["approval_status"] == "pending"

    # Admin approves one generated question
    qid = gen_data["question_ids"][0]
    rev = client.patch(
        f"/api/v1/learning/admin/questions/{qid}",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"approval_status": "approved"},
    )
    assert rev.status_code == 200
    assert rev.json()["approval_status"] == "approved"


def test_student_test_scoring_graphs_and_instructor_isolation(
    client: TestClient, db_session: Session, seeded_users: dict[str, User]
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    inst_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

    # Link student1 & create student2 (unassigned) + instructor profile
    stud1 = Student(
        student_code="STU-P11-01",
        qr_token="QR-P11-01",
        user_id=seeded_users["student"].id,
        full_name="Student One",
        phone="9876543210",
        email="student.test@drivex.app",
        emergency_contact_name="Guardian One",
        emergency_contact_phone="9876500099",
        status=StudentStatus.ACTIVE,
    )
    u_stud2 = User(
        full_name="Student Two",
        email="student2.test@drivex.app",
        password_hash=hash_password("StudentPass!123"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    inst = Instructor(
        instructor_code="INS-P11-01",
        user_id=seeded_users["instructor"].id,
        full_name="Instructor One",
        phone="9876500001",
        email="instructor.test@drivex.app",
        licence_number="GJ01-2026-1111",
        licence_expiry=date(2030, 1, 1),
        qualified_vehicles=["car"],
        employment_status=EmploymentStatus.ACTIVE,
    )
    db_session.add_all([stud1, u_stud2, inst])
    db_session.flush()

    stud2 = Student(
        student_code="STU-P11-02",
        qr_token="QR-P11-02",
        user_id=u_stud2.id,
        full_name="Student Two",
        phone="9876543219",
        email="student2.test@drivex.app",
        emergency_contact_name="Guardian Two",
        emergency_contact_phone="9876500098",
        status=StudentStatus.ACTIVE,
    )
    db_session.add(stud2)
    db_session.flush()

    # Assign only stud1 to inst
    db_session.add(
        StudentInstructorAssignment(
            student_id=stud1.id, instructor_id=inst.id, vehicle_category="car", is_active=True
        )
    )
    db_session.commit()

    # Student 1 starts a 5-question test
    start_r = client.post(
        "/api/v1/learning/attempts/start",
        headers={"Authorization": f"Bearer {stud_tok}"},
        json={"topic_id": None, "difficulty": "beginner", "question_count": 5, "timed_mode": True},
    )
    assert start_r.status_code == 200, start_r.text
    started = start_r.json()
    assert len(started["questions"]) == 5
    assert started["timed_mode"] is True

    # Submit answers (server calculates score)
    sub_r = client.post(
        f"/api/v1/learning/attempts/{started['attempt_id']}/submit",
        headers={"Authorization": f"Bearer {stud_tok}"},
        json={
            "answers": [
                {"question_id": q["question_id"], "selected_option_index": 0}
                for q in started["questions"]
            ]
        },
    )
    assert sub_r.status_code == 200, sub_r.text
    detail = sub_r.json()
    assert detail["total_questions"] == 5
    assert detail["score_correct"] >= 0
    assert len(detail["answers"]) == 5

    # Student 2 cannot view Student 1's attempt
    stud2_tok = _login(client, "student2.test@drivex.app", "StudentPass!123")
    r_idor = client.get(
        f"/api/v1/learning/attempts/{started['attempt_id']}",
        headers={"Authorization": f"Bearer {stud2_tok}"},
    )
    assert r_idor.status_code == 403

    # Progress graphs reflect real stored attempt
    prog_r = client.get(
        "/api/v1/learning/progress", headers={"Authorization": f"Bearer {stud_tok}"}
    )
    assert prog_r.status_code == 200
    prog = prog_r.json()
    assert prog["completed_tests"] == 1
    assert len(prog["score_trend"]) == 1
    assert len(prog["topic_performance"]) >= 1

    # Instructor sees only assigned Student 1, not Student 2
    inst_perf = client.get(
        "/api/v1/learning/instructor/students-performance",
        headers={"Authorization": f"Bearer {inst_tok}"},
    )
    assert inst_perf.status_code == 200
    ids = [s["student_id"] for s in inst_perf.json()]
    assert stud1.id in ids
    assert stud2.id not in ids

    # Admin sees both
    adm_perf = client.get(
        "/api/v1/learning/admin/performance",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert adm_perf.status_code == 200
    assert len(adm_perf.json()) == 2
