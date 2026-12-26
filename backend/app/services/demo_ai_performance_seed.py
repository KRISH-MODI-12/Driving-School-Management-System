"""Deterministic, idempotent multi-week demo performance seeder for AI & Progress Reports."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.learning import AssessmentAttempt, LearningTopic
from app.models.student import Student
from app.models.virtual_coach import (
    LessonDifficulty,
    SessionStatus,
    SimulatorMistake,
    SimulatorPerformance,
    SimulatorSession,
    VirtualDrivingLesson,
)

DEMO_AI_TAG = "[DEMO-AI-PERF]"

MISTAKE_CATALOG = [
    ("improper_mirror_checking", "medium", "Delayed center/side mirror check before lane change."),
    ("sudden_braking", "high", "Abrupt brake application approaching urban intersection."),
    ("incorrect_lane_positioning", "medium", "Drifted slightly right of left-hand lane boundary."),
    ("poor_reverse_parking", "low", "Required extra steering correction during reverse bay entry."),
    ("inconsistent_turning_technique", "medium", "Entered left corner slightly wide at 25 km/h."),
]


def _ensure_demo_lessons_and_topic(db: Session) -> tuple[list[VirtualDrivingLesson], LearningTopic]:
    lessons = list(
        db.scalars(select(VirtualDrivingLesson).order_by(VirtualDrivingLesson.order_index.asc())).all()
    )
    if not lessons:
        lessons = [
            VirtualDrivingLesson(
                lesson_code="basic_controls",
                order_index=1,
                title="Basic Controls & Cockpit",
                scenario="training_ground",
                difficulty=LessonDifficulty.BEGINNER,
                description="Cockpit controls, mirrors, and smooth start/stop.",
                learning_objectives=["Check mirrors", "Smooth braking"],
                steps=[],
                completion_conditions={},
            ),
            VirtualDrivingLesson(
                lesson_code="lane_discipline",
                order_index=2,
                title="Indian Left-Hand Lane Discipline",
                scenario="suburban_road",
                difficulty=LessonDifficulty.INTERMEDIATE,
                description="Maintain left-hand lane and safe overtaking.",
                learning_objectives=["Stay left", "Signal before turns"],
                steps=[],
                completion_conditions={},
            ),
            VirtualDrivingLesson(
                lesson_code="reverse_parking",
                order_index=3,
                title="Reverse & Parallel Parking",
                scenario="parking_bay",
                difficulty=LessonDifficulty.INTERMEDIATE,
                description="Controlled reversing using mirrors.",
                learning_objectives=["Align bay", "Smooth clutch control"],
                steps=[],
                completion_conditions={},
            ),
        ]
        db.add_all(lessons)
        db.flush()

    topic = db.scalar(select(LearningTopic).order_by(LearningTopic.id.asc()))
    if topic is None:
        topic = LearningTopic(
            slug="indian-road-rules-demo",
            title="Indian Road Rules & Traffic Signs",
            description="Core CMVR traffic rules, signals, and safe driving practices.",
            curated_summary="Summary of Indian CMVR road rules, right-of-way, and traffic signs.",
            source_reference="CMVR / MoRTH",
            is_active=True,
        )
        db.add(topic)
        db.flush()

    return lessons, topic


def seed_demo_ai_performance_data(db: Session) -> dict[str, int]:
    """Idempotently seed 6 weeks of simulator sessions, mistakes, and theory attempts for demo students."""
    lessons, topic = _ensure_demo_lessons_and_topic(db)
    demo_students = list(
        db.scalars(
            select(Student)
            .where(
                (Student.student_code.like("DEMO-STU-%"))
                | (Student.email == "demo.student@drivex.app")
            )
            .order_by(Student.id.asc())
        ).all()
    )

    now = datetime.now(timezone.utc)
    sim_created = 0
    test_created = 0

    for idx, stu in enumerate(demo_students):
        # Deterministic level & trajectory per student
        tier = idx % 3  # 0: beginner, 1: intermediate, 2: advanced
        base_sim = 54 + (idx % 7) * 2 if tier == 0 else (66 + (idx % 6) * 2 if tier == 1 else 78 + (idx % 5) * 2)
        base_test = 55 + (idx % 5) * 3 if tier == 0 else (68 + (idx % 5) * 2 if tier == 1 else 80 + (idx % 4) * 3)

        # Check if already seeded for this student
        existing_sim = db.scalar(
            select(SimulatorSession.id).where(
                SimulatorSession.student_id == stu.id,
                SimulatorSession.instructor_notes.like(f"{DEMO_AI_TAG}%"),
            )
        )
        if existing_sim is None:
            for wk in range(6):
                days_ago = (5 - wk) * 7 + (idx % 3)
                sess_dt = now - timedelta(days=days_ago, hours=2)
                score = min(98, base_sim + wk * (3 if tier != 0 else 4) + ((idx + wk) % 3))
                lesson = lessons[(idx + wk) % len(lessons)]
                sess = SimulatorSession(
                    student_id=stu.id,
                    lesson_id=lesson.id,
                    status=SessionStatus.COMPLETED,
                    mode="3d",
                    started_at=sess_dt,
                    completed_at=sess_dt + timedelta(minutes=25),
                    duration_seconds=1500,
                    instructor_notes=f"{DEMO_AI_TAG} Week {wk + 1} simulator drill",
                )
                db.add(sess)
                db.flush()

                db.add(
                    SimulatorPerformance(
                        session_id=sess.id,
                        score=score,
                        completed_objectives=score >= 65,
                        successful_actions=["brake_pressed", "mirror_check", "indicator_on"],
                        metrics_json={"is_simulated_demo": True, "week": wk + 1},
                        improvement_suggestions=["Maintain steady lane position and early mirror scan."],
                        created_at=sess_dt,
                    )
                )

                # Attach 1-2 mistakes in earlier weeks (more for beginner/intermediate)
                mistake_count = 2 if (tier == 0 and wk < 4) else (1 if wk < 4 else 0)
                for m_i in range(mistake_count):
                    m_type, sev, desc = MISTAKE_CATALOG[(idx + wk + m_i) % len(MISTAKE_CATALOG)]
                    db.add(
                        SimulatorMistake(
                            session_id=sess.id,
                            mistake_type=m_type,
                            severity=sev,
                            description=desc,
                            penalty_points=5 if sev == "medium" else 8,
                            occurred_at_sec=120.0 + m_i * 95.0,
                        )
                    )
                sim_created += 1

        existing_test = db.scalar(
            select(AssessmentAttempt.id).where(
                AssessmentAttempt.student_id == stu.id,
                AssessmentAttempt.status == "completed",
            )
        )
        if existing_test is None:
            for t_idx in range(4):
                days_ago = (3 - t_idx) * 10 + (idx % 4)
                t_dt = now - timedelta(days=days_ago, hours=1)
                acc = min(98, base_test + t_idx * 4 + ((idx + t_idx) % 3))
                correct = max(1, round((acc / 100.0) * 20))
                db.add(
                    AssessmentAttempt(
                        student_id=stu.id,
                        topic_id=topic.id,
                        difficulty="beginner" if tier == 0 else "intermediate",
                        question_count=20,
                        timed_mode=True,
                        time_limit_seconds=900,
                        started_at=t_dt,
                        submitted_at=t_dt + timedelta(minutes=11),
                        duration_seconds=660,
                        status="completed",
                        question_order_json=[],
                        score_correct=correct,
                        total_questions=20,
                        accuracy_pct=Decimal(f"{(correct / 20) * 100:.2f}"),
                    )
                )
                test_created += 1

    db.commit()
    return {"simulator_sessions_created": sim_created, "theory_attempts_created": test_created}
