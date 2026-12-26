"""Phase 8 ORM models: VirtualDrivingLesson, SimulatorSession, Performance, Mistake, AIFeedback, LessonProgress."""

import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class LessonDifficulty(str, enum.Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"


class SessionStatus(str, enum.Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class VirtualDrivingLesson(Base):
    """Structured virtual driving lesson definition."""

    __tablename__ = "virtual_driving_lessons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lesson_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    scenario: Mapped[str] = mapped_column(String(64), nullable=False)
    difficulty: Mapped[LessonDifficulty] = mapped_column(
        Enum(LessonDifficulty, name="lesson_difficulty", values_callable=lambda e: [m.value for m in e]),
        default=LessonDifficulty.BEGINNER,
        nullable=False,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    learning_objectives: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    steps: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    completion_conditions: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SimulatorSession(Base):
    """Student simulator practice attempt."""

    __tablename__ = "simulator_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lesson_id: Mapped[int] = mapped_column(
        ForeignKey("virtual_driving_lessons.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus, name="sim_session_status", values_callable=lambda e: [m.value for m in e]),
        default=SessionStatus.IN_PROGRESS,
        nullable=False,
    )
    mode: Mapped[str] = mapped_column(String(20), default="3d", nullable=False)  # 3d | fallback_2d
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    instructor_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommended_practice: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    student = relationship("Student")
    lesson = relationship("VirtualDrivingLesson")
    performance: Mapped["SimulatorPerformance | None"] = relationship(
        back_populates="session", uselist=False, cascade="all, delete-orphan"
    )
    mistakes: Mapped[list["SimulatorMistake"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    ai_feedbacks: Mapped[list["AIFeedback"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class SimulatorPerformance(Base):
    """Deterministic backend-computed performance breakdown for a simulator session."""

    __tablename__ = "simulator_performances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("simulator_sessions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    completed_objectives: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    successful_actions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    improvement_suggestions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    session: Mapped["SimulatorSession"] = relationship(back_populates="performance")


class SimulatorMistake(Base):
    """Individual mistake event recorded during a simulator session."""

    __tablename__ = "simulator_mistakes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("simulator_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    mistake_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    penalty_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    occurred_at_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    session: Mapped["SimulatorSession"] = relationship(back_populates="mistakes")


class AIFeedback(Base):
    """Grounded AI educational feedback generated from recorded simulator performance."""

    __tablename__ = "ai_feedbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("simulator_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider_name: Mapped[str] = mapped_column(String(60), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    strengths: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    areas_to_improve: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    recommended_lesson_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    session: Mapped["SimulatorSession"] = relationship(back_populates="ai_feedbacks")


class LessonProgress(Base):
    """Tracks per-student completion and best score for each virtual driving lesson."""

    __tablename__ = "lesson_progress"
    __table_args__ = (UniqueConstraint("student_id", "lesson_id", name="uq_student_virtual_lesson"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lesson_id: Mapped[int] = mapped_column(
        ForeignKey("virtual_driving_lessons.id", ondelete="CASCADE"), index=True, nullable=False
    )
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    best_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("simulator_sessions.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
