"""Phase 11 models: AI Learning & Assessment System (topics, question bank, attempts, answers, settings)."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LearningTopic(Base):
    __tablename__ = "learning_topics"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="road_rules")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    curated_summary: Mapped[str] = mapped_column(Text, nullable=False)
    key_rules_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    source_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    questions: Mapped[list["AssessmentQuestion"]] = relationship(
        back_populates="topic", cascade="all, delete-orphan"
    )


class AssessmentQuestion(Base):
    __tablename__ = "assessment_questions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("learning_topics.id"), index=True, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="beginner")
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[list] = mapped_column(JSON, nullable=False)
    correct_option_index: Mapped[int] = mapped_column(Integer, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    source_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    generation_source: Mapped[str] = mapped_column(String(32), nullable=False, default="curated")
    approval_status: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="pending")
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    topic: Mapped["LearningTopic"] = relationship(back_populates="questions")


class AssessmentAttempt(Base):
    __tablename__ = "assessment_attempts"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("learning_topics.id"), index=True, nullable=True)
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False, default="beginner")
    question_count: Mapped[int] = mapped_column(Integer, nullable=False)
    timed_mode: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    time_limit_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="in_progress")
    question_order_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    score_correct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accuracy_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))

    answers: Mapped[list["AssessmentAttemptAnswer"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )


class AssessmentAttemptAnswer(Base):
    __tablename__ = "assessment_attempt_answers"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    attempt_id: Mapped[int] = mapped_column(ForeignKey("assessment_attempts.id"), index=True, nullable=False)
    question_id: Mapped[int] = mapped_column(ForeignKey("assessment_questions.id"), index=True, nullable=False)
    selected_option_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    attempt: Mapped["AssessmentAttempt"] = relationship(back_populates="answers")


class AssessmentSettings(Base):
    __tablename__ = "assessment_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    ai_generation_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    default_timed_seconds_per_question: Mapped[int] = mapped_column(Integer, nullable=False, default=45)
    max_ai_generations_per_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    updated_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
