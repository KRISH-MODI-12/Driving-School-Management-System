"""Driving progress ORM models: Skill assessments and theory tests."""

import enum
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SkillRating(str, enum.Enum):
    NOT_STARTED = "not_started"
    LEARNING = "learning"
    NEEDS_PRACTICE = "needs_practice"
    COMPETENT = "competent"


STANDARD_DRIVING_SKILLS: list[str] = [
    "Basic vehicle controls",
    "Starting and stopping",
    "Clutch and gear control",
    "Steering control",
    "Lane discipline",
    "Mirror usage",
    "Indicator usage",
    "Braking",
    "Reverse driving",
    "Parallel parking",
    "Hill start",
    "Traffic signal understanding",
    "Road awareness",
    "Defensive driving",
    "Parking and manoeuvring",
]


class DrivingSkillAssessment(Base):
    """Historical driving skill assessment record (never silently overwritten)."""

    __tablename__ = "driving_skill_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    booking_id: Mapped[int | None] = mapped_column(
        ForeignKey("bookings.id", ondelete="SET NULL"), index=True, nullable=True
    )
    instructor_id: Mapped[int | None] = mapped_column(
        ForeignKey("instructors.id", ondelete="SET NULL"), index=True, nullable=True
    )
    skill_name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    rating: Mapped[SkillRating] = mapped_column(
        Enum(SkillRating, name="skill_rating", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommendation: Mapped[str | None] = mapped_column(String(255), nullable=True)
    assessed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    student = relationship("Student")
    instructor = relationship("Instructor")


class TheoryTest(Base):
    """Theory test attempt and score history."""

    __tablename__ = "theory_tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    test_date: Mapped[date] = mapped_column(Date, nullable=False)
    question_count: Mapped[int] = mapped_column(Integer, nullable=False)
    correct_answers: Mapped[int] = mapped_column(Integer, nullable=False)
    score_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    passing_threshold_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    student = relationship("Student")
