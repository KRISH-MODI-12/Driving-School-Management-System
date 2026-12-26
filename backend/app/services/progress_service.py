"""Driving progress services: skill assessment history, theory tests, and lesson history."""

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit
from app.core.config import get_settings
from app.models.booking import Booking, BookingStatus
from app.models.instructor import Instructor
from app.models.progress import DrivingSkillAssessment, STANDARD_DRIVING_SKILLS, TheoryTest
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.progress import (
    SkillAssessmentCreate,
    SkillAssessmentOut,
    StudentProgressSummaryOut,
    TheoryTestCreate,
)


def _assert_progress_read_access(student: Student, actor: User) -> None:
    if actor.role in (UserRole.ADMIN, UserRole.INSTRUCTOR):
        return
    if actor.role == UserRole.STUDENT and student.user_id == actor.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to view this student's progress.",
    )


def record_skill_assessment(
    db: Session, payload: SkillAssessmentCreate, actor: User, request: Request | None = None
) -> SkillAssessmentOut:
    student = db.get(Student, payload.student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    instructor = db.scalar(select(Instructor).where(Instructor.user_id == actor.id))

    if payload.booking_id is not None:
        bk = db.get(Booking, payload.booking_id)
        if bk is None or bk.student_id != student.id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid booking_id.")

    assessment = DrivingSkillAssessment(
        student_id=student.id,
        booking_id=payload.booking_id,
        instructor_id=instructor.id if instructor else None,
        skill_name=payload.skill_name.strip(),
        rating=payload.rating,
        notes=payload.notes.strip() if payload.notes else None,
        recommendation=payload.recommendation.strip() if payload.recommendation else None,
        assessed_by_user_id=actor.id,
    )
    db.add(assessment)
    db.flush()
    record_audit(
        db,
        action="progress.skill_assessed",
        resource_type="driving_skill_assessment",
        actor_user_id=actor.id,
        resource_id=str(assessment.id),
        request=request,
        details={"student_id": student.id, "skill": assessment.skill_name, "rating": assessment.rating.value},
    )
    db.commit()
    db.refresh(assessment)
    return SkillAssessmentOut(
        id=assessment.id,
        student_id=assessment.student_id,
        booking_id=assessment.booking_id,
        instructor_id=assessment.instructor_id,
        instructor_name=instructor.full_name if instructor else actor.full_name,
        skill_name=assessment.skill_name,
        rating=assessment.rating,
        notes=assessment.notes,
        recommendation=assessment.recommendation,
        assessed_at=assessment.assessed_at,
    )


def record_theory_test(
    db: Session, payload: TheoryTestCreate, actor: User, request: Request | None = None
) -> TheoryTest:
    student = db.get(Student, payload.student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    if payload.correct_answers > payload.question_count:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="correct_answers cannot exceed question_count.",
        )

    settings = get_settings()
    threshold = (
        payload.passing_threshold_percent
        if payload.passing_threshold_percent is not None
        else Decimal(settings.THEORY_PASS_PERCENT)
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    score = (
        (Decimal(payload.correct_answers) / Decimal(payload.question_count)) * Decimal("100")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    passed = score >= threshold

    prior_attempts = (
        db.scalar(select(func.count(TheoryTest.id)).where(TheoryTest.student_id == student.id)) or 0
    )

    test = TheoryTest(
        student_id=student.id,
        test_date=payload.test_date or datetime.now(timezone.utc).date(),
        question_count=payload.question_count,
        correct_answers=payload.correct_answers,
        score_percent=score,
        passing_threshold_percent=threshold,
        passed=passed,
        attempt_number=prior_attempts + 1,
        notes=payload.notes.strip() if payload.notes else None,
        recorded_by_user_id=actor.id,
    )
    db.add(test)
    db.flush()
    record_audit(
        db,
        action="progress.theory_test_recorded",
        resource_type="theory_test",
        actor_user_id=actor.id,
        resource_id=str(test.id),
        request=request,
        details={"student_id": student.id, "score": str(score), "passed": passed},
    )
    db.commit()
    db.refresh(test)
    return test


def get_student_progress(db: Session, student_id: int, actor: User) -> StudentProgressSummaryOut:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    _assert_progress_read_access(student, actor)

    assessments = list(
        db.scalars(
            select(DrivingSkillAssessment)
            .options(selectinload(DrivingSkillAssessment.instructor))
            .where(DrivingSkillAssessment.student_id == student_id)
            .order_by(DrivingSkillAssessment.assessed_at.desc(), DrivingSkillAssessment.id.desc())
        ).all()
    )
    serialized_assessments = [
        SkillAssessmentOut(
            id=a.id,
            student_id=a.student_id,
            booking_id=a.booking_id,
            instructor_id=a.instructor_id,
            instructor_name=a.instructor.full_name if a.instructor else None,
            skill_name=a.skill_name,
            rating=a.rating,
            notes=a.notes,
            recommendation=a.recommendation,
            assessed_at=a.assessed_at,
        )
        for a in assessments
    ]

    latest_skills: dict[str, SkillAssessmentOut] = {}
    for item in serialized_assessments:
        if item.skill_name not in latest_skills:
            latest_skills[item.skill_name] = item

    tests = list(
        db.scalars(
            select(TheoryTest)
            .where(TheoryTest.student_id == student_id)
            .order_by(TheoryTest.attempt_number.desc())
        ).all()
    )

    completed_bookings = list(
        db.scalars(
            select(Booking)
            .options(
                selectinload(Booking.instructor),
                selectinload(Booking.vehicle),
                selectinload(Booking.course),
                selectinload(Booking.session),
            )
            .where(Booking.student_id == student_id, Booking.status == BookingStatus.COMPLETED)
            .order_by(Booking.start_time.desc())
        ).all()
    )

    return StudentProgressSummaryOut(
        student_id=student.id,
        student_name=student.full_name,
        student_code=student.student_code,
        standard_skills=STANDARD_DRIVING_SKILLS,
        latest_skills=latest_skills,
        assessment_history=serialized_assessments,
        theory_tests=tests,
        completed_lessons=[
            {
                "booking_id": b.id,
                "booking_code": b.booking_code,
                "course_name": b.course.name if b.course else "",
                "instructor_name": b.instructor.full_name if b.instructor else "",
                "vehicle_reg": b.vehicle.registration_number if b.vehicle else "",
                "start_time": b.start_time.isoformat(),
                "duration_minutes": b.duration_minutes,
                "lesson_outcome": b.session.lesson_outcome if b.session else None,
                "instructor_notes": b.session.instructor_notes if b.session else None,
                "attendance_marked": b.session.attendance_marked if b.session else True,
            }
            for b in completed_bookings
        ],
    )
