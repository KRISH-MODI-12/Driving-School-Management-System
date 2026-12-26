"""Admin-only Camera & AI Detection Lab endpoints."""

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.student import Enrollment, EnrollmentStatus, Student
from app.models.user import User, UserRole
from app.schemas.camera_lab import CameraLabCapabilitiesOut, CameraLabTestResponse
from app.services.camera_lab_service import get_camera_lab_capabilities, run_camera_lab_test

router = APIRouter(prefix="/camera-lab", tags=["Camera & AI Detection Lab"])


@router.get("/capabilities", response_model=CameraLabCapabilitiesOut)
def camera_lab_capabilities(
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.STUDENT)),
) -> CameraLabCapabilitiesOut:
    """Return available diagnostic detectors and frame constraints."""
    return get_camera_lab_capabilities()


@router.post("/test", response_model=CameraLabTestResponse)
async def test_camera_frame(
    request: Request,
    consent_granted: bool = Form(...),
    detector_mode: Literal["opencv", "yolo", "mediapipe", "combined"] = Form("combined"),
    frame: UploadFile = File(...),
    prev_frame: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> CameraLabTestResponse:
    """Run controlled in-memory OpenCV/YOLO/MediaPipe diagnostics on sampled webcam frame."""
    return await run_camera_lab_test(
        db,
        consent_granted=consent_granted,
        detector_mode=detector_mode,
        frame_file=frame,
        prev_frame_file=prev_frame,
        actor=admin,
        request=request,
    )


@router.post("/student-test", response_model=CameraLabTestResponse)
async def student_camera_lab_test(
    request: Request,
    consent_granted: bool = Form(...),
    detector_mode: Literal["opencv", "yolo", "mediapipe", "combined"] = Form("combined"),
    frame: UploadFile = File(...),
    prev_frame: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    student_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> CameraLabTestResponse:
    """Student AI Driving Analysis Lab endpoint gated by active course enrollment & consent."""
    student = db.scalar(select(Student).where(Student.user_id == student_user.id))
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    now = datetime.now(timezone.utc)
    enrollments = db.scalars(
        select(Enrollment).where(
            Enrollment.student_id == student.id,
            Enrollment.status == EnrollmentStatus.ACTIVE,
        )
    ).all()
    has_active = any(
        e.expires_at is None
        or (e.expires_at.replace(tzinfo=timezone.utc) if e.expires_at.tzinfo is None else e.expires_at) >= now
        for e in enrollments
    )
    if not has_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="An active course enrollment is required to access the AI Driving Analysis Lab.",
        )
    return await run_camera_lab_test(
        db,
        consent_granted=consent_granted,
        detector_mode=detector_mode,
        frame_file=frame,
        prev_frame_file=prev_frame,
        actor=student_user,
        request=request,
    )
