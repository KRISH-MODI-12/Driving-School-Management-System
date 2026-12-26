"""Virtual Driving Coach & 3D Simulator REST endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.provider import CoachChatOutput
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.student import Student
from app.models.user import User, UserRole
from app.models.virtual_coach import VirtualDrivingLesson
from app.schemas.virtual_coach import (
    AIFeedbackOut,
    CoachChatRequest,
    CoachFeedbackRequest,
    InstructorReviewRequest,
    SessionCompleteTelemetryIn,
    SessionCreateRequest,
    SimulatorSessionOut,
    StudentVirtualProgressOut,
    VirtualLessonOut,
)
from app.services.virtual_coach_service import (
    _assert_session_access,
    _load_session,
    ask_ai_coach,
    complete_simulator_session,
    ensure_default_virtual_lessons,
    get_student_virtual_progress,
    list_sessions,
    review_session_by_instructor,
    start_simulator_session,
)

router = APIRouter(prefix="/virtual-coach", tags=["AI Driving Coach & 3D Simulator"])


@router.get("/lessons", response_model=list[VirtualLessonOut])
def get_lessons(
    _actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[VirtualDrivingLesson]:
    """List the 8 structured virtual driving lessons."""
    return ensure_default_virtual_lessons(db)


@router.get("/lessons/{lesson_id}", response_model=VirtualLessonOut)
def get_lesson_detail(
    lesson_id: int,
    _actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VirtualDrivingLesson:
    """Get a specific virtual driving lesson."""
    ensure_default_virtual_lessons(db)
    lesson = db.get(VirtualDrivingLesson, lesson_id)
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")
    return lesson


@router.post("/sessions", response_model=SimulatorSessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: SessionCreateRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.STUDENT, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> SimulatorSessionOut:
    """Start a new simulator session for the authenticated student."""
    return start_simulator_session(db, payload, actor=actor, request=request)


@router.post("/sessions/{session_id}/complete", response_model=SimulatorSessionOut)
def complete_session(
    session_id: int,
    payload: SessionCompleteTelemetryIn,
    request: Request,
    actor: User = Depends(require_roles(UserRole.STUDENT, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> SimulatorSessionOut:
    """Submit raw simulator telemetry; backend computes deterministic score & grounded AI feedback."""
    return complete_simulator_session(db, session_id, payload, actor=actor, request=request)


@router.get("/sessions/me", response_model=list[SimulatorSessionOut])
def my_sessions(
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SimulatorSessionOut]:
    """List simulator sessions for the current student (or all for admin/instructor)."""
    return list_sessions(db, actor)


@router.get("/sessions", response_model=list[SimulatorSessionOut])
def all_sessions(
    student_id: int | None = Query(default=None),
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> list[SimulatorSessionOut]:
    """List simulator sessions for instructor/admin review."""
    return list_sessions(db, actor, student_id=student_id)


@router.patch("/sessions/{session_id}/review", response_model=SimulatorSessionOut)
def review_session(
    session_id: int,
    payload: InstructorReviewRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> SimulatorSessionOut:
    """Instructor/Admin review notes and practice recommendations."""
    return review_session_by_instructor(db, session_id, payload, actor=actor, request=request)


@router.get("/progress/me", response_model=StudentVirtualProgressOut)
def my_progress(
    actor: User = Depends(require_roles(UserRole.STUDENT, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> StudentVirtualProgressOut:
    """Retrieve the authenticated student's virtual lesson progress."""
    student = db.scalar(select(Student).where(Student.user_id == actor.id))
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not linked.")
    return get_student_virtual_progress(db, student.id, actor=actor)


@router.get("/progress/students/{student_id}", response_model=StudentVirtualProgressOut)
def student_virtual_progress(
    student_id: int,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentVirtualProgressOut:
    """Retrieve virtual lesson progress for a student (Admin, Instructor, or owning Student)."""
    return get_student_virtual_progress(db, student_id, actor=actor)


@router.post("/coach/chat", response_model=CoachChatOutput)
def coach_chat(
    payload: CoachChatRequest,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CoachChatOutput:
    """Ask the AI Driving Coach a driving question and receive structured educational guidance."""
    return ask_ai_coach(db, payload, actor=actor)


@router.post("/coach/feedback", response_model=AIFeedbackOut)
def coach_feedback(
    payload: CoachFeedbackRequest,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AIFeedbackOut:
    """Retrieve grounded AI feedback for a completed simulator session."""
    s = _load_session(db, payload.session_id)
    _assert_session_access(s, actor)
    if not s.ai_feedbacks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feedback is generated when the simulator session is completed.",
        )
    return s.ai_feedbacks[-1]
