"""Pydantic v2 schemas for Phase 6 Driving Progress & Theory Tests."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.progress import SkillRating


class SkillAssessmentCreate(BaseModel):
    student_id: int
    booking_id: int | None = None
    skill_name: str = Field(min_length=2, max_length=100)
    rating: SkillRating
    notes: str | None = Field(default=None, max_length=1000)
    recommendation: str | None = Field(default=None, max_length=255)


class SkillAssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    booking_id: int | None
    instructor_id: int | None
    instructor_name: str | None = None
    skill_name: str
    rating: SkillRating
    notes: str | None
    recommendation: str | None
    assessed_at: datetime


class TheoryTestCreate(BaseModel):
    student_id: int
    test_date: date | None = None
    question_count: int = Field(ge=1, le=200)
    correct_answers: int = Field(ge=0, le=200)
    passing_threshold_percent: Decimal | None = Field(default=None, ge=Decimal("1.00"), le=Decimal("100.00"))
    notes: str | None = Field(default=None, max_length=1000)


class TheoryTestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    test_date: date
    question_count: int
    correct_answers: int
    score_percent: Decimal
    passing_threshold_percent: Decimal
    passed: bool
    attempt_number: int
    notes: str | None
    created_at: datetime


class StudentProgressSummaryOut(BaseModel):
    student_id: int
    student_name: str
    student_code: str
    standard_skills: list[str]
    latest_skills: dict[str, SkillAssessmentOut]
    assessment_history: list[SkillAssessmentOut]
    theory_tests: list[TheoryTestOut]
    completed_lessons: list[dict]
