"""Phase 11 AI Learning & Assessment API router."""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.student import Student
from app.models.user import User, UserRole
from app.services.ai_report_service import build_student_ai_report, ensure_instructor_or_admin_for_student
from app.schemas.learning import (
    AssessmentQuestionAdminOut,
    AssessmentQuestionReviewUpdate,
    AssessmentSettingsOut,
    AssessmentSettingsUpdate,
    AssessmentStartRequest,
    AttemptDetailOut,
    AttemptStartOut,
    AttemptSubmitRequest,
    LearningTopicCreate,
    LearningTopicOut,
    LearningTopicUpdate,
    MCQGenerateRequest,
    StudentLearningProgressOut,
    StudentPerformanceSummaryOut,
)
from app.services.learning_service import (
    create_topic,
    generate_questions_admin,
    get_assessment_settings_admin,
    get_attempt_detail,
    get_student_learning_progress,
    list_learning_topics,
    list_questions_admin,
    list_student_attempts,
    list_students_performance,
    review_question_admin,
    start_student_attempt,
    submit_student_attempt,
    update_assessment_settings_admin,
    update_topic,
)

router = APIRouter(prefix="/learning", tags=["AI Learning & Assessment"])


@router.get("/topics", response_model=list[LearningTopicOut])
def get_topics(
    include_inactive: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR, UserRole.STUDENT)),
) -> list[LearningTopicOut]:
    active_only = not (include_inactive and current_user.role == UserRole.ADMIN)
    return list_learning_topics(db, active_only=active_only)


@router.post("/attempts/start", response_model=AttemptStartOut)
def start_attempt(
    payload: AssessmentStartRequest,
    db: Session = Depends(get_db),
    student_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> AttemptStartOut:
    return start_student_attempt(db, payload, student_user)


@router.post("/attempts/{attempt_id}/submit", response_model=AttemptDetailOut)
def submit_attempt(
    attempt_id: int,
    payload: AttemptSubmitRequest,
    request: Request,
    db: Session = Depends(get_db),
    student_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> AttemptDetailOut:
    return submit_student_attempt(db, attempt_id, payload, student_user, request)


@router.get("/attempts", response_model=list[AttemptDetailOut])
def list_my_attempts(
    db: Session = Depends(get_db),
    student_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> list[AttemptDetailOut]:
    return list_student_attempts(db, student_user)


@router.get("/attempts/{attempt_id}", response_model=AttemptDetailOut)
def get_attempt(
    attempt_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR, UserRole.STUDENT)),
) -> AttemptDetailOut:
    return get_attempt_detail(db, attempt_id, current_user)


@router.get("/progress", response_model=StudentLearningProgressOut)
def get_my_progress(
    db: Session = Depends(get_db),
    student_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> StudentLearningProgressOut:
    return get_student_learning_progress(db, student_user)


@router.get("/instructor/students-performance", response_model=list[StudentPerformanceSummaryOut])
def instructor_students_performance(
    db: Session = Depends(get_db),
    instructor_user: User = Depends(require_roles(UserRole.INSTRUCTOR, UserRole.ADMIN)),
) -> list[StudentPerformanceSummaryOut]:
    return list_students_performance(db, instructor_user)


# --- Admin Management Endpoints ---


@router.post("/admin/topics", response_model=LearningTopicOut)
def admin_create_topic(
    payload: LearningTopicCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> LearningTopicOut:
    return create_topic(db, payload, admin_user, request)


@router.patch("/admin/topics/{topic_id}", response_model=LearningTopicOut)
def admin_update_topic(
    topic_id: int,
    payload: LearningTopicUpdate,
    request: Request,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> LearningTopicOut:
    return update_topic(db, topic_id, payload, admin_user, request)


@router.post("/admin/questions/generate")
def admin_generate_questions(
    payload: MCQGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    return generate_questions_admin(db, payload, admin_user, request)


@router.get("/admin/questions", response_model=list[AssessmentQuestionAdminOut])
def admin_list_questions(
    topic_id: int | None = Query(None),
    approval_status: str | None = Query(None),
    difficulty: str | None = Query(None),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> list[AssessmentQuestionAdminOut]:
    return list_questions_admin(
        db, topic_id=topic_id, approval_status=approval_status, difficulty=difficulty
    )


@router.patch("/admin/questions/{question_id}", response_model=AssessmentQuestionAdminOut)
def admin_review_question(
    question_id: int,
    payload: AssessmentQuestionReviewUpdate,
    request: Request,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> AssessmentQuestionAdminOut:
    return review_question_admin(db, question_id, payload, admin_user, request)


@router.get("/admin/settings", response_model=AssessmentSettingsOut)
def admin_get_settings(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> AssessmentSettingsOut:
    return get_assessment_settings_admin(db)


@router.patch("/admin/settings", response_model=AssessmentSettingsOut)
def admin_update_settings(
    payload: AssessmentSettingsUpdate,
    request: Request,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> AssessmentSettingsOut:
    return update_assessment_settings_admin(db, payload, admin_user, request)


@router.get("/admin/performance", response_model=list[StudentPerformanceSummaryOut])
def admin_students_performance(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> list[StudentPerformanceSummaryOut]:
    return list_students_performance(db, admin_user)


@router.get("/ai-report")
def student_ai_report(
    db: Session = Depends(get_db),
    student_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> dict:
    from fastapi import HTTPException, status
    from sqlalchemy import select

    student = db.scalar(select(Student).where(Student.user_id == student_user.id))
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    return build_student_ai_report(db, student.id)


@router.get("/ai-report/student/{student_id}")
def instructor_or_admin_student_ai_report(
    student_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.INSTRUCTOR, UserRole.ADMIN)),
) -> dict:
    ensure_instructor_or_admin_for_student(db, actor, student_id)
    return build_student_ai_report(db, student_id)
