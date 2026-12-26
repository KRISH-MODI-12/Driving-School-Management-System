"""Phase 9 tests: CV modules on synthetic frames, consent, upload validation, review, isolation, and deletion."""

from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.cv.detectors import LazyYoloObjectDetector
from app.cv.pipeline import DrivingVideoAnalysisPipeline
from app.services.driving_analysis_service import process_video_job_sync


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _make_synthetic_mp4(path: Path, frames: int = 8) -> bytes:
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, 4.0, (320, 240))
    for i in range(frames):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        # Draw simple lane lines in lower half
        cv2.line(frame, (80, 239), (130, 140), (255, 255, 255), 3)
        cv2.line(frame, (240, 239), (190, 140), (255, 255, 255), 3)
        if i == 4:
            # Trigger sudden visual motion event on frame 4
            frame[:, :] = (200, 200, 200)
        writer.write(frame)
    writer.release()
    return path.read_bytes()


def test_cv_pipeline_on_synthetic_video_and_model_fallback(tmp_path: Path) -> None:
    vid_file = tmp_path / "synthetic.mp4"
    _make_synthetic_mp4(vid_file)

    pipeline = DrivingVideoAnalysisPipeline(use_gpu=False)
    # Simulate YOLO model load failure -> must fall back gracefully without crashing
    pipeline.object_detector._load_failed = True
    out = pipeline.process_video(vid_file, sample_fps=2.0, process_width=320, confidence_threshold=0.45)

    assert out.frames_analyzed >= 2
    assert out.processing_time_ms >= 0
    # Blank synthetic person -> must report uncertain/insufficient_visibility, never fabricated violation
    assert out.seatbelt_status in ("insufficient_visibility", "uncertain")
    assert out.dominant_head_orientation == "uncertain"
    assert any(e.event_type in ("lane_markings_visible", "sudden_visual_movement") for e in out.events)

    # Confirm LazyYoloObjectDetector returns [] when unavailable
    det = LazyYoloObjectDetector(use_gpu=False)
    det._load_failed = True
    assert det.detect(np.zeros((100, 100, 3), dtype=np.uint8), 0.5) == []


def test_video_upload_consent_processing_review_isolation_and_deletion(
    client: TestClient, seeded_users: dict, db_session, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    get_settings.cache_clear()
    monkeypatch.setattr("app.routers.driving_analysis.run_video_job_background", lambda _job_id: None)

    try:
        admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
        instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
        stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

        st1 = client.post(
            "/api/v1/students",
            json={
                "full_name": "CV Student One",
                "email": "student.test@drivex.app",
                "phone": "+919876540001",
                "emergency_contact_name": "Parent",
                "emergency_contact_phone": "+919876540002",
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).json()

        from datetime import date as _dt
        from sqlalchemy import select as _sel
        from app.models.instructor import EmploymentStatus as _ES, Instructor as _Inst, StudentInstructorAssignment as _SIA, VehicleCategory as _VC
        from app.models.user import User as _User

        instr_user = db_session.scalar(_sel(_User).where(_User.email == "instructor.test@drivex.app"))
        if instr_user is not None:
            inst_row = db_session.scalar(_sel(_Inst).where(_Inst.user_id == instr_user.id))
            if inst_row is None:
                inst_row = _Inst(
                    user_id=instr_user.id,
                    instructor_code="CV-INST-001",
                    full_name=instr_user.full_name,
                    email=instr_user.email,
                    phone="+919876540111",
                    licence_number="MH12CVINST01",
                    licence_expiry=_dt(2028, 12, 31),
                    employment_status=_ES.ACTIVE,
                )
                db_session.add(inst_row)
                db_session.flush()
            db_session.add(_SIA(student_id=st1["id"], instructor_id=inst_row.id, vehicle_category=_VC.CAR, is_active=True))
            db_session.commit()

        st2 = client.post(
            "/api/v1/students",
            json={
                "full_name": "CV Student Two",
                "email": "cv.other@drivex.app",
                "phone": "+919876540099",
                "emergency_contact_name": "Parent",
                "emergency_contact_phone": "+919876540098",
            },
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).json()

        mp4_bytes = _make_synthetic_mp4(tmp_path / "upload.mp4")

        # 1. Missing consent rejected (400)
        no_consent = client.post(
            "/api/v1/driving-analysis/videos",
            data={"student_id": str(st1["id"]), "consent_granted": "false"},
            files={"file": ("lesson.mp4", mp4_bytes, "video/mp4")},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert no_consent.status_code == 400

        # 2. Unsupported file type rejected (400)
        bad_mime = client.post(
            "/api/v1/driving-analysis/videos",
            data={"student_id": str(st1["id"]), "consent_granted": "true"},
            files={"file": ("bad.txt", b"not a video", "text/plain")},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert bad_mime.status_code == 400

        # 3. Valid upload creates job and executes background analysis
        up = client.post(
            "/api/v1/driving-analysis/videos",
            data={"student_id": str(st1["id"]), "consent_granted": "true", "sample_fps": "2.0"},
            files={"file": ("lesson.mp4", mp4_bytes, "video/mp4")},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert up.status_code == 201, up.text
        job_id = up.json()["id"]
        video_id = up.json()["video_id"]

        process_video_job_sync(db_session, job_id)

        job = client.get(
            f"/api/v1/driving-analysis/jobs/{job_id}",
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).json()
        assert job["status"] == "completed"
        assert job["result_id"] is not None
        result_id = job["result_id"]

        # Upload for st2 to test isolation
        up2 = client.post(
            "/api/v1/driving-analysis/videos",
            data={"student_id": str(st2["id"]), "consent_granted": "true"},
            files={"file": ("lesson2.mp4", mp4_bytes, "video/mp4")},
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).json()
        process_video_job_sync(db_session, up2["id"])
        job2 = client.get(
            f"/api/v1/driving-analysis/jobs/{up2['id']}",
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).json()

        # Student 1 cannot view Student 2's job or result (403)
        assert (
            client.get(
                f"/api/v1/driving-analysis/jobs/{up2['id']}",
                headers={"Authorization": f"Bearer {stud_tok}"},
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/v1/driving-analysis/results/{job2['result_id']}",
                headers={"Authorization": f"Bearer {stud_tok}"},
            ).status_code
            == 403
        )

        # Student cannot review own events (403)
        res_data = client.get(
            f"/api/v1/driving-analysis/results/{result_id}",
            headers={"Authorization": f"Bearer {instr_tok}"},
        ).json()
        assert len(res_data["events"]) >= 1
        ev_id = res_data["events"][0]["id"]

        assert (
            client.patch(
                f"/api/v1/driving-analysis/events/{ev_id}/review",
                json={"review_status": "accepted"},
                headers={"Authorization": f"Bearer {stud_tok}"},
            ).status_code
            == 403
        )

        # Instructor accepts event & adds overall recommendation
        rev_ev = client.patch(
            f"/api/v1/driving-analysis/events/{ev_id}/review",
            json={"review_status": "accepted", "instructor_comment": "Good lane visibility"},
            headers={"Authorization": f"Bearer {instr_tok}"},
        )
        assert rev_ev.status_code == 200
        assert rev_ev.json()["review_status"] == "accepted"

        ov = client.post(
            f"/api/v1/driving-analysis/results/{result_id}/reviews",
            json={"comments": "Keep steady lane position", "recommended_practice": "Lane Discipline"},
            headers={"Authorization": f"Bearer {instr_tok}"},
        )
        assert ov.status_code == 201

        # Student sees reviewed results
        my_res = client.get(
            "/api/v1/driving-analysis/results/me",
            headers={"Authorization": f"Bearer {stud_tok}"},
        )
        assert my_res.status_code == 200
        assert len(my_res.json()) == 1

        # Admin dashboard metrics
        dash = client.get(
            "/api/v1/driving-analysis/dashboard",
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).json()
        assert dash["completed_analyses"] == 2

        # Video deletion removes stored file
        del_res = client.delete(
            f"/api/v1/driving-analysis/videos/{video_id}",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert del_res.status_code == 204
    finally:
        get_settings.cache_clear()
