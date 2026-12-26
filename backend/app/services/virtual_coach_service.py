"""Virtual Driving Coach services: 8 lessons, deterministic scoring, sessions, and AI feedback."""

from datetime import datetime, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ai.provider import CoachChatOutput, get_ai_provider
from app.core.audit import record_audit
from app.models.student import Student
from app.models.user import User, UserRole
from app.models.virtual_coach import (
    AIFeedback,
    LessonDifficulty,
    LessonProgress,
    SessionStatus,
    SimulatorMistake,
    SimulatorPerformance,
    SimulatorSession,
    VirtualDrivingLesson,
)
from app.schemas.virtual_coach import (
    CoachChatRequest,
    InstructorReviewRequest,
    LessonProgressOut,
    SessionCompleteTelemetryIn,
    SessionCreateRequest,
    SimulatorSessionOut,
    StudentVirtualProgressOut,
)

MISTAKE_PENALTIES: dict[str, tuple[int, str, str]] = {
    "collision": (20, "high", "Reduce speed near obstacles and maintain wider clearance."),
    "signal_violation": (20, "high", "Stop behind the white stop line before yellow/red lights."),
    "boundary_cross": (15, "medium", "Make smaller steering adjustments to stay inside boundaries."),
    "rollback": (15, "medium", "Hold the brake until the clutch reaches the biting point."),
    "engine_stall": (10, "medium", "Release the clutch smoothly while applying gentle throttle."),
    "lane_deviation": (10, "medium", "Look ahead to keep the vehicle centred in your lane."),
    "harsh_braking": (8, "low", "Anticipate stops earlier and apply progressive brake pressure."),
    "gear_mismatch": (5, "low", "Match gear selection to your current vehicle speed."),
    "unsafe_overtaking": (20, "high", "In India, overtake only from the right when clear — never across solid lines, at junctions, or with oncoming traffic."),
}

DEFAULT_VIRTUAL_LESSONS: list[dict] = [
    {
        "lesson_code": "basic_controls",
        "order_index": 1,
        "title": "Basic Vehicle Controls",
        "scenario": "basic_controls",
        "difficulty": LessonDifficulty.BEGINNER,
        "description": "Learn steering, smooth acceleration, progressive braking, and gear selection.",
        "learning_objectives": ["Select first gear", "Accelerate smoothly", "Steer through markers", "Stop smoothly"],
        "steps": [
            {"instruction": "Select 1st gear (press 1)", "expected_action": "gear_1"},
            {"instruction": "Accelerate smoothly (W / Up)", "expected_action": "accelerate_smooth"},
            {"instruction": "Steer smoothly through the markers (A / D)", "expected_action": "steer_left"},
            {"instruction": "Apply brake to stop smoothly (S / Down)", "expected_action": "brake_pressed"},
        ],
        "completion_conditions": {"min_score": 60},
    },
    {
        "lesson_code": "clutch_and_gears",
        "order_index": 2,
        "title": "Clutch and Gear Shifting",
        "scenario": "clutch_and_gears",
        "difficulty": LessonDifficulty.BEGINNER,
        "description": "Practice clutch biting point control, shifting 1st to 2nd gear, and avoiding stalls.",
        "learning_objectives": ["Reach clutch biting point", "Shift 1st -> 2nd gear", "Prevent engine stall"],
        "steps": [
            {"instruction": "Select 1st gear", "expected_action": "gear_1"},
            {"instruction": "Coordinate clutch biting point", "expected_action": "clutch_bite_reached"},
            {"instruction": "Shift to 2nd gear at cruising speed (press 2)", "expected_action": "gear_2"},
        ],
        "completion_conditions": {"min_score": 60},
    },
    {
        "lesson_code": "hill_start_basic",
        "order_index": 3,
        "title": "Hill Start",
        "scenario": "hill_start",
        "difficulty": LessonDifficulty.BEGINNER,
        "description": "Coordinate brake, clutch biting point, and accelerator on an incline without rollback.",
        "learning_objectives": ["Hold brake on incline", "Find biting point", "Move forward without rollback"],
        "steps": [
            {"instruction": "Hold vehicle stationary with brake", "expected_action": "brake_pressed"},
            {"instruction": "Select 1st gear", "expected_action": "gear_1"},
            {"instruction": "Release clutch to biting point", "expected_action": "clutch_bite_reached"},
            {"instruction": "Release handbrake and accelerate uphill", "expected_action": "accelerate_smooth"},
        ],
        "completion_conditions": {"min_score": 60},
    },
    {
        "lesson_code": "parallel_parking",
        "order_index": 4,
        "title": "Parallel Parking",
        "scenario": "parallel_parking",
        "difficulty": LessonDifficulty.INTERMEDIATE,
        "description": "Position parallel to the bay, reverse smoothly, counter-steer, and align within markers.",
        "learning_objectives": ["Select reverse gear", "Control reverse speed", "Align inside bay"],
        "steps": [
            {"instruction": "Select reverse gear (press 5 / R-gear)", "expected_action": "gear_reverse"},
            {"instruction": "Steer into the parallel bay", "expected_action": "steer_right"},
            {"instruction": "Align within bay boundaries", "expected_action": "park_aligned"},
        ],
        "completion_conditions": {"min_score": 60},
    },
    {
        "lesson_code": "reverse_parking",
        "order_index": 5,
        "title": "Reverse Parking",
        "scenario": "reverse_parking",
        "difficulty": LessonDifficulty.INTERMEDIATE,
        "description": "Reverse cleanly into a marked perpendicular bay using mirror awareness and steering control.",
        "learning_objectives": ["Use reverse gear", "Maintain boundary clearance", "Center in bay"],
        "steps": [
            {"instruction": "Select reverse gear", "expected_action": "gear_reverse"},
            {"instruction": "Reverse slowly and align in bay", "expected_action": "park_aligned"},
        ],
        "completion_conditions": {"min_score": 60},
    },
    {
        "lesson_code": "traffic_signals",
        "order_index": 6,
        "title": "Traffic Signals",
        "scenario": "traffic_signals",
        "difficulty": LessonDifficulty.BEGINNER,
        "description": "Respond safely to red, yellow, and green traffic lights and stop lines.",
        "learning_objectives": ["Stop before stop line on red", "Wait for green", "Proceed safely"],
        "steps": [
            {"instruction": "Stop behind the stop line on red signal", "expected_action": "stop_at_line"},
            {"instruction": "Proceed smoothly when signal turns green", "expected_action": "accelerate_smooth"},
        ],
        "completion_conditions": {"min_score": 60},
    },
    {
        "lesson_code": "lane_discipline",
        "order_index": 7,
        "title": "Lane Discipline",
        "scenario": "lane_discipline",
        "difficulty": LessonDifficulty.BEGINNER,
        "description": "Maintain lane centering, use indicators, and perform smooth lane changes.",
        "learning_objectives": ["Keep lane center", "Use indicator before lane change", "Steer smoothly"],
        "steps": [
            {"instruction": "Activate indicator", "expected_action": "indicator_on"},
            {"instruction": "Steer smoothly into adjacent lane", "expected_action": "steer_left"},
        ],
        "completion_conditions": {"min_score": 60},
    },
    {
        "lesson_code": "roundabouts",
        "order_index": 8,
        "title": "Roundabouts",
        "scenario": "roundabouts",
        "difficulty": LessonDifficulty.INTERMEDIATE,
        "description": "Approach at safe speed, yield to circulating traffic on the right, and exit cleanly.",
        "learning_objectives": ["Slow on approach", "Navigate roundabout lane", "Exit safely"],
        "steps": [
            {"instruction": "Slow down before roundabout entry", "expected_action": "brake_pressed"},
            {"instruction": "Navigate and exit roundabout smoothly", "expected_action": "roundabout_exit"},
        ],
        "completion_conditions": {"min_score": 60},
    },
    {
        "lesson_code": "overtaking_and_lane_changing",
        "order_index": 9,
        "title": "Overtaking & Safe Lane Changing",
        "scenario": "overtaking_and_lane_changing",
        "difficulty": LessonDifficulty.INTERMEDIATE,
        "description": "Practice Indian right-side overtaking: mirrors, blind spot, right signal, clear passing, and returning left.",
        "learning_objectives": [
            "Check mirrors and blind spot",
            "Signal right and overtake from the right",
            "Avoid solid-line and junction overtaking",
            "Return to left lane safely",
        ],
        "steps": [
            {"instruction": "Check rear-view and side mirrors (press M)", "expected_action": "mirror_check"},
            {"instruction": "Check right blind spot (press B)", "expected_action": "blind_spot_check"},
            {"instruction": "Activate right indicator (press I)", "expected_action": "indicator_on"},
            {"instruction": "Overtake slower vehicle from the right", "expected_action": "overtake_right"},
            {"instruction": "Return safely to the left lane", "expected_action": "return_left"},
        ],
        "completion_conditions": {"min_score": 60},
    },
]


def ensure_default_virtual_lessons(db: Session) -> list[VirtualDrivingLesson]:
    existing = set(db.scalars(select(VirtualDrivingLesson.lesson_code)).all())
    added = False
    for item in DEFAULT_VIRTUAL_LESSONS:
        if item["lesson_code"] not in existing:
            db.add(VirtualDrivingLesson(**item))
            added = True
    if added:
        db.commit()
    return list(
        db.scalars(
            select(VirtualDrivingLesson).order_by(VirtualDrivingLesson.order_index.asc())
        ).all()
    )


def evaluate_session_telemetry(
    lesson: VirtualDrivingLesson, telemetry: SessionCompleteTelemetryIn
) -> tuple[int, bool, list[str], list[dict], list[str]]:
    """Deterministic backend scoring engine (0-100) independent of any AI provider."""
    score = 100
    mistake_rows: list[dict] = []
    suggestions: list[str] = []
    seen_suggestions: set[str] = set()

    for m in telemetry.mistakes:
        penalty, severity, tip = MISTAKE_PENALTIES.get(
            m.mistake_type, (10, "medium", "Practice smooth, controlled inputs.")
        )
        score -= penalty
        mistake_rows.append(
            {
                "mistake_type": m.mistake_type,
                "severity": severity,
                "description": m.description.strip(),
                "penalty_points": penalty,
                "occurred_at_sec": m.occurred_at_sec,
            }
        )
        if tip not in seen_suggestions:
            suggestions.append(tip)
            seen_suggestions.add(tip)

    expected_actions = [s["expected_action"] for s in lesson.steps if "expected_action" in s]
    completed_set = set(telemetry.completed_actions)
    successful_actions = [act for act in expected_actions if act in completed_set]

    all_steps_done = all(act in completed_set for act in expected_actions)
    if not all_steps_done:
        score = min(score, 55)
        suggestions.append("Complete all lesson steps in sequence to pass the scenario.")

    score = max(0, min(100, score))
    min_pass = int(lesson.completion_conditions.get("min_score", 60))
    completed_objectives = all_steps_done and score >= min_pass

    return score, completed_objectives, successful_actions, mistake_rows, suggestions


def _resolve_student_for_user(db: Session, user: User) -> Student:
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No student profile is linked to this user account.",
        )
    return student


def _serialize_session(s: SimulatorSession) -> SimulatorSessionOut:
    return SimulatorSessionOut(
        id=s.id,
        student_id=s.student_id,
        student_name=s.student.full_name if s.student else None,
        lesson_id=s.lesson_id,
        lesson_code=s.lesson.lesson_code if s.lesson else None,
        lesson_title=s.lesson.title if s.lesson else None,
        status=s.status,
        mode=s.mode,
        started_at=s.started_at,
        completed_at=s.completed_at,
        duration_seconds=s.duration_seconds,
        instructor_notes=s.instructor_notes,
        recommended_practice=s.recommended_practice,
        performance=s.performance,
        mistakes=list(s.mistakes),
        ai_feedbacks=list(s.ai_feedbacks),
    )


def _load_session(db: Session, session_id: int) -> SimulatorSession:
    s = db.scalar(
        select(SimulatorSession)
        .options(
            selectinload(SimulatorSession.student),
            selectinload(SimulatorSession.lesson),
            selectinload(SimulatorSession.performance),
            selectinload(SimulatorSession.mistakes),
            selectinload(SimulatorSession.ai_feedbacks),
        )
        .where(SimulatorSession.id == session_id)
    )
    if s is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Simulator session not found.")
    return s


def _assert_session_access(s: SimulatorSession, actor: User) -> None:
    if actor.role in (UserRole.ADMIN, UserRole.INSTRUCTOR):
        return
    if actor.role == UserRole.STUDENT and s.student and s.student.user_id == actor.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this simulator session.",
    )


def start_simulator_session(
    db: Session, payload: SessionCreateRequest, actor: User, request: Request | None = None
) -> SimulatorSessionOut:
    ensure_default_virtual_lessons(db)
    lesson = db.get(VirtualDrivingLesson, payload.lesson_id)
    if lesson is None or not lesson.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Virtual lesson not found.")

    student = _resolve_student_for_user(db, actor)
    session_obj = SimulatorSession(
        student_id=student.id,
        lesson_id=lesson.id,
        status=SessionStatus.IN_PROGRESS,
        mode=payload.mode,
    )
    db.add(session_obj)
    db.flush()
    record_audit(
        db,
        action="virtual_coach.session_started",
        resource_type="simulator_session",
        actor_user_id=actor.id,
        resource_id=str(session_obj.id),
        request=request,
    )
    db.commit()
    return _serialize_session(_load_session(db, session_obj.id))


def complete_simulator_session(
    db: Session,
    session_id: int,
    telemetry: SessionCompleteTelemetryIn,
    actor: User,
    request: Request | None = None,
) -> SimulatorSessionOut:
    s = _load_session(db, session_id)
    if actor.role == UserRole.STUDENT and (not s.student or s.student.user_id != actor.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify another student's session.")
    if s.status == SessionStatus.COMPLETED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Session already completed.")

    score, completed_obj, ok_actions, mistake_rows, suggestions = evaluate_session_telemetry(
        s.lesson, telemetry
    )

    s.status = SessionStatus.COMPLETED
    s.completed_at = datetime.now(timezone.utc)
    s.duration_seconds = telemetry.duration_seconds

    perf = SimulatorPerformance(
        session_id=s.id,
        score=score,
        completed_objectives=completed_obj,
        successful_actions=ok_actions,
        metrics_json=telemetry.metrics,
        improvement_suggestions=suggestions,
    )
    db.add(perf)

    for m in mistake_rows:
        db.add(SimulatorMistake(session_id=s.id, **m))

    # Update LessonProgress
    prog = db.scalar(
        select(LessonProgress).where(
            LessonProgress.student_id == s.student_id, LessonProgress.lesson_id == s.lesson_id
        )
    )
    if prog is None:
        prog = LessonProgress(
            student_id=s.student_id,
            lesson_id=s.lesson_id,
            is_completed=completed_obj,
            best_score=score,
            attempts_count=1,
            last_session_id=s.id,
        )
        db.add(prog)
    else:
        prog.attempts_count += 1
        prog.best_score = max(prog.best_score, score)
        prog.is_completed = prog.is_completed or completed_obj
        prog.last_session_id = s.id

    # Generate grounded AI feedback (never invents events)
    provider = get_ai_provider()
    fb_out = provider.generate_session_feedback(
        lesson_code=s.lesson.lesson_code,
        lesson_title=s.lesson.title,
        score=score,
        successful_actions=ok_actions,
        mistakes=mistake_rows,
        suggestions=suggestions,
    )
    db.add(
        AIFeedback(
            session_id=s.id,
            provider_name=provider.name,
            summary=fb_out.summary,
            strengths=fb_out.strengths,
            areas_to_improve=fb_out.areas_to_improve,
            recommended_lesson_code=fb_out.recommended_lesson_code,
        )
    )

    record_audit(
        db,
        action="virtual_coach.session_completed",
        resource_type="simulator_session",
        actor_user_id=actor.id,
        resource_id=str(s.id),
        request=request,
        details={"score": score, "completed": completed_obj},
    )
    db.commit()
    db.expire_all()
    return _serialize_session(_load_session(db, s.id))


def get_student_virtual_progress(db: Session, student_id: int, actor: User) -> StudentVirtualProgressOut:
    lessons = ensure_default_virtual_lessons(db)
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    if actor.role == UserRole.STUDENT and student.user_id != actor.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    prog_map = {
        p.lesson_id: p
        for p in db.scalars(select(LessonProgress).where(LessonProgress.student_id == student.id)).all()
    }
    items: list[LessonProgressOut] = []
    completed_count = 0
    recommended = None

    for l in lessons:
        p = prog_map.get(l.id)
        is_done = bool(p and p.is_completed)
        if is_done:
            completed_count += 1
        elif recommended is None:
            recommended = l.lesson_code
        items.append(
            LessonProgressOut(
                lesson_id=l.id,
                lesson_code=l.lesson_code,
                lesson_title=l.title,
                is_completed=is_done,
                best_score=p.best_score if p else 0,
                attempts_count=p.attempts_count if p else 0,
                last_session_id=p.last_session_id if p else None,
            )
        )

    total = len(lessons)
    pct = round((completed_count / total) * 100.0, 1) if total > 0 else 0.0
    return StudentVirtualProgressOut(
        total_lessons=total,
        completed_lessons=completed_count,
        progress_percent=pct,
        recommended_lesson_code=recommended,
        lessons=items,
    )


def list_sessions(db: Session, actor: User, student_id: int | None = None) -> list[SimulatorSessionOut]:
    stmt = select(SimulatorSession).options(
        selectinload(SimulatorSession.student),
        selectinload(SimulatorSession.lesson),
        selectinload(SimulatorSession.performance),
        selectinload(SimulatorSession.mistakes),
        selectinload(SimulatorSession.ai_feedbacks),
    )
    if actor.role == UserRole.STUDENT:
        st = _resolve_student_for_user(db, actor)
        stmt = stmt.where(SimulatorSession.student_id == st.id)
    elif student_id is not None:
        stmt = stmt.where(SimulatorSession.student_id == student_id)

    rows = list(db.scalars(stmt.order_by(SimulatorSession.id.desc()).limit(50)).all())
    return [_serialize_session(r) for r in rows]


def review_session_by_instructor(
    db: Session,
    session_id: int,
    payload: InstructorReviewRequest,
    actor: User,
    request: Request | None = None,
) -> SimulatorSessionOut:
    s = _load_session(db, session_id)
    if payload.instructor_notes is not None:
        s.instructor_notes = payload.instructor_notes.strip() if payload.instructor_notes else None
    if payload.recommended_practice is not None:
        s.recommended_practice = (
            payload.recommended_practice.strip() if payload.recommended_practice else None
        )
    s.reviewed_by_user_id = actor.id
    record_audit(
        db,
        action="virtual_coach.session_reviewed",
        resource_type="simulator_session",
        actor_user_id=actor.id,
        resource_id=str(s.id),
        request=request,
    )
    db.commit()
    db.expire_all()
    return _serialize_session(_load_session(db, s.id))


def ask_ai_coach(db: Session, payload: CoachChatRequest, actor: User) -> CoachChatOutput:
    ensure_default_virtual_lessons(db)
    context_summary = "general_learner"
    if actor.role == UserRole.STUDENT:
        st = db.scalar(select(Student).where(Student.user_id == actor.id))
        if st:
            completed = db.scalars(
                select(LessonProgress.lesson_id).where(
                    LessonProgress.student_id == st.id, LessonProgress.is_completed.is_(True)
                )
            ).all()
            context_summary = f"completed_lessons_count={len(completed)}"

    provider = get_ai_provider()
    return provider.answer_question(
        question=payload.question, difficulty=payload.difficulty, context_summary=context_summary
    )
