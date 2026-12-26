"""Business services for Phase 9 video upload, consent, background CV processing, and instructor review."""

import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.cv.pipeline import DrivingVideoAnalysisPipeline
from app.models.driving_analysis import (
    AnalysisJobStatus,
    AnalysisModelVersion,
    DrivingAnalysisResult,
    DrivingDetectionEvent,
    DrivingVideo,
    InstructorAnalysisReview,
    ReviewDecision,
    VideoAnalysisJob,
)
from app.models.instructor import Instructor, StudentInstructorAssignment
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.driving_analysis import (
    AnalysisResultOut,
    CVAdminDashboardOut,
    EventReviewRequest,
    OverallReviewCreate,
    VideoJobOut,
)

ALLOWED_VIDEO_MIME_TYPES = {
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/quicktime": ".mov",
    "video/x-msvideo": ".avi",
}

_SHARED_PIPELINE: DrivingVideoAnalysisPipeline | None = None


def get_cv_pipeline() -> DrivingVideoAnalysisPipeline:
    global _SHARED_PIPELINE
    if _SHARED_PIPELINE is None:
        settings = get_settings()
        _SHARED_PIPELINE = DrivingVideoAnalysisPipeline(use_gpu=settings.CV_USE_GPU)
    return _SHARED_PIPELINE


def _ensure_model_version(db: Session) -> AnalysisModelVersion:
    mv = db.scalar(
        select(AnalysisModelVersion).where(
            AnalysisModelVersion.name == DrivingVideoAnalysisPipeline.MODEL_NAME,
            AnalysisModelVersion.version == DrivingVideoAnalysisPipeline.MODEL_VERSION,
        )
    )
    if mv is None:
        mv = AnalysisModelVersion(
            name=DrivingVideoAnalysisPipeline.MODEL_NAME,
            version=DrivingVideoAnalysisPipeline.MODEL_VERSION,
            config_json={"detector": "yolov8n", "pose": "mediapipe_pose"},
        )
        db.add(mv)
        db.flush()
    return mv


async def upload_driving_video(
    db: Session,
    *,
    student_id: int,
    booking_id: int | None,
    consent_granted: bool,
    consent_purpose: str,
    file: UploadFile,
    sample_fps: float | None,
    process_width: int | None,
    confidence_threshold: float | None,
    actor: User,
    request: Request | None = None,
) -> VideoJobOut:
    if not consent_granted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit student consent is required before uploading or analyzing driving video.",
        )

    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    if actor.role == UserRole.STUDENT and student.user_id != actor.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_VIDEO_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported video format. Allowed: MP4, WEBM, MOV, AVI.",
        )

    settings = get_settings()
    max_bytes = settings.CV_MAX_VIDEO_MB * 1024 * 1024
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded video is empty.")
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Video exceeds maximum allowed size of {settings.CV_MAX_VIDEO_MB} MB.",
        )

    upload_root = Path(settings.UPLOAD_DIR).resolve()
    vid_dir = upload_root / "cv_videos" / f"student_{student.id}"
    vid_dir.mkdir(parents=True, exist_ok=True)
    ext = ALLOWED_VIDEO_MIME_TYPES[content_type]
    stored_name = f"{uuid.uuid4().hex}{ext}"
    target = (vid_dir / stored_name).resolve()
    if target.parent != vid_dir:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid file path.")
    target.write_bytes(raw)

    retention_until = datetime.now(timezone.utc) + timedelta(days=settings.CV_VIDEO_RETENTION_DAYS)
    video = DrivingVideo(
        student_id=student.id,
        booking_id=booking_id,
        consent_granted=True,
        consent_purpose=consent_purpose.strip()[:255],
        original_filename=Path(file.filename or f"lesson{ext}").name[:255],
        stored_filename=f"cv_videos/student_{student.id}/{stored_name}",
        content_type=content_type,
        file_size_bytes=len(raw),
        retention_until=retention_until,
        uploaded_by_user_id=actor.id,
    )
    db.add(video)
    db.flush()

    job = VideoAnalysisJob(
        video_id=video.id,
        status=AnalysisJobStatus.QUEUED,
        progress_percent=0,
        sample_fps=sample_fps if sample_fps is not None else settings.CV_SAMPLE_FPS,
        process_width=process_width if process_width is not None else settings.CV_PROCESS_WIDTH,
        confidence_threshold=(
            confidence_threshold
            if confidence_threshold is not None
            else settings.CV_CONFIDENCE_THRESHOLD
        ),
    )
    db.add(job)
    db.flush()

    record_audit(
        db,
        action="cv.video_uploaded",
        resource_type="driving_video",
        actor_user_id=actor.id,
        resource_id=str(video.id),
        request=request,
        details={"job_id": job.id, "student_id": student.id},
    )
    db.commit()
    return _serialize_job(_load_job(db, job.id))


def process_video_job_sync(db: Session, job_id: int) -> None:
    """Execute CV analysis for a queued job (safe for FastAPI BackgroundTasks or direct test execution)."""
    job = db.scalar(
        select(VideoAnalysisJob)
        .options(selectinload(VideoAnalysisJob.video))
        .where(VideoAnalysisJob.id == job_id)
    )
    if job is None or job.video is None or job.video.is_deleted:
        return

    settings = get_settings()
    job.status = AnalysisJobStatus.PROCESSING
    job.progress_percent = 5
    db.commit()

    upload_root = Path(settings.UPLOAD_DIR).resolve()
    video_path = (upload_root / job.video.stored_filename).resolve()

    try:
        if not str(video_path).startswith(str(upload_root)) or not video_path.exists():
            raise FileNotFoundError("Video file not found on disk.")

        pipeline = get_cv_pipeline()
        out = pipeline.process_video(
            video_path,
            sample_fps=job.sample_fps,
            process_width=job.process_width,
            confidence_threshold=job.confidence_threshold,
            max_duration_sec=settings.CV_MAX_VIDEO_DURATION_SEC,
        )

        mv = _ensure_model_version(db)
        job.video.duration_seconds = out.duration_seconds

        result = DrivingAnalysisResult(
            job_id=job.id,
            student_id=job.video.student_id,
            model_version_id=mv.id,
            frames_analyzed=out.frames_analyzed,
            seatbelt_status=out.seatbelt_status,
            dominant_head_orientation=out.dominant_head_orientation,
            hand_position_status=out.hand_position_status,
            posture_status=out.posture_status,
            summary_json=out.summary_json,
        )
        db.add(result)
        db.flush()

        for ev in out.events:
            db.add(
                DrivingDetectionEvent(
                    result_id=result.id,
                    timestamp_sec=ev.timestamp_sec,
                    module_name=ev.module_name,
                    event_type=ev.event_type,
                    observation_kind=ev.observation_kind,
                    label=ev.label,
                    confidence=ev.confidence,
                    review_status=ReviewDecision.PENDING,
                )
            )

        job.status = AnalysisJobStatus.COMPLETED
        job.progress_percent = 100
        job.processing_time_ms = out.processing_time_ms
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        db.rollback()
        failed_job = db.get(VideoAnalysisJob, job_id)
        if failed_job is not None:
            failed_job.status = AnalysisJobStatus.FAILED
            failed_job.error_message = str(exc)[:1000]
            failed_job.completed_at = datetime.now(timezone.utc)
            db.commit()


def run_video_job_background(job_id: int) -> None:
    """FastAPI BackgroundTasks entrypoint with its own database session."""
    with SessionLocal() as db:
        process_video_job_sync(db, job_id)


def _load_job(db: Session, job_id: int) -> VideoAnalysisJob:
    job = db.scalar(
        select(VideoAnalysisJob)
        .options(
            selectinload(VideoAnalysisJob.video).selectinload(DrivingVideo.student),
            selectinload(VideoAnalysisJob.result),
        )
        .where(VideoAnalysisJob.id == job_id)
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis job not found.")
    return job


def _serialize_job(job: VideoAnalysisJob) -> VideoJobOut:
    return VideoJobOut(
        id=job.id,
        video_id=job.video_id,
        student_id=job.video.student_id if job.video else None,
        student_name=job.video.student.full_name if job.video and job.video.student else None,
        original_filename=job.video.original_filename if job.video else None,
        status=job.status,
        progress_percent=job.progress_percent,
        sample_fps=job.sample_fps,
        process_width=job.process_width,
        confidence_threshold=job.confidence_threshold,
        processing_time_ms=job.processing_time_ms,
        error_message=job.error_message,
        result_id=job.result.id if job.result else None,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )


def _assigned_student_ids_for_instructor(db: Session, actor: User) -> set[int]:
    inst = db.scalar(select(Instructor).where(Instructor.user_id == actor.id))
    if inst is None:
        return set()
    return set(
        db.scalars(
            select(StudentInstructorAssignment.student_id).where(
                StudentInstructorAssignment.instructor_id == inst.id,
                StudentInstructorAssignment.is_active.is_(True),
            )
        ).all()
    )


def list_jobs(db: Session, actor: User) -> list[VideoJobOut]:
    stmt = (
        select(VideoAnalysisJob)
        .join(DrivingVideo)
        .options(
            selectinload(VideoAnalysisJob.video).selectinload(DrivingVideo.student),
            selectinload(VideoAnalysisJob.result),
        )
    )
    if not get_settings().is_demo_mode_enabled:
        stmt = stmt.where(~DrivingVideo.stored_filename.startswith("SIM-DEMO-DA-"))
    if actor.role == UserRole.STUDENT:
        st = db.scalar(select(Student).where(Student.user_id == actor.id))
        if st is None:
            return []
        stmt = stmt.where(DrivingVideo.student_id == st.id)
    elif actor.role == UserRole.INSTRUCTOR:
        assigned = _assigned_student_ids_for_instructor(db, actor)
        if not assigned:
            return []
        stmt = stmt.where(DrivingVideo.student_id.in_(assigned))
    rows = list(db.scalars(stmt.order_by(VideoAnalysisJob.id.desc()).limit(50)).all())
    return [_serialize_job(r) for r in rows]


def get_job_detail(db: Session, job_id: int, actor: User) -> VideoJobOut:
    job = _load_job(db, job_id)
    if actor.role == UserRole.STUDENT and (
        not job.video or not job.video.student or job.video.student.user_id != actor.id
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if actor.role == UserRole.INSTRUCTOR:
        assigned = _assigned_student_ids_for_instructor(db, actor)
        if not job.video or job.video.student_id not in assigned:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return _serialize_job(job)


def _serialize_result(res: DrivingAnalysisResult, *, student_view: bool = False) -> AnalysisResultOut:
    events = list(res.events)
    if student_view:
        # Only expose instructor-reviewed observations to students
        events = [e for e in events if e.review_status != ReviewDecision.PENDING]
    return AnalysisResultOut(
        id=res.id,
        job_id=res.job_id,
        student_id=res.student_id,
        student_name=None,
        frames_analyzed=res.frames_analyzed,
        seatbelt_status=res.seatbelt_status,
        dominant_head_orientation=res.dominant_head_orientation,
        hand_position_status=res.hand_position_status,
        posture_status=res.posture_status,
        summary_json=res.summary_json,
        events=events,
        reviews=list(res.reviews),
        created_at=res.created_at,
    )


def get_result_detail(db: Session, result_id: int, actor: User) -> AnalysisResultOut:
    res = db.scalar(
        select(DrivingAnalysisResult)
        .options(
            selectinload(DrivingAnalysisResult.events),
            selectinload(DrivingAnalysisResult.reviews),
        )
        .where(DrivingAnalysisResult.id == result_id)
    )
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis result not found.")
    student = db.get(Student, res.student_id)
    if actor.role == UserRole.STUDENT and (student is None or student.user_id != actor.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if actor.role == UserRole.INSTRUCTOR:
        assigned = _assigned_student_ids_for_instructor(db, actor)
        if res.student_id not in assigned:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    out = _serialize_result(res, student_view=(actor.role == UserRole.STUDENT))
    out.student_name = student.full_name if student else None
    return out


def get_my_results(db: Session, actor: User) -> list[AnalysisResultOut]:
    st = db.scalar(select(Student).where(Student.user_id == actor.id))
    if st is None:
        return []
    stmt = (
        select(DrivingAnalysisResult)
        .join(VideoAnalysisJob)
        .join(DrivingVideo)
        .options(
            selectinload(DrivingAnalysisResult.events),
            selectinload(DrivingAnalysisResult.reviews),
        )
        .where(DrivingAnalysisResult.student_id == st.id)
        .order_by(DrivingAnalysisResult.id.desc())
    )
    if not get_settings().is_demo_mode_enabled:
        stmt = stmt.where(~DrivingVideo.stored_filename.startswith("SIM-DEMO-DA-"))
    rows = list(db.scalars(stmt).all())
    # Students see results that have been reviewed by an instructor (or have reviewed events)
    results = []
    for r in rows:
        if r.reviews or any(e.review_status != ReviewDecision.PENDING for e in r.events):
            item = _serialize_result(r, student_view=True)
            item.student_name = st.full_name
            results.append(item)
    return results


def review_detection_event(
    db: Session,
    event_id: int,
    payload: EventReviewRequest,
    actor: User,
    request: Request | None = None,
) -> DrivingDetectionEvent:
    ev = db.get(DrivingDetectionEvent, event_id)
    if ev is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Detection event not found.")
    if actor.role == UserRole.INSTRUCTOR:
        res = db.get(DrivingAnalysisResult, ev.result_id)
        assigned = _assigned_student_ids_for_instructor(db, actor)
        if res is None or res.student_id not in assigned:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    ev.review_status = payload.review_status
    ev.instructor_comment = payload.instructor_comment.strip() if payload.instructor_comment else None
    ev.reviewed_by_user_id = actor.id
    ev.reviewed_at = datetime.now(timezone.utc)
    record_audit(
        db,
        action="cv.event_reviewed",
        resource_type="driving_detection_event",
        actor_user_id=actor.id,
        resource_id=str(ev.id),
        request=request,
        details={"decision": ev.review_status.value},
    )
    db.commit()
    db.refresh(ev)
    return ev


def add_overall_review(
    db: Session,
    result_id: int,
    payload: OverallReviewCreate,
    actor: User,
    request: Request | None = None,
) -> InstructorAnalysisReview:
    res = db.get(DrivingAnalysisResult, result_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis result not found.")
    if actor.role == UserRole.INSTRUCTOR:
        assigned = _assigned_student_ids_for_instructor(db, actor)
        if res.student_id not in assigned:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    rev = InstructorAnalysisReview(
        result_id=res.id,
        instructor_user_id=actor.id,
        comments=payload.comments.strip() if payload.comments else None,
        recommended_practice=(
            payload.recommended_practice.strip() if payload.recommended_practice else None
        ),
    )
    db.add(rev)
    db.flush()
    record_audit(
        db,
        action="cv.result_reviewed",
        resource_type="instructor_analysis_review",
        actor_user_id=actor.id,
        resource_id=str(rev.id),
        request=request,
    )
    db.commit()
    db.refresh(rev)
    return rev


def delete_driving_video(
    db: Session, video_id: int, actor: User, request: Request | None = None
) -> None:
    video = db.get(DrivingVideo, video_id)
    if video is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found.")
    student = db.get(Student, video.student_id)
    if actor.role == UserRole.STUDENT and (student is None or student.user_id != actor.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if actor.role == UserRole.INSTRUCTOR:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Instructors cannot delete student videos.")

    upload_root = Path(get_settings().UPLOAD_DIR).resolve()
    file_path = (upload_root / video.stored_filename).resolve()
    if file_path.is_relative_to(upload_root) and file_path.exists():
        file_path.unlink(missing_ok=True)

    video.is_deleted = True
    record_audit(
        db,
        action="cv.video_deleted",
        resource_type="driving_video",
        actor_user_id=actor.id,
        resource_id=str(video.id),
        request=request,
    )
    db.commit()


def cleanup_expired_videos(
    db: Session, actor: User | None = None, request: Request | None = None
) -> dict[str, int]:
    """Delete expired private CV videos whose retention_until has passed without disrupting active jobs."""
    now = datetime.now(timezone.utc)
    upload_root = Path(get_settings().UPLOAD_DIR).resolve()

    candidates = list(
        db.scalars(
            select(DrivingVideo).where(
                DrivingVideo.is_deleted.is_(False),
                DrivingVideo.retention_until.is_not(None),
                DrivingVideo.retention_until <= now,
            )
        ).all()
    )

    files_deleted = 0
    missing_files = 0
    skipped_active = 0
    records_marked_deleted = 0

    for video in candidates:
        active_job = db.scalar(
            select(VideoAnalysisJob.id).where(
                VideoAnalysisJob.video_id == video.id,
                VideoAnalysisJob.status.in_((AnalysisJobStatus.QUEUED, AnalysisJobStatus.PROCESSING)),
            )
        )
        if active_job is not None:
            skipped_active += 1
            continue

        file_path = (upload_root / video.stored_filename).resolve()
        if file_path.is_relative_to(upload_root) and file_path.is_file():
            file_path.unlink(missing_ok=True)
            files_deleted += 1
        else:
            missing_files += 1

        video.is_deleted = True
        records_marked_deleted += 1

    outcome = {
        "records_marked_deleted": records_marked_deleted,
        "files_deleted": files_deleted,
        "missing_files": missing_files,
        "skipped_active": skipped_active,
    }
    record_audit(
        db,
        action="cv.retention_cleanup",
        resource_type="driving_video",
        actor_user_id=actor.id if actor else None,
        resource_id="retention_batch",
        request=request,
        details=outcome,
    )
    db.commit()
    return outcome


def get_cv_admin_dashboard(db: Session) -> CVAdminDashboardOut:
    total_videos = db.scalar(select(func.count(DrivingVideo.id)).where(DrivingVideo.is_deleted.is_(False))) or 0
    queued = (
        db.scalar(select(func.count(VideoAnalysisJob.id)).where(VideoAnalysisJob.status == AnalysisJobStatus.QUEUED))
        or 0
    )
    processing = (
        db.scalar(
            select(func.count(VideoAnalysisJob.id)).where(
                VideoAnalysisJob.status == AnalysisJobStatus.PROCESSING
            )
        )
        or 0
    )
    completed = (
        db.scalar(
            select(func.count(VideoAnalysisJob.id)).where(
                VideoAnalysisJob.status == AnalysisJobStatus.COMPLETED
            )
        )
        or 0
    )
    failed = (
        db.scalar(select(func.count(VideoAnalysisJob.id)).where(VideoAnalysisJob.status == AnalysisJobStatus.FAILED))
        or 0
    )
    pending_reviews = (
        db.scalar(
            select(func.count(DrivingDetectionEvent.id)).where(
                DrivingDetectionEvent.review_status == ReviewDecision.PENDING
            )
        )
        or 0
    )
    avg_ms = int(
        db.scalar(
            select(func.coalesce(func.avg(VideoAnalysisJob.processing_time_ms), 0)).where(
                VideoAnalysisJob.status == AnalysisJobStatus.COMPLETED
            )
        )
        or 0
    )

    accepted = list(
        db.scalars(
            select(DrivingDetectionEvent.label).where(
                DrivingDetectionEvent.review_status == ReviewDecision.ACCEPTED
            )
        ).all()
    )
    counts = Counter(accepted).most_common(5)
    return CVAdminDashboardOut(
        total_videos=total_videos,
        queued_jobs=queued,
        processing_jobs=processing,
        completed_analyses=completed,
        failed_analyses=failed,
        pending_event_reviews=pending_reviews,
        avg_processing_time_ms=avg_ms,
        common_accepted_observations=[{"label": k, "count": v} for k, v in counts],
    )
