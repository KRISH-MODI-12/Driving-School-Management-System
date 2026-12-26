"""AI-Powered Reporting service aggregating actual recorded driving, assessment, CV, and test data."""

from collections import Counter, defaultdict
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.booking import Booking
from app.models.driving_analysis import DrivingAnalysisResult
from app.models.instructor import Instructor, StudentInstructorAssignment
from app.models.learning import AssessmentAttempt
from app.models.progress import DrivingSkillAssessment
from app.models.student import Student
from app.models.user import User, UserRole
from app.models.virtual_coach import SimulatorMistake, SimulatorSession


def _week_label(dt: datetime) -> str:
    d = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    iso = d.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _month_label(dt: datetime) -> str:
    d = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return f"{d.year}-{d.month:02d}"


def build_student_ai_report(db: Session, student_id: int) -> dict:
    """Compute a grounded AI driving performance report strictly from recorded database records."""
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    sim_sessions = db.scalars(
        select(SimulatorSession)
        .options(
            selectinload(SimulatorSession.mistakes),
            selectinload(SimulatorSession.performance),
        )
        .where(SimulatorSession.student_id == student_id)
        .order_by(SimulatorSession.id.asc())
    ).all()
    completed_sims = [
        s for s in sim_sessions if s.performance is not None and s.performance.score is not None
    ]

    skill_assessments = db.scalars(
        select(DrivingSkillAssessment)
        .options(selectinload(DrivingSkillAssessment.instructor))
        .where(DrivingSkillAssessment.student_id == student_id)
        .order_by(DrivingSkillAssessment.assessed_at.asc(), DrivingSkillAssessment.id.asc())
    ).all()

    test_attempts = db.scalars(
        select(AssessmentAttempt)
        .where(
            AssessmentAttempt.student_id == student_id,
            AssessmentAttempt.status.in_(["completed", "expired"]),
        )
        .order_by(AssessmentAttempt.id.asc())
    ).all()

    cv_results = db.scalars(
        select(DrivingAnalysisResult)
        .where(DrivingAnalysisResult.student_id == student_id)
        .order_by(DrivingAnalysisResult.id.asc())
    ).all()

    # Aggregate actual scores
    sim_scores = [int(s.performance.score) for s in completed_sims if s.performance is not None]
    avg_sim = round(sum(sim_scores) / len(sim_scores), 1) if sim_scores else None

    rating_map = {"not_started": 20, "needs_practice": 45, "learning": 62, "competent": 88}
    inst_scores = [
        rating_map.get(getattr(a.rating, "value", str(a.rating)), 70) for a in skill_assessments
    ]
    avg_inst = round(sum(inst_scores) / len(inst_scores), 1) if inst_scores else None

    test_scores = [float(a.accuracy_pct) for a in test_attempts]
    avg_test = round(sum(test_scores) / len(test_scores), 1) if test_scores else None

    components = [v for v in (avg_sim, avg_inst, avg_test) if v is not None]
    overall_score = round(sum(components) / len(components), 1) if components else 0.0

    # Repeated mistakes with severity
    mistake_counts: Counter[str] = Counter()
    mistake_severities: dict[str, Counter[str]] = defaultdict(Counter)
    for s in sim_sessions:
        for m in s.mistakes:
            mistake_counts[m.mistake_type] += 1
            mistake_severities[m.mistake_type][m.severity] += 1
    repeated_mistakes = [
        {
            "mistake_type": k,
            "count": v,
            "severity": mistake_severities[k].most_common(1)[0][0] if mistake_severities[k] else "medium",
        }
        for k, v in mistake_counts.most_common(6)
    ]

    # Weekly & Monthly progress trends
    weekly_buckets: dict[str, list[float]] = defaultdict(list)
    weekly_sim_buckets: dict[str, list[float]] = defaultdict(list)
    weekly_test_buckets: dict[str, list[float]] = defaultdict(list)
    monthly_buckets: dict[str, list[float]] = defaultdict(list)
    for s in completed_sims:
        dt = s.completed_at or s.started_at
        if dt and s.performance is not None:
            sc = float(s.performance.score)
            wk = _week_label(dt)
            weekly_buckets[wk].append(sc)
            weekly_sim_buckets[wk].append(sc)
            monthly_buckets[_month_label(dt)].append(sc)
    for a in test_attempts:
        dt = a.submitted_at or a.started_at
        if dt:
            sc = float(a.accuracy_pct)
            wk = _week_label(dt)
            weekly_buckets[wk].append(sc)
            weekly_test_buckets[wk].append(sc)
            monthly_buckets[_month_label(dt)].append(sc)

    weekly_progress = [
        {
            "period": k,
            "avg_score": round(sum(v) / len(v), 1),
            "accuracy_pct": round(sum(weekly_test_buckets[k]) / len(weekly_test_buckets[k]), 1)
            if weekly_test_buckets[k]
            else round(sum(v) / len(v), 1),
            "safety_score": round(sum(weekly_sim_buckets[k]) / len(weekly_sim_buckets[k]), 1)
            if weekly_sim_buckets[k]
            else round(sum(v) / len(v), 1),
            "samples": len(v),
        }
        for k, v in sorted(weekly_buckets.items())
    ]
    monthly_progress = [
        {"period": k, "avg_score": round(sum(v) / len(v), 1), "samples": len(v)}
        for k, v in sorted(monthly_buckets.items())
    ]

    # Improvement vs declining trend
    all_timeline_scores = [pt["avg_score"] for pt in weekly_progress]
    if len(all_timeline_scores) >= 2:
        delta = round(all_timeline_scores[-1] - all_timeline_scores[0], 1)
        trend_status = "improving" if delta > 2 else "declining" if delta < -2 else "steady"
    elif len(all_timeline_scores) == 1:
        delta = 0.0
        trend_status = "baseline_recorded"
    else:
        delta = 0.0
        trend_status = "no_data"

    latest_assessment = skill_assessments[-1] if skill_assessments else None
    areas_needing_improvement = [
        a.skill_name
        for a in skill_assessments
        if getattr(a.rating, "value", str(a.rating)) in ("not_started", "needs_practice")
    ][:4]

    # AI vs Instructor comparison
    ai_vs_instructor = {
        "ai_simulator_avg": avg_sim,
        "theory_test_avg": avg_test,
        "instructor_practical_avg": avg_inst,
        "cv_analyses_count": len(cv_results),
        "latest_cv_summary": (
            {
                "seatbelt": cv_results[-1].seatbelt_status,
                "head_orientation": cv_results[-1].dominant_head_orientation,
                "hand_position": cv_results[-1].hand_position_status,
                "posture": cv_results[-1].posture_status,
            }
            if cv_results
            else None
        ),
        "latest_instructor_remarks": latest_assessment.notes if latest_assessment else None,
        "latest_assessment_date": latest_assessment.assessed_at.date().isoformat()
        if latest_assessment and latest_assessment.assessed_at
        else None,
        "latest_instructor_name": latest_assessment.instructor.full_name
        if latest_assessment and latest_assessment.instructor
        else None,
        "areas_requiring_improvement": areas_needing_improvement,
    }

    # Grounded recommendations
    recommendations: list[str] = []
    if repeated_mistakes:
        top_m = repeated_mistakes[0]["mistake_type"].replace("_", " ")
        recommendations.append(
            f"Prioritize targeted practice on '{top_m}' (recorded {repeated_mistakes[0]['count']} times)."
        )
    if avg_test is not None and avg_test < 70:
        recommendations.append(
            "Review Indian road-rule curriculum and retake practice tests to lift theory accuracy above 70%."
        )
    if avg_inst is not None and avg_inst < 70:
        recommendations.append(
            "Schedule an instructor-led practical review session focusing on recent assessment remarks."
        )
    if not recommendations:
        recommendations.append(
            "Complete simulator lessons, theory mock tests, and practical sessions to build your performance trend."
        )

    needs_additional_training = bool(
        (overall_score > 0 and overall_score < 65)
        or trend_status == "declining"
        or any(m["count"] >= 3 for m in repeated_mistakes)
    )

    is_demo_student = student.student_code.startswith("DEMO-STU-") or (
        student.email.lower() == "demo.student@drivex.app"
    )
    return {
        "student_id": student.id,
        "student_code": student.student_code,
        "student_name": student.full_name,
        "is_simulated_demo": is_demo_student,
        "overall_driving_score": overall_score,
        "driving_accuracy_pct": avg_test if avg_test is not None else avg_sim,
        "safety_score": avg_sim,
        "trend_status": trend_status,
        "trend_delta": delta,
        "needs_additional_training": needs_additional_training,
        "repeated_mistakes": repeated_mistakes,
        "weekly_progress": weekly_progress,
        "monthly_progress": monthly_progress,
        "ai_vs_instructor": ai_vs_instructor,
        "recommendations": recommendations,
        "data_grounding_note": (
            "SIMULATED DEMO DATA: Computed deterministically from seeded demo simulator, assessment, and theory test records (rule-based recommendations)."
            if is_demo_student
            else "Computed strictly from recorded simulator, assessment, CV, and test records (rule-based recommendations)."
        ),
    }


def ensure_instructor_or_admin_for_student(db: Session, actor: User, student_id: int) -> None:
    if actor.role == UserRole.ADMIN:
        return
    if actor.role == UserRole.INSTRUCTOR:
        inst = db.scalar(select(Instructor).where(Instructor.user_id == actor.id))
        if inst is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
        has_assign = db.scalar(
            select(StudentInstructorAssignment.id).where(
                StudentInstructorAssignment.instructor_id == inst.id,
                StudentInstructorAssignment.student_id == student_id,
                StudentInstructorAssignment.is_active.is_(True),
            )
        )
        has_booking = db.scalar(
            select(Booking.id).where(
                Booking.instructor_id == inst.id,
                Booking.student_id == student_id,
            )
        )
        if has_assign is None and has_booking is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
