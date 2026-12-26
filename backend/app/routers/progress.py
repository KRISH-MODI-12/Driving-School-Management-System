"""Driving progress REST endpoints: skill assessments and theory tests."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.progress import STANDARD_DRIVING_SKILLS, TheoryTest
from app.models.user import User, UserRole
from app.schemas.progress import (
    SkillAssessmentCreate,
    SkillAssessmentOut,
    StudentProgressSummaryOut,
    TheoryTestCreate,
    TheoryTestOut,
)
from app.services.progress_service import (
    get_student_progress,
    record_skill_assessment,
    record_theory_test,
)

router = APIRouter(prefix="/progress", tags=["Driving Progress & Theory Tests"])


@router.get("/skills", response_model=list[str])
def list_standard_skills(_actor: User = Depends(get_current_user)) -> list[str]:
    """Return the standard list of assessable driving skills."""
    return STANDARD_DRIVING_SKILLS


@router.get("/students/{student_id}", response_model=StudentProgressSummaryOut)
def student_progress(
    student_id: int,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProgressSummaryOut:
    """Retrieve a student's skill assessments, theory tests, and completed lessons."""
    return get_student_progress(db, student_id, actor=actor)


@router.post("/assessments", response_model=SkillAssessmentOut, status_code=status.HTTP_201_CREATED)
def add_skill_assessment(
    payload: SkillAssessmentCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> SkillAssessmentOut:
    """Record a new skill assessment entry (preserving full history)."""
    return record_skill_assessment(db, payload, actor=actor, request=request)


@router.post("/theory-tests", response_model=TheoryTestOut, status_code=status.HTTP_201_CREATED)
def add_theory_test(
    payload: TheoryTestCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> TheoryTest:
    """Record a theory test attempt with configurable passing threshold."""
    return record_theory_test(db, payload, actor=actor, request=request)
