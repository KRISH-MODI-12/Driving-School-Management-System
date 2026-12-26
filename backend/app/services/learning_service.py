"""Business services for Phase 11 AI Learning & Assessment System."""

import random
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.ai.mcq_provider import check_and_record_ai_rate_limit, generate_mcqs_for_topic
from app.core.audit import record_audit
from app.core.config import get_settings
from app.models.booking import Booking
from app.models.instructor import Instructor, StudentInstructorAssignment
from app.models.learning import (
    AssessmentAttempt,
    AssessmentAttemptAnswer,
    AssessmentQuestion,
    AssessmentSettings,
    LearningTopic,
)
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.learning import (
    AssessmentQuestionAdminOut,
    AssessmentQuestionReviewUpdate,
    AssessmentSettingsOut,
    AssessmentSettingsUpdate,
    AssessmentStartRequest,
    AttemptSubmitRequest,
    AttemptAnswerReviewOut,
    AttemptDetailOut,
    AttemptQuestionStudentOut,
    AttemptStartOut,
    AttemptTrendPoint,
    LearningTopicCreate,
    LearningTopicOut,
    LearningTopicUpdate,
    MCQGenerateRequest,
    StudentLearningProgressOut,
    StudentPerformanceSummaryOut,
    TopicPerformancePoint,
)
from app.services.learning_curriculum import CURATED_MCQS, CURATED_TOPICS


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def ensure_learning_seed(db: Session) -> None:
    """Idempotently seed curated Indian road-rule topics, starter approved MCQs, and settings."""
    slug_to_topic: dict[str, LearningTopic] = {
        t.slug: t for t in db.scalars(select(LearningTopic)).all()
    }
    created_any = False
    for item in CURATED_TOPICS:
        if item["slug"] not in slug_to_topic:
            t = LearningTopic(
                slug=item["slug"],
                title=item["title"],
                category=item["category"],
                description=item["description"],
                curated_summary=item["curated_summary"],
                key_rules_json=item["key_rules"],
                source_reference=item["source_reference"],
                order_index=item["order_index"],
                is_active=True,
            )
            db.add(t)
            db.flush()
            slug_to_topic[t.slug] = t
            created_any = True

    existing_q_count = db.scalar(select(func.count(AssessmentQuestion.id))) or 0
    if existing_q_count == 0:
        for q in CURATED_MCQS:
            topic = slug_to_topic.get(q["topic_slug"])
            if topic is None:
                continue
            db.add(
                AssessmentQuestion(
                    topic_id=topic.id,
                    difficulty=q["difficulty"],
                    language="en",
                    question_text=q["question_text"],
                    options_json=q["options"],
                    correct_option_index=q["correct_option_index"],
                    explanation=q["explanation"],
                    source_reference=q["source_reference"],
                    generation_source="curated",
                    approval_status="approved",
                    reviewed_at=_utcnow(),
                )
            )
        created_any = True

    if db.get(AssessmentSettings, 1) is None:
        db.add(
            AssessmentSettings(
                id=1,
                ai_generation_enabled=True,
                default_timed_seconds_per_question=45,
                max_ai_generations_per_hour=10,
            )
        )
        created_any = True

    if created_any:
        db.commit()


def _get_student_for_user(db: Session, user: User) -> Student:
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No student profile is linked to this user account.",
        )
    return student


def list_learning_topics(db: Session, *, active_only: bool = True) -> list[LearningTopicOut]:
    ensure_learning_seed(db)
    stmt = select(LearningTopic).order_by(LearningTopic.order_index, LearningTopic.id)
    if active_only:
        stmt = stmt.where(LearningTopic.is_active.is_(True))
    topics = db.scalars(stmt).all()

    counts = dict(
        db.execute(
            select(AssessmentQuestion.topic_id, func.count(AssessmentQuestion.id))
            .where(AssessmentQuestion.approval_status == "approved")
            .group_by(AssessmentQuestion.topic_id)
        ).all()
    )
    return [
        LearningTopicOut(
            id=t.id,
            slug=t.slug,
            title=t.title,
            category=t.category,
            description=t.description,
            curated_summary=t.curated_summary,
            key_rules=list(t.key_rules_json or []),
            source_reference=t.source_reference,
            order_index=t.order_index,
            is_active=t.is_active,
            approved_question_count=int(counts.get(t.id, 0)),
        )
        for t in topics
    ]


def create_topic(
    db: Session, payload: LearningTopicCreate, actor: User, request: Request | None = None
) -> LearningTopicOut:
    ensure_learning_seed(db)
    existing = db.scalar(select(LearningTopic).where(LearningTopic.slug == payload.slug))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Topic slug already exists.")
    topic = LearningTopic(
        slug=payload.slug,
        title=payload.title,
        category=payload.category,
        description=payload.description,
        curated_summary=payload.curated_summary,
        key_rules_json=payload.key_rules,
        source_reference=payload.source_reference,
        order_index=payload.order_index,
        is_active=True,
    )
    db.add(topic)
    db.flush()
    record_audit(
        db,
        action="learning_topic_created",
        resource_type="learning_topic",
        resource_id=str(topic.id),
        actor_user_id=actor.id,
        details={"slug": topic.slug},
        request=request,
    )
    db.commit()
    return LearningTopicOut(
        id=topic.id,
        slug=topic.slug,
        title=topic.title,
        category=topic.category,
        description=topic.description,
        curated_summary=topic.curated_summary,
        key_rules=list(topic.key_rules_json or []),
        source_reference=topic.source_reference,
        order_index=topic.order_index,
        is_active=topic.is_active,
        approved_question_count=0,
    )


def update_topic(
    db: Session, topic_id: int, payload: LearningTopicUpdate, actor: User, request: Request | None = None
) -> LearningTopicOut:
    topic = db.get(LearningTopic, topic_id)
    if topic is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning topic not found.")
    if payload.title is not None:
        topic.title = payload.title
    if payload.description is not None:
        topic.description = payload.description
    if payload.curated_summary is not None:
        topic.curated_summary = payload.curated_summary
    if payload.key_rules is not None:
        topic.key_rules_json = payload.key_rules
    if payload.source_reference is not None:
        topic.source_reference = payload.source_reference
    if payload.is_active is not None:
        topic.is_active = payload.is_active

    record_audit(
        db,
        action="learning_topic_updated",
        resource_type="learning_topic",
        resource_id=str(topic.id),
        actor_user_id=actor.id,
        request=request,
    )
    db.commit()
    approved_cnt = (
        db.scalar(
            select(func.count(AssessmentQuestion.id)).where(
                AssessmentQuestion.topic_id == topic.id,
                AssessmentQuestion.approval_status == "approved",
            )
        )
        or 0
    )
    return LearningTopicOut(
        id=topic.id,
        slug=topic.slug,
        title=topic.title,
        category=topic.category,
        description=topic.description,
        curated_summary=topic.curated_summary,
        key_rules=list(topic.key_rules_json or []),
        source_reference=topic.source_reference,
        order_index=topic.order_index,
        is_active=topic.is_active,
        approved_question_count=int(approved_cnt),
    )


def generate_questions_admin(
    db: Session, payload: MCQGenerateRequest, actor: User, request: Request | None = None
) -> dict:
    ensure_learning_seed(db)
    topic = db.get(LearningTopic, payload.topic_id)
    if topic is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning topic not found.")

    cfg = db.get(AssessmentSettings, 1)
    max_per_hr = cfg.max_ai_generations_per_hour if cfg else 10
    ai_enabled = cfg.ai_generation_enabled if cfg else True

    if not check_and_record_ai_rate_limit(actor.id, max_per_hr):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"AI MCQ generation rate limit exceeded ({max_per_hr}/hour).",
        )

    items, gen_source, warning = generate_mcqs_for_topic(
        topic_title=topic.title,
        curated_summary=topic.curated_summary,
        key_rules=list(topic.key_rules_json or []),
        source_reference=topic.source_reference,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
        language=payload.language,
        include_explanation=payload.include_explanation,
        ai_enabled=ai_enabled,
    )

    created_ids: list[int] = []
    for item in items:
        q = AssessmentQuestion(
            topic_id=topic.id,
            difficulty=payload.difficulty,
            language=payload.language,
            question_text=item.question_text,
            options_json=item.options,
            correct_option_index=item.correct_option_index,
            explanation=item.explanation,
            source_reference=item.source_reference,
            generation_source=gen_source,
            approval_status="pending",
            created_by_user_id=actor.id,
        )
        db.add(q)
        db.flush()
        created_ids.append(q.id)

    record_audit(
        db,
        action="assessment_questions_generated",
        resource_type="assessment_question",
        resource_id=str(topic.id),
        actor_user_id=actor.id,
        details={"count": len(created_ids), "generation_source": gen_source, "warning": warning},
        request=request,
    )
    db.commit()
    return {
        "created_count": len(created_ids),
        "question_ids": created_ids,
        "generation_source": gen_source,
        "approval_status": "pending",
        "warning": warning,
    }


def list_questions_admin(
    db: Session,
    *,
    topic_id: int | None = None,
    approval_status: str | None = None,
    difficulty: str | None = None,
) -> list[AssessmentQuestionAdminOut]:
    ensure_learning_seed(db)
    stmt = (
        select(AssessmentQuestion)
        .options(selectinload(AssessmentQuestion.topic))
        .order_by(AssessmentQuestion.id.desc())
    )
    if topic_id is not None:
        stmt = stmt.where(AssessmentQuestion.topic_id == topic_id)
    if approval_status:
        stmt = stmt.where(AssessmentQuestion.approval_status == approval_status)
    if difficulty:
        stmt = stmt.where(AssessmentQuestion.difficulty == difficulty)

    rows = db.scalars(stmt).all()
    return [
        AssessmentQuestionAdminOut(
            id=q.id,
            topic_id=q.topic_id,
            topic_title=q.topic.title if q.topic else "Unknown",
            difficulty=q.difficulty,
            language=q.language,
            question_text=q.question_text,
            options=list(q.options_json or []),
            correct_option_index=q.correct_option_index,
            explanation=q.explanation,
            source_reference=q.source_reference,
            generation_source=q.generation_source,
            approval_status=q.approval_status,
            created_at=q.created_at,
        )
        for q in rows
    ]


def review_question_admin(
    db: Session,
    question_id: int,
    payload: AssessmentQuestionReviewUpdate,
    actor: User,
    request: Request | None = None,
) -> AssessmentQuestionAdminOut:
    q = db.scalar(
        select(AssessmentQuestion)
        .options(selectinload(AssessmentQuestion.topic))
        .where(AssessmentQuestion.id == question_id)
    )
    if q is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")

    if payload.question_text is not None:
        q.question_text = payload.question_text
    if payload.options is not None:
        cleaned = [o.strip() for o in payload.options]
        if len(cleaned) != 4 or any(not o for o in cleaned) or len(set(o.lower() for o in cleaned)) < 4:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Question must have 4 distinct non-empty options.",
            )
        q.options_json = cleaned
    if payload.correct_option_index is not None:
        q.correct_option_index = payload.correct_option_index
    if payload.explanation is not None:
        q.explanation = payload.explanation
    if payload.difficulty is not None:
        q.difficulty = payload.difficulty
    if payload.approval_status is not None:
        q.approval_status = payload.approval_status
        q.reviewed_by_user_id = actor.id
        q.reviewed_at = _utcnow()

    record_audit(
        db,
        action="assessment_question_reviewed",
        resource_type="assessment_question",
        resource_id=str(q.id),
        actor_user_id=actor.id,
        details={"approval_status": q.approval_status},
        request=request,
    )
    db.commit()
    return AssessmentQuestionAdminOut(
        id=q.id,
        topic_id=q.topic_id,
        topic_title=q.topic.title if q.topic else "Unknown",
        difficulty=q.difficulty,
        language=q.language,
        question_text=q.question_text,
        options=list(q.options_json or []),
        correct_option_index=q.correct_option_index,
        explanation=q.explanation,
        source_reference=q.source_reference,
        generation_source=q.generation_source,
        approval_status=q.approval_status,
        created_at=q.created_at,
    )


def get_assessment_settings_admin(db: Session) -> AssessmentSettingsOut:
    ensure_learning_seed(db)
    cfg = db.get(AssessmentSettings, 1)
    settings = get_settings()
    return AssessmentSettingsOut(
        ai_generation_enabled=cfg.ai_generation_enabled if cfg else True,
        default_timed_seconds_per_question=cfg.default_timed_seconds_per_question if cfg else 45,
        max_ai_generations_per_hour=cfg.max_ai_generations_per_hour if cfg else 10,
        configured_ai_provider=settings.AI_PROVIDER,
        configured_ai_model=settings.AI_MODEL_NAME,
    )


def update_assessment_settings_admin(
    db: Session, payload: AssessmentSettingsUpdate, actor: User, request: Request | None = None
) -> AssessmentSettingsOut:
    ensure_learning_seed(db)
    cfg = db.get(AssessmentSettings, 1)
    assert cfg is not None
    if payload.ai_generation_enabled is not None:
        cfg.ai_generation_enabled = payload.ai_generation_enabled
    if payload.default_timed_seconds_per_question is not None:
        cfg.default_timed_seconds_per_question = payload.default_timed_seconds_per_question
    if payload.max_ai_generations_per_hour is not None:
        cfg.max_ai_generations_per_hour = payload.max_ai_generations_per_hour
    cfg.updated_by_user_id = actor.id

    record_audit(
        db,
        action="assessment_settings_updated",
        resource_type="assessment_settings",
        resource_id="1",
        actor_user_id=actor.id,
        request=request,
    )
    db.commit()
    return get_assessment_settings_admin(db)


def start_student_attempt(
    db: Session, payload: AssessmentStartRequest, actor: User
) -> AttemptStartOut:
    ensure_learning_seed(db)
    student = _get_student_for_user(db, actor)

    base_stmt = (
        select(AssessmentQuestion)
        .options(selectinload(AssessmentQuestion.topic))
        .where(AssessmentQuestion.approval_status == "approved")
    )
    if payload.topic_id is not None:
        topic = db.get(LearningTopic, payload.topic_id)
        if topic is None or not topic.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active topic not found.")
        base_stmt = base_stmt.where(AssessmentQuestion.topic_id == payload.topic_id)

    all_approved = db.scalars(base_stmt).all()
    if not all_approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No approved questions are available for this selection yet.",
        )

    # Prefer matching difficulty, then pad from remaining approved questions so 5/10/20/30 counts work
    preferred = [q for q in all_approved if q.difficulty == payload.difficulty]
    others = [q for q in all_approved if q.difficulty != payload.difficulty]

    # Prefer questions not in the student's most recent attempt (retake variety)
    last_attempt = db.scalar(
        select(AssessmentAttempt)
        .where(AssessmentAttempt.student_id == student.id)
        .order_by(AssessmentAttempt.id.desc())
    )
    prev_ids = set(last_attempt.question_order_json or []) if last_attempt else set()

    def _prioritize_fresh(pool: list[AssessmentQuestion]) -> list[AssessmentQuestion]:
        fresh = [q for q in pool if q.id not in prev_ids]
        seen = [q for q in pool if q.id in prev_ids]
        random.shuffle(fresh)
        random.shuffle(seen)
        return fresh + seen

    ordered_pool = _prioritize_fresh(preferred) + _prioritize_fresh(others)
    selected = ordered_pool[: min(payload.question_count, len(ordered_pool))]
    random.shuffle(selected)

    cfg = db.get(AssessmentSettings, 1)
    sec_per_q = cfg.default_timed_seconds_per_question if cfg else 45
    time_limit = len(selected) * sec_per_q if payload.timed_mode else None

    attempt = AssessmentAttempt(
        student_id=student.id,
        topic_id=payload.topic_id,
        difficulty=payload.difficulty,
        question_count=len(selected),
        timed_mode=payload.timed_mode,
        time_limit_seconds=time_limit,
        status="in_progress",
        question_order_json=[q.id for q in selected],
        total_questions=len(selected),
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return AttemptStartOut(
        attempt_id=attempt.id,
        topic_id=attempt.topic_id,
        difficulty=attempt.difficulty,
        question_count=attempt.question_count,
        timed_mode=attempt.timed_mode,
        time_limit_seconds=attempt.time_limit_seconds,
        started_at=attempt.started_at,
        status=attempt.status,
        questions=[
            AttemptQuestionStudentOut(
                question_id=q.id,
                topic_id=q.topic_id,
                topic_title=q.topic.title if q.topic else "General",
                difficulty=q.difficulty,
                question_text=q.question_text,
                options=list(q.options_json or []),
            )
            for q in selected
        ],
    )


def submit_student_attempt(
    db: Session,
    attempt_id: int,
    payload: AttemptSubmitRequest,
    actor: User,
    request: Request | None = None,
) -> AttemptDetailOut:
    student = _get_student_for_user(db, actor)
    attempt = db.scalar(
        select(AssessmentAttempt)
        .options(selectinload(AssessmentAttempt.answers))
        .where(AssessmentAttempt.id == attempt_id)
    )
    if attempt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attempt not found.")
    if attempt.student_id != student.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if attempt.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This test attempt has already been submitted.",
        )

    now = _utcnow()
    elapsed = max(0, int((now - _as_utc(attempt.started_at)).total_seconds()))
    expired = bool(
        attempt.timed_mode
        and attempt.time_limit_seconds is not None
        and elapsed > attempt.time_limit_seconds + 5
    )

    q_ids = list(attempt.question_order_json or [])
    questions = db.scalars(
        select(AssessmentQuestion)
        .options(selectinload(AssessmentQuestion.topic))
        .where(AssessmentQuestion.id.in_(q_ids))
    ).all()
    q_map = {q.id: q for q in questions}
    ans_map = {a.question_id: a.selected_option_index for a in payload.answers}

    # Server-side grading (never trust client score)
    correct_count = 0
    for qid in q_ids:
        q = q_map.get(qid)
        if q is None:
            continue
        chosen = ans_map.get(qid)
        is_right = chosen is not None and chosen == q.correct_option_index
        if is_right:
            correct_count += 1
        db.add(
            AssessmentAttemptAnswer(
                attempt_id=attempt.id,
                question_id=qid,
                selected_option_index=chosen,
                is_correct=is_right,
            )
        )

    total = len(q_ids)
    acc = (
        (Decimal(correct_count) * Decimal(100) / Decimal(total)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if total > 0
        else Decimal("0.00")
    )

    attempt.score_correct = correct_count
    attempt.total_questions = total
    attempt.accuracy_pct = acc
    attempt.submitted_at = now
    attempt.duration_seconds = elapsed
    attempt.status = "expired" if expired else "completed"

    record_audit(
        db,
        action="assessment_attempt_submitted",
        resource_type="assessment_attempt",
        resource_id=str(attempt.id),
        actor_user_id=actor.id,
        details={"score_correct": correct_count, "total": total, "status": attempt.status},
        request=request,
    )
    db.commit()
    return get_attempt_detail(db, attempt.id, actor)


def get_attempt_detail(db: Session, attempt_id: int, actor: User) -> AttemptDetailOut:
    attempt = db.scalar(
        select(AssessmentAttempt)
        .options(selectinload(AssessmentAttempt.answers))
        .where(AssessmentAttempt.id == attempt_id)
    )
    if attempt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attempt not found.")

    if actor.role == UserRole.STUDENT:
        student = _get_student_for_user(db, actor)
        if attempt.student_id != student.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    elif actor.role == UserRole.INSTRUCTOR:
        if not _instructor_assigned_to_student(db, actor, attempt.student_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    q_ids = list(attempt.question_order_json or [])
    questions = db.scalars(
        select(AssessmentQuestion)
        .options(selectinload(AssessmentQuestion.topic))
        .where(AssessmentQuestion.id.in_(q_ids))
    ).all()
    q_map = {q.id: q for q in questions}
    ans_by_qid = {a.question_id: a for a in attempt.answers}

    topic_title = "Mixed Topics"
    if attempt.topic_id:
        t = db.get(LearningTopic, attempt.topic_id)
        if t:
            topic_title = t.title

    reviews: list[AttemptAnswerReviewOut] = []
    if attempt.status != "in_progress":
        for qid in q_ids:
            q = q_map.get(qid)
            if q is None:
                continue
            a = ans_by_qid.get(qid)
            reviews.append(
                AttemptAnswerReviewOut(
                    question_id=q.id,
                    topic_title=q.topic.title if q.topic else "General",
                    question_text=q.question_text,
                    options=list(q.options_json or []),
                    selected_option_index=a.selected_option_index if a else None,
                    correct_option_index=q.correct_option_index,
                    is_correct=a.is_correct if a else False,
                    explanation=q.explanation,
                    source_reference=q.source_reference,
                )
            )

    return AttemptDetailOut(
        attempt_id=attempt.id,
        topic_id=attempt.topic_id,
        topic_title=topic_title,
        difficulty=attempt.difficulty,
        question_count=attempt.question_count,
        timed_mode=attempt.timed_mode,
        time_limit_seconds=attempt.time_limit_seconds,
        started_at=attempt.started_at,
        submitted_at=attempt.submitted_at,
        duration_seconds=attempt.duration_seconds,
        status=attempt.status,
        score_correct=attempt.score_correct,
        total_questions=attempt.total_questions,
        accuracy_pct=float(attempt.accuracy_pct),
        answers=reviews,
    )


def list_student_attempts(db: Session, actor: User) -> list[AttemptDetailOut]:
    student = _get_student_for_user(db, actor)
    attempts = db.scalars(
        select(AssessmentAttempt)
        .where(
            AssessmentAttempt.student_id == student.id,
            AssessmentAttempt.status.in_(["completed", "expired"]),
        )
        .order_by(AssessmentAttempt.id.desc())
    ).all()
    topics_map = {t.id: t.title for t in db.scalars(select(LearningTopic)).all()}
    return [
        AttemptDetailOut(
            attempt_id=a.id,
            topic_id=a.topic_id,
            topic_title=topics_map.get(a.topic_id, "Mixed Topics") if a.topic_id else "Mixed Topics",
            difficulty=a.difficulty,
            question_count=a.question_count,
            timed_mode=a.timed_mode,
            time_limit_seconds=a.time_limit_seconds,
            started_at=a.started_at,
            submitted_at=a.submitted_at,
            duration_seconds=a.duration_seconds,
            status=a.status,
            score_correct=a.score_correct,
            total_questions=a.total_questions,
            accuracy_pct=float(a.accuracy_pct),
            answers=[],
        )
        for a in attempts
    ]


def _build_progress_for_student(db: Session, student_id: int) -> StudentLearningProgressOut:
    attempts = db.scalars(
        select(AssessmentAttempt)
        .options(selectinload(AssessmentAttempt.answers))
        .where(
            AssessmentAttempt.student_id == student_id,
            AssessmentAttempt.status.in_(["completed", "expired"]),
        )
        .order_by(AssessmentAttempt.id.asc())
    ).all()

    if not attempts:
        return StudentLearningProgressOut(
            completed_tests=0,
            overall_accuracy_pct=0.0,
            total_questions_answered=0,
            total_correct=0,
            weak_topics=[],
            topic_performance=[],
            score_trend=[],
            recommended_topics=["Indian Traffic Signs & Road Markings", "Traffic Signals"],
        )

    topics_map = {t.id: t.title for t in db.scalars(select(LearningTopic)).all()}
    all_qids = {a.question_id for att in attempts for a in att.answers}
    q_to_topic: dict[int, int] = {}
    if all_qids:
        for q in db.scalars(select(AssessmentQuestion).where(AssessmentQuestion.id.in_(all_qids))).all():
            q_to_topic[q.id] = q.topic_id

    topic_stats: dict[int, dict] = defaultdict(lambda: {"answered": 0, "correct": 0, "attempts": set()})
    total_q = 0
    total_c = 0
    trend: list[AttemptTrendPoint] = []

    for att in attempts:
        total_q += att.total_questions
        total_c += att.score_correct
        for ans in att.answers:
            tid = q_to_topic.get(ans.question_id)
            if tid is not None:
                topic_stats[tid]["answered"] += 1
                topic_stats[tid]["correct"] += 1 if ans.is_correct else 0
                topic_stats[tid]["attempts"].add(att.id)
        trend.append(
            AttemptTrendPoint(
                attempt_id=att.id,
                submitted_at=att.submitted_at or att.started_at,
                topic_title=topics_map.get(att.topic_id, "Mixed Topics") if att.topic_id else "Mixed Topics",
                difficulty=att.difficulty,
                score_correct=att.score_correct,
                total_questions=att.total_questions,
                accuracy_pct=float(att.accuracy_pct),
            )
        )

    topic_perf: list[TopicPerformancePoint] = []
    for tid, st in topic_stats.items():
        ans_cnt = st["answered"]
        cor_cnt = st["correct"]
        acc = round((cor_cnt * 100.0) / ans_cnt, 2) if ans_cnt > 0 else 0.0
        topic_perf.append(
            TopicPerformancePoint(
                topic_id=tid,
                topic_title=topics_map.get(tid, f"Topic #{tid}"),
                attempts_count=len(st["attempts"]),
                questions_answered=ans_cnt,
                correct_answers=cor_cnt,
                accuracy_pct=acc,
            )
        )
    topic_perf.sort(key=lambda x: x.accuracy_pct)
    weak = [tp for tp in topic_perf if tp.accuracy_pct < 70.0]
    overall = round((total_c * 100.0) / total_q, 2) if total_q > 0 else 0.0

    # Recommendations strictly grounded in recorded weak topics or untested topics
    recommended = [w.topic_title for w in weak[:3]]
    if not recommended:
        untested = [title for tid, title in topics_map.items() if tid not in topic_stats]
        recommended = untested[:3] if untested else [tp.topic_title for tp in topic_perf[:2]]

    return StudentLearningProgressOut(
        completed_tests=len(attempts),
        overall_accuracy_pct=overall,
        total_questions_answered=total_q,
        total_correct=total_c,
        weak_topics=weak,
        topic_performance=topic_perf,
        score_trend=trend,
        recommended_topics=recommended,
    )


def get_student_learning_progress(db: Session, actor: User) -> StudentLearningProgressOut:
    ensure_learning_seed(db)
    student = _get_student_for_user(db, actor)
    return _build_progress_for_student(db, student.id)


def _instructor_assigned_to_student(db: Session, actor: User, student_id: int) -> bool:
    inst = db.scalar(select(Instructor).where(Instructor.user_id == actor.id))
    if inst is None:
        return False
    has_assign = db.scalar(
        select(StudentInstructorAssignment.id).where(
            StudentInstructorAssignment.instructor_id == inst.id,
            StudentInstructorAssignment.student_id == student_id,
            StudentInstructorAssignment.is_active.is_(True),
        )
    )
    if has_assign is not None:
        return True
    has_booking = db.scalar(
        select(Booking.id).where(
            Booking.instructor_id == inst.id,
            Booking.student_id == student_id,
        )
    )
    return has_booking is not None


def list_students_performance(db: Session, actor: User) -> list[StudentPerformanceSummaryOut]:
    ensure_learning_seed(db)
    if actor.role == UserRole.ADMIN:
        students = db.scalars(select(Student).order_by(Student.id)).all()
    elif actor.role == UserRole.INSTRUCTOR:
        inst = db.scalar(select(Instructor).where(Instructor.user_id == actor.id))
        if inst is None:
            return []
        assigned_ids = set(
            db.scalars(
                select(StudentInstructorAssignment.student_id).where(
                    StudentInstructorAssignment.instructor_id == inst.id,
                    StudentInstructorAssignment.is_active.is_(True),
                )
            ).all()
        )
        booked_ids = set(
            db.scalars(select(Booking.student_id).where(Booking.instructor_id == inst.id)).all()
        )
        target_ids = assigned_ids | booked_ids
        if not target_ids:
            return []
        students = db.scalars(select(Student).where(Student.id.in_(target_ids)).order_by(Student.id)).all()
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    out: list[StudentPerformanceSummaryOut] = []
    for s in students:
        prog = _build_progress_for_student(db, s.id)
        last_dt = prog.score_trend[-1].submitted_at if prog.score_trend else None
        out.append(
            StudentPerformanceSummaryOut(
                student_id=s.id,
                student_code=s.student_code,
                student_name=s.full_name,
                completed_tests=prog.completed_tests,
                overall_accuracy_pct=prog.overall_accuracy_pct,
                weak_topics=[w.topic_title for w in prog.weak_topics],
                recommended_topics=prog.recommended_topics,
                last_attempt_at=last_dt,
            )
        )
    return out
