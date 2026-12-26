"""Pydantic v2 schemas for Phase 9 Computer Vision Driving Analysis."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.driving_analysis import AnalysisJobStatus, ReviewDecision


class VideoJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    video_id: int
    student_id: int | None = None
    student_name: str | None = None
    original_filename: str | None = None
    status: AnalysisJobStatus
    progress_percent: int
    sample_fps: float
    process_width: int
    confidence_threshold: float
    processing_time_ms: int | None
    error_message: str | None
    result_id: int | None = None
    created_at: datetime
    completed_at: datetime | None


class DetectionEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    result_id: int
    timestamp_sec: float
    module_name: str
    event_type: str
    observation_kind: str
    label: str
    confidence: float
    review_status: ReviewDecision
    instructor_comment: str | None
    reviewed_at: datetime | None


class InstructorReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    result_id: int
    comments: str | None
    recommended_practice: str | None
    created_at: datetime


class AnalysisResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    student_id: int
    student_name: str | None = None
    frames_analyzed: int
    seatbelt_status: str
    dominant_head_orientation: str
    hand_position_status: str
    posture_status: str
    summary_json: dict
    events: list[DetectionEventOut] = []
    reviews: list[InstructorReviewOut] = []
    created_at: datetime


class EventReviewRequest(BaseModel):
    review_status: ReviewDecision
    instructor_comment: str | None = Field(default=None, max_length=500)


class OverallReviewCreate(BaseModel):
    comments: str | None = Field(default=None, max_length=1000)
    recommended_practice: str | None = Field(default=None, max_length=255)


class CVAdminDashboardOut(BaseModel):
    total_videos: int
    queued_jobs: int
    processing_jobs: int
    completed_analyses: int
    failed_analyses: int
    pending_event_reviews: int
    avg_processing_time_ms: int
    common_accepted_observations: list[dict]
