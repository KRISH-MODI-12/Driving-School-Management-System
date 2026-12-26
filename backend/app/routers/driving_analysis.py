"""Phase 9 Computer Vision Driving Analysis REST endpoints."""

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.driving_analysis import DrivingDetectionEvent, InstructorAnalysisReview
from app.models.user import User, UserRole
from app.schemas.driving_analysis import (
    AnalysisResultOut,
    CVAdminDashboardOut,
    DetectionEventOut,
    EventReviewRequest,
    InstructorReviewOut,
    OverallReviewCreate,
    VideoJobOut,
)
from app.services.driving_analysis_service import (
    add_overall_review,
    cleanup_expired_videos,
    delete_driving_video,
    get_cv_admin_dashboard,
    get_job_detail,
    get_my_results,
    get_result_detail,
    list_jobs,
    review_detection_event,
    run_video_job_background,
    upload_driving_video,
)

router = APIRouter(prefix="/driving-analysis", tags=["Computer Vision Driving Analysis"])


@router.get("/dashboard", response_model=CVAdminDashboardOut)
def cv_dashboard(
    _actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> CVAdminDashboardOut:
    """Admin overview of CV analysis queue, completion, and accepted observations."""
    return get_cv_admin_dashboard(db)


@router.post("/videos", response_model=VideoJobOut, status_code=status.HTTP_201_CREATED)
async def upload_video(
    background_tasks: BackgroundTasks,
    request: Request,
    student_id: int = Form(...),
    booking_id: int | None = Form(default=None),
    consent_granted: bool = Form(...),
    consent_purpose: str = Form(default="Educational driving lesson review"),
    sample_fps: float | None = Form(default=None),
    process_width: int | None = Form(default=None),
    confidence_threshold: float | None = Form(default=None),
    file: UploadFile = File(...),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoJobOut:
    """Upload a recorded driving video with explicit consent and queue background CV analysis."""
    job = await upload_driving_video(
        db,
        student_id=student_id,
        booking_id=booking_id,
        consent_granted=consent_granted,
        consent_purpose=consent_purpose,
        file=file,
        sample_fps=sample_fps,
        process_width=process_width,
        confidence_threshold=confidence_threshold,
        actor=actor,
        request=request,
    )
    background_tasks.add_task(run_video_job_background, job.id)
    return job


@router.get("/jobs", response_model=list[VideoJobOut])
def get_jobs(
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[VideoJobOut]:
    """List video analysis jobs (role-scoped)."""
    return list_jobs(db, actor)


@router.get("/jobs/{job_id}", response_model=VideoJobOut)
def get_job(
    job_id: int,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoJobOut:
    """Get job processing status and progress."""
    return get_job_detail(db, job_id, actor=actor)


@router.get("/results/me", response_model=list[AnalysisResultOut])
def my_results(
    actor: User = Depends(require_roles(UserRole.STUDENT, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[AnalysisResultOut]:
    """Retrieve instructor-reviewed driving analysis results for the authenticated student."""
    return get_my_results(db, actor)


@router.get("/results/{result_id}", response_model=AnalysisResultOut)
def get_result(
    result_id: int,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisResultOut:
    """Retrieve detailed CV observations for a completed job."""
    return get_result_detail(db, result_id, actor=actor)


@router.patch("/events/{event_id}/review", response_model=DetectionEventOut)
def review_event(
    event_id: int,
    payload: EventReviewRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> DrivingDetectionEvent:
    """Instructor/Admin marks an observation as accepted, rejected, or uncertain."""
    return review_detection_event(db, event_id, payload, actor=actor, request=request)


@router.post("/results/{result_id}/reviews", response_model=InstructorReviewOut, status_code=status.HTTP_201_CREATED)
def add_result_review(
    result_id: int,
    payload: OverallReviewCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> InstructorAnalysisReview:
    """Add overall instructor comments and practice recommendations."""
    return add_overall_review(db, result_id, payload, actor=actor, request=request)


@router.delete("/videos/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_video(
    video_id: int,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a stored driving video (Admin or owning Student)."""
    delete_driving_video(db, video_id, actor=actor, request=request)


@router.post("/retention/cleanup")
def run_retention_cleanup(
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Purge expired CV driving videos past retention_until (Admin only)."""
    return cleanup_expired_videos(db, actor=actor, request=request)
