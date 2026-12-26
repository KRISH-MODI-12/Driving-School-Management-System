"""Pydantic v2 schemas for Phase 8 AI Driving Coach & 3D Simulator."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.virtual_coach import LessonDifficulty, SessionStatus


class VirtualLessonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lesson_code: str
    order_index: int
    title: str
    scenario: str
    difficulty: LessonDifficulty
    description: str
    learning_objectives: list[str]
    steps: list[dict]
    completion_conditions: dict


class SessionCreateRequest(BaseModel):
    lesson_id: int
    mode: Literal["3d", "fallback_2d"] = "3d"


class MistakeEventIn(BaseModel):
    mistake_type: Literal[
        "collision",
        "signal_violation",
        "boundary_cross",
        "rollback",
        "engine_stall",
        "harsh_braking",
        "lane_deviation",
        "gear_mismatch",
        "unsafe_overtaking",
    ]
    description: str = Field(min_length=3, max_length=255)
    occurred_at_sec: float = Field(default=0.0, ge=0.0, le=7200.0)


class SessionCompleteTelemetryIn(BaseModel):
    duration_seconds: int = Field(ge=1, le=7200)
    completed_actions: list[str] = []
    mistakes: list[MistakeEventIn] = []
    metrics: dict[str, float | int | bool | str] = {}


class MistakeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    mistake_type: str
    severity: str
    description: str
    penalty_points: int
    occurred_at_sec: float


class PerformanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    score: int
    completed_objectives: bool
    successful_actions: list[str]
    metrics_json: dict
    improvement_suggestions: list[str]


class AIFeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider_name: str
    summary: str
    strengths: list[str]
    areas_to_improve: list[str]
    recommended_lesson_code: str | None
    created_at: datetime


class SimulatorSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    student_name: str | None = None
    lesson_id: int
    lesson_code: str | None = None
    lesson_title: str | None = None
    status: SessionStatus
    mode: str
    started_at: datetime
    completed_at: datetime | None
    duration_seconds: int
    instructor_notes: str | None
    recommended_practice: str | None
    performance: PerformanceOut | None = None
    mistakes: list[MistakeOut] = []
    ai_feedbacks: list[AIFeedbackOut] = []


class LessonProgressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    lesson_id: int
    lesson_code: str
    lesson_title: str
    is_completed: bool
    best_score: int
    attempts_count: int
    last_session_id: int | None


class StudentVirtualProgressOut(BaseModel):
    total_lessons: int
    completed_lessons: int
    progress_percent: float
    recommended_lesson_code: str | None
    lessons: list[LessonProgressOut]


class CoachChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    difficulty: Literal["beginner", "intermediate"] = "beginner"


class CoachFeedbackRequest(BaseModel):
    session_id: int


class InstructorReviewRequest(BaseModel):
    instructor_notes: str | None = Field(default=None, max_length=1000)
    recommended_practice: str | None = Field(default=None, max_length=255)
