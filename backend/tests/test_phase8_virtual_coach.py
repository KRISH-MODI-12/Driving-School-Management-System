"""Phase 8 tests: virtual lessons, deterministic scoring, AI schema validation, sessions, and RBAC."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.ai.provider import CoachChatOutput, ValidatedLessonStep
from app.models.virtual_coach import VirtualDrivingLesson
from app.schemas.virtual_coach import MistakeEventIn, SessionCompleteTelemetryIn
from app.services.virtual_coach_service import evaluate_session_telemetry


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_deterministic_scoring_engine_independent_of_ai() -> None:
    lesson = VirtualDrivingLesson(
        lesson_code="hill_start_basic",
        order_index=3,
        title="Hill Start",
        scenario="hill_start",
        description="Hill start",
        learning_objectives=[],
        steps=[
            {"instruction": "Brake", "expected_action": "brake_pressed"},
            {"instruction": "Gear 1", "expected_action": "gear_1"},
        ],
        completion_conditions={"min_score": 60},
    )

    # Perfect run -> 100
    score, ok, actions, mistakes, _ = evaluate_session_telemetry(
        lesson,
        SessionCompleteTelemetryIn(
            duration_seconds=35,
            completed_actions=["brake_pressed", "gear_1"],
            mistakes=[],
        ),
    )
    assert score == 100
    assert ok is True
    assert actions == ["brake_pressed", "gear_1"]
    assert mistakes == []

    # Collision (-20) + boundary_cross (-15) -> 65 (still passes >= 60)
    score2, ok2, _, mistakes2, suggestions2 = evaluate_session_telemetry(
        lesson,
        SessionCompleteTelemetryIn(
            duration_seconds=45,
            completed_actions=["brake_pressed", "gear_1"],
            mistakes=[
                MistakeEventIn(mistake_type="collision", description="Hit cone", occurred_at_sec=10.0),
                MistakeEventIn(mistake_type="boundary_cross", description="Curb", occurred_at_sec=18.0),
            ],
        ),
    )
    assert score2 == 65
    assert ok2 is True
    assert len(mistakes2) == 2
    assert len(suggestions2) >= 2

    # Incomplete steps -> capped at 55 and completed_objectives=False
    score3, ok3, _, _, _ = evaluate_session_telemetry(
        lesson,
        SessionCompleteTelemetryIn(
            duration_seconds=20,
            completed_actions=["brake_pressed"],
            mistakes=[],
        ),
    )
    assert score3 == 55
    assert ok3 is False


def test_ai_output_schema_validation_rejects_arbitrary_actions() -> None:
    with pytest.raises(ValidationError):
        ValidatedLessonStep(instruction="Run arbitrary code", expected_action="eval_js")

    out = CoachChatOutput(
        answer="Practice smooth clutch control.",
        recommended_lesson_code="invalid_code_hack",
        steps=[],
    )
    assert out.recommended_lesson_code is None


def test_virtual_coach_sessions_progress_isolation_and_review(
    client: TestClient, seeded_users: dict
) -> None:
    admin_tok = _login(client, "admin.test@drivex.app", "AdminPass!123")
    instr_tok = _login(client, "instructor.test@drivex.app", "InstrPass!123")
    stud_tok = _login(client, "student.test@drivex.app", "StudentPass!123")

    # Link student profile to seeded student.test@drivex.app
    st = client.post(
        "/api/v1/students",
        json={
            "full_name": "Sim Student",
            "email": "student.test@drivex.app",
            "phone": "+919876560001",
            "emergency_contact_name": "Parent",
            "emergency_contact_phone": "+919876560002",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    # Register second student user to test session ownership isolation
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "student2.sim@drivex.app",
            "full_name": "Other Sim Student",
            "password": "StrongPassword!1",
        },
    )
    stud2_tok = _login(client, "student2.sim@drivex.app", "StrongPassword!1")
    client.post(
        "/api/v1/students",
        json={
            "full_name": "Other Sim Student",
            "email": "student2.sim@drivex.app",
            "phone": "+919876560099",
            "emergency_contact_name": "Parent",
            "emergency_contact_phone": "+919876560098",
        },
        headers={"Authorization": f"Bearer {admin_tok}"},
    )

    # All 9 lessons seeded (8 core + Lesson 9 Indian overtaking)
    lessons = client.get(
        "/api/v1/virtual-coach/lessons", headers={"Authorization": f"Bearer {stud_tok}"}
    ).json()
    assert len(lessons) == 9
    assert any(l["lesson_code"] == "overtaking_and_lane_changing" for l in lessons)
    hill_lesson = next(l for l in lessons if l["lesson_code"] == "hill_start_basic")

    # Start & complete session
    sess = client.post(
        "/api/v1/virtual-coach/sessions",
        json={"lesson_id": hill_lesson["id"], "mode": "3d"},
        headers={"Authorization": f"Bearer {stud_tok}"},
    )
    assert sess.status_code == 201, sess.text
    sess_id = sess.json()["id"]

    # Other student cannot complete Student 1's session (403)
    assert (
        client.post(
            f"/api/v1/virtual-coach/sessions/{sess_id}/complete",
            json={"duration_seconds": 30, "completed_actions": ["brake_pressed"]},
            headers={"Authorization": f"Bearer {stud2_tok}"},
        ).status_code
        == 403
    )

    expected = [s["expected_action"] for s in hill_lesson["steps"]]
    comp = client.post(
        f"/api/v1/virtual-coach/sessions/{sess_id}/complete",
        json={
            "duration_seconds": 48,
            "completed_actions": expected,
            "mistakes": [
                {"mistake_type": "rollback", "description": "Minor rollback", "occurred_at_sec": 6.2}
            ],
            "metrics": {"max_speed_kmh": 22},
        },
        headers={"Authorization": f"Bearer {stud_tok}"},
    )
    assert comp.status_code == 200, comp.text
    data = comp.json()
    assert data["performance"]["score"] == 85
    assert data["performance"]["completed_objectives"] is True
    assert len(data["ai_feedbacks"]) == 1

    # Progress updated (1 of 9 = 11.1%)
    prog = client.get(
        "/api/v1/virtual-coach/progress/me", headers={"Authorization": f"Bearer {stud_tok}"}
    ).json()
    assert prog["completed_lessons"] == 1
    assert prog["progress_percent"] == 11.1

    # Student cannot review own session (403); Instructor can review
    assert (
        client.patch(
            f"/api/v1/virtual-coach/sessions/{sess_id}/review",
            json={"instructor_notes": "Good"},
            headers={"Authorization": f"Bearer {stud_tok}"},
        ).status_code
        == 403
    )
    rev = client.patch(
        f"/api/v1/virtual-coach/sessions/{sess_id}/review",
        json={"instructor_notes": "Hold brake slightly longer", "recommended_practice": "Hill Start"},
        headers={"Authorization": f"Bearer {instr_tok}"},
    )
    assert rev.status_code == 200
    assert rev.json()["instructor_notes"] == "Hold brake slightly longer"

    # AI Coach Q&A chat
    chat = client.post(
        "/api/v1/virtual-coach/coach/chat",
        json={"question": "I don't understand how to perform a hill start.", "difficulty": "beginner"},
        headers={"Authorization": f"Bearer {stud_tok}"},
    )
    assert chat.status_code == 200
    assert chat.json()["recommended_lesson_code"] == "hill_start_basic"
    assert len(chat.json()["steps"]) >= 2

    # Grounded feedback endpoint
    fb = client.post(
        "/api/v1/virtual-coach/coach/feedback",
        json={"session_id": sess_id},
        headers={"Authorization": f"Bearer {stud_tok}"},
    )
    assert fb.status_code == 200
    assert "85/100" in fb.json()["summary"]
    assert st["id"] == data["student_id"]
