"""Phase 9 ORM models: DrivingVideo, VideoAnalysisJob, Result, DetectionEvent, Review, ModelVersion."""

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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AnalysisJobStatus(str, enum.Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ReviewDecision(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    UNCERTAIN = "uncertain"


class AnalysisModelVersion(Base):
    """Tracks which CV model/pipeline version produced an analysis result."""

    __tablename__ = "analysis_model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DrivingVideo(Base):
    """Protected recorded driving video with explicit student consent and retention policy."""

    __tablename__ = "driving_videos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    booking_id: Mapped[int | None] = mapped_column(
        ForeignKey("bookings.id", ondelete="SET NULL"), index=True, nullable=True
    )
    consent_granted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_purpose: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    retention_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uploaded_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    student = relationship("Student")
    jobs: Mapped[list["VideoAnalysisJob"]] = relationship(
        back_populates="video", cascade="all, delete-orphan"
    )


class VideoAnalysisJob(Base):
    """Asynchronous background processing job for a recorded driving video."""

    __tablename__ = "video_analysis_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    video_id: Mapped[int] = mapped_column(
        ForeignKey("driving_videos.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[AnalysisJobStatus] = mapped_column(
        Enum(AnalysisJobStatus, name="analysis_job_status", values_callable=lambda e: [m.value for m in e]),
        default=AnalysisJobStatus.QUEUED,
        index=True,
        nullable=False,
    )
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sample_fps: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    process_width: Mapped[int] = mapped_column(Integer, default=640, nullable=False)
    confidence_threshold: Mapped[float] = mapped_column(Float, default=0.45, nullable=False)
    processing_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    video: Mapped["DrivingVideo"] = relationship(back_populates="jobs")
    result: Mapped["DrivingAnalysisResult | None"] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )


class DrivingAnalysisResult(Base):
    """Aggregated computer vision observations for a completed analysis job."""

    __tablename__ = "driving_analysis_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("video_analysis_jobs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    model_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("analysis_model_versions.id", ondelete="SET NULL"), nullable=True
    )
    frames_analyzed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    seatbelt_status: Mapped[str] = mapped_column(String(40), default="insufficient_visibility", nullable=False)
    dominant_head_orientation: Mapped[str] = mapped_column(String(40), default="uncertain", nullable=False)
    hand_position_status: Mapped[str] = mapped_column(String(40), default="insufficient_visibility", nullable=False)
    posture_status: Mapped[str] = mapped_column(String(40), default="insufficient_visibility", nullable=False)
    summary_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    job: Mapped["VideoAnalysisJob"] = relationship(back_populates="result")
    model_version = relationship("AnalysisModelVersion")
    events: Mapped[list["DrivingDetectionEvent"]] = relationship(
        back_populates="result", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["InstructorAnalysisReview"]] = relationship(
        back_populates="result", cascade="all, delete-orphan"
    )


class DrivingDetectionEvent(Base):
    """Timestamped observable CV event requiring human instructor review."""

    __tablename__ = "driving_detection_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    result_id: Mapped[int] = mapped_column(
        ForeignKey("driving_analysis_results.id", ondelete="CASCADE"), index=True, nullable=False
    )
    timestamp_sec: Mapped[float] = mapped_column(Float, nullable=False)
    module_name: Mapped[str] = mapped_column(String(60), nullable=False)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    observation_kind: Mapped[str] = mapped_column(String(20), default="direct", nullable=False)  # direct | inferred
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    review_status: Mapped[ReviewDecision] = mapped_column(
        Enum(ReviewDecision, name="review_decision", values_callable=lambda e: [m.value for m in e]),
        default=ReviewDecision.PENDING,
        index=True,
        nullable=False,
    )
    instructor_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    result: Mapped["DrivingAnalysisResult"] = relationship(back_populates="events")


class InstructorAnalysisReview(Base):
    """Overall instructor review and practice recommendation for a CV analysis result."""

    __tablename__ = "instructor_analysis_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    result_id: Mapped[int] = mapped_column(
        ForeignKey("driving_analysis_results.id", ondelete="CASCADE"), index=True, nullable=False
    )
    instructor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommended_practice: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    result: Mapped["DrivingAnalysisResult"] = relationship(back_populates="reviews")
