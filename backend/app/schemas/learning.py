"""Pydantic schemas for Phase 11 AI Learning & Assessment System."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

DifficultyLevel = Literal["beginner", "intermediate", "advanced"]
QuestionCountOption = Literal[5, 10, 20, 30]


class LearningTopicOut(BaseModel):
    id: int
    slug: str
    title: str
    category: str
    description: str
    curated_summary: str
    key_rules: list[str]
    source_reference: str
    order_index: int
    is_active: bool
    approved_question_count: int = 0


class LearningTopicCreate(BaseModel):
    slug: str = Field(min_length=3, max_length=80)
    title: str = Field(min_length=3, max_length=160)
    category: str = Field(min_length=2, max_length=80, default="road_rules")
    description: str = Field(min_length=10, max_length=2000)
    curated_summary: str = Field(min_length=10, max_length=4000)
    key_rules: list[str] = Field(min_length=1, max_length=20)
    source_reference: str = Field(min_length=3, max_length=255)
    order_index: int = Field(default=1, ge=1, le=100)


class LearningTopicUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, min_length=10, max_length=2000)
    curated_summary: str | None = Field(default=None, min_length=10, max_length=4000)
    key_rules: list[str] | None = None
    source_reference: str | None = Field(default=None, min_length=3, max_length=255)
    is_active: bool | None = None


class GeneratedMCQItem(BaseModel):
    question_text: str = Field(min_length=10, max_length=1000)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_option_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=10, max_length=1500)
    source_reference: str = Field(min_length=3, max_length=255)

    @field_validator("options")
    @classmethod
    def validate_four_non_empty_options(cls, v: list[str]) -> list[str]:
        cleaned = [opt.strip() for opt in v]
        if len(cleaned) != 4 or any(not opt for opt in cleaned):
            raise ValueError("Exactly 4 non-empty options are required.")
        if len(set(opt.lower() for opt in cleaned)) < 4:
            raise ValueError("Options must be distinct.")
        return cleaned


class GeneratedMCQBatch(BaseModel):
    questions: list[GeneratedMCQItem] = Field(min_length=1, max_length=20)


class MCQGenerateRequest(BaseModel):
    topic_id: int
    difficulty: DifficultyLevel = "beginner"
    question_count: int = Field(default=5, ge=1, le=15)
    language: str = Field(default="en", min_length=2, max_length=16)
    include_explanation: bool = True


class AssessmentQuestionAdminOut(BaseModel):
    id: int
    topic_id: int
    topic_title: str
    difficulty: str
    language: str
    question_text: str
    options: list[str]
    correct_option_index: int
    explanation: str
    source_reference: str
    generation_source: str
    approval_status: str
    created_at: datetime


class AssessmentQuestionReviewUpdate(BaseModel):
    approval_status: Literal["pending", "approved", "rejected"] | None = None
    question_text: str | None = Field(default=None, min_length=10, max_length=1000)
    options: list[str] | None = Field(default=None, min_length=4, max_length=4)
    correct_option_index: int | None = Field(default=None, ge=0, le=3)
    explanation: str | None = Field(default=None, min_length=10, max_length=1500)
    difficulty: DifficultyLevel | None = None


class AssessmentStartRequest(BaseModel):
    topic_id: int | None = None
    difficulty: DifficultyLevel = "beginner"
    question_count: QuestionCountOption = 5
    timed_mode: bool = False


class AttemptQuestionStudentOut(BaseModel):
    question_id: int
    topic_id: int
    topic_title: str
    difficulty: str
    question_text: str
    options: list[str]


class AttemptStartOut(BaseModel):
    attempt_id: int
    topic_id: int | None
    difficulty: str
    question_count: int
    timed_mode: bool
    time_limit_seconds: int | None
    started_at: datetime
    status: str
    educational_disclaimer: str = (
        "Educational practice test only — not an official RTO examination."
    )
    questions: list[AttemptQuestionStudentOut]


class AttemptAnswerSubmission(BaseModel):
    question_id: int
    selected_option_index: int | None = Field(default=None, ge=0, le=3)


class AttemptSubmitRequest(BaseModel):
    answers: list[AttemptAnswerSubmission]


class AttemptAnswerReviewOut(BaseModel):
    question_id: int
    topic_title: str
    question_text: str
    options: list[str]
    selected_option_index: int | None
    correct_option_index: int
    is_correct: bool
    explanation: str
    source_reference: str


class AttemptDetailOut(BaseModel):
    attempt_id: int
    topic_id: int | None
    topic_title: str
    difficulty: str
    question_count: int
    timed_mode: bool
    time_limit_seconds: int | None
    started_at: datetime
    submitted_at: datetime | None
    duration_seconds: int | None
    status: str
    score_correct: int
    total_questions: int
    accuracy_pct: float
    educational_disclaimer: str = (
        "Educational practice test only — not an official RTO examination."
    )
    answers: list[AttemptAnswerReviewOut] = []


class TopicPerformancePoint(BaseModel):
    topic_id: int
    topic_title: str
    attempts_count: int
    questions_answered: int
    correct_answers: int
    accuracy_pct: float


class AttemptTrendPoint(BaseModel):
    attempt_id: int
    submitted_at: datetime
    topic_title: str
    difficulty: str
    score_correct: int
    total_questions: int
    accuracy_pct: float


class StudentLearningProgressOut(BaseModel):
    completed_tests: int
    overall_accuracy_pct: float
    total_questions_answered: int
    total_correct: int
    weak_topics: list[TopicPerformancePoint]
    topic_performance: list[TopicPerformancePoint]
    score_trend: list[AttemptTrendPoint]
    recommended_topics: list[str]
    educational_disclaimer: str = (
        "Practice analytics reflect DriveX mock tests only and do not constitute RTO certification."
    )


class AssessmentSettingsOut(BaseModel):
    ai_generation_enabled: bool
    default_timed_seconds_per_question: int
    max_ai_generations_per_hour: int
    configured_ai_provider: str
    configured_ai_model: str


class AssessmentSettingsUpdate(BaseModel):
    ai_generation_enabled: bool | None = None
    default_timed_seconds_per_question: int | None = Field(default=None, ge=15, le=180)
    max_ai_generations_per_hour: int | None = Field(default=None, ge=1, le=100)


class StudentPerformanceSummaryOut(BaseModel):
    student_id: int
    student_code: str
    student_name: str
    completed_tests: int
    overall_accuracy_pct: float
    weak_topics: list[str]
    recommended_topics: list[str]
    last_attempt_at: datetime | None
