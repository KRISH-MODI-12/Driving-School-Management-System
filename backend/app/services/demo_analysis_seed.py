"""Idempotent seeding of clearly-labelled simulated Driving Analysis demo reports."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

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
from app.models.user import User

SIMULATED_TEMPLATES = [
    {
        "tier": "Average",
        "overall": 74,
        "steering": 76,
        "lane": 72,
        "speed": 75,
        "braking": 71,
        "turning": 74,
        "session_info": "Car Learner — Urban Junctions & Lane Discipline (45 min)",
        "seatbelt_status": "detected",
        "head_orientation": "forward_attentive",
        "hand_position": "two_hands_detected",
        "posture": "upright_centered",
        "safety_observations": [
            "Seatbelt fastened throughout the session.",
            "Occasional late braking before zebra crossings in moderate traffic.",
            "Left-hand lane positioning drifted slightly on wide curves.",
        ],
        "recommendations": [
            "Begin progressive braking 20–30 metres earlier before intersections.",
            "Scan left and center mirrors 3 seconds before lane shifts.",
        ],
        "instructor_comment": "Good baseline control; focus on smoother deceleration and earlier mirror checks.",
        "recommended_practice": "Practice progressive braking and left-lane centering on suburban roads.",
    },
    {
        "tier": "Good",
        "overall": 85,
        "steering": 87,
        "lane": 84,
        "speed": 86,
        "braking": 83,
        "turning": 85,
        "session_info": "Car Learner — Roundabouts & Traffic Signals (45 min)",
        "seatbelt_status": "detected",
        "head_orientation": "mirror_scan_active",
        "hand_position": "two_hands_9_and_3",
        "posture": "upright_centered",
        "safety_observations": [
            "Consistent two-hand steering control at 9-and-3 position.",
            "Proper indicator usage prior to roundabout entry and exit.",
            "Minor speed fluctuation while merging into 40 km/h traffic.",
        ],
        "recommendations": [
            "Maintain steady throttle when exiting roundabouts.",
            "Hold clutch bite point smoothly during uphill stop-and-go.",
        ],
        "instructor_comment": "Strong improvement in lane discipline and mirror scanning cadence.",
        "recommended_practice": "Refine steady throttle control during roundabout exits and merges.",
    },
    {
        "tier": "Excellent",
        "overall": 93,
        "steering": 95,
        "lane": 92,
        "speed": 94,
        "braking": 91,
        "turning": 93,
        "session_info": "Car + Licence — Mock RTO Road Assessment (45 min)",
        "seatbelt_status": "detected",
        "head_orientation": "balanced_scan",
        "hand_position": "two_hands_9_and_3",
        "posture": "upright_centered",
        "safety_observations": [
            "Smooth clutch-brake coordination and clean stops at stop lines.",
            "Consistent left-hand traffic discipline and safe overtaking clearance.",
            "Proactive pedestrian yielding at marked crossings.",
        ],
        "recommendations": [
            "Continue consistent blind-spot shoulder checks before reversing.",
        ],
        "instructor_comment": "Ready for RTO practical test; calm judgement and accurate vehicle placement.",
        "recommended_practice": "One final parallel-parking precision warm-up before RTO test.",
    },
    {
        "tier": "Needs Improvement",
        "overall": 59,
        "steering": 62,
        "lane": 56,
        "speed": 58,
        "braking": 57,
        "turning": 61,
        "session_info": "Car Learner — Basic Controls & Clutch Balance (45 min)",
        "seatbelt_status": "detected",
        "head_orientation": "downward_glance_frequent",
        "hand_position": "single_hand_intermittent",
        "posture": "leaning_forward",
        "safety_observations": [
            "Frequent downward glances toward gear lever during shifts.",
            "Abrupt clutch release causing minor stalling at low speed.",
            "Wide turning radius on left-hand urban corners.",
        ],
        "recommendations": [
            "Practice gear shifts by feel without looking away from the road.",
            "Keep both hands on the steering wheel except during active gear changes.",
            "Reduce speed before entering turns to tighten turning arc.",
        ],
        "instructor_comment": "Needs additional low-speed clutch control and eyes-up shifting practice.",
        "recommended_practice": "Schedule 2 clutch-and-gear proving ground sessions before main road traffic.",
    },
]


def _ensure_sim_model_version(db: Session) -> AnalysisModelVersion:
    mv = db.scalar(
        select(AnalysisModelVersion).where(
            AnalysisModelVersion.name == "drivex-simulated-demo",
            AnalysisModelVersion.version == "demo-1.0",
        )
    )
    if mv is None:
        mv = AnalysisModelVersion(
            name="drivex-simulated-demo",
            version="demo-1.0",
            config_json={"mode": "simulated_demo", "note": "Non-camera demo assessment data"},
        )
        db.add(mv)
        db.flush()
    return mv


def _create_sim_report(
    db: Session,
    *,
    mv: AnalysisModelVersion,
    student: Student,
    instructor_user_id: int | None,
    idx: int,
    tpl: dict,
    days_ago: int,
) -> bool:
    key = f"SIM-DEMO-DA-{student.student_code}-{idx:02d}"
    if db.scalar(select(DrivingVideo.id).where(DrivingVideo.stored_filename == key)) is not None:
        return False

    now = datetime.now(timezone.utc)
    report_dt = now - timedelta(days=days_ago)
    date_str = report_dt.date().isoformat()

    video = DrivingVideo(
        student_id=student.id,
        booking_id=None,
        consent_granted=True,
        consent_purpose="SIMULATED DEMO DATA — Educational demonstration report",
        original_filename=f"SIMULATED_DEMO_{student.student_code}_Session_{idx}.mp4",
        stored_filename=key,
        content_type="video/mp4",
        file_size_bytes=0,
        duration_seconds=2700.0,
        retention_until=now + timedelta(days=365),
        is_deleted=True,
        uploaded_by_user_id=instructor_user_id,
        created_at=report_dt,
    )
    db.add(video)
    db.flush()

    job = VideoAnalysisJob(
        video_id=video.id,
        status=AnalysisJobStatus.COMPLETED,
        progress_percent=100,
        sample_fps=1.0,
        process_width=640,
        confidence_threshold=0.45,
        processing_time_ms=420,
        created_at=report_dt,
        completed_at=report_dt,
    )
    db.add(job)
    db.flush()

    summary = {
        "is_simulated_demo": True,
        "source_label": "SIMULATED DEMO DATA",
        "analysis_date": date_str,
        "student_code": student.student_code,
        "student_name": student.full_name,
        "session_info": tpl["session_info"],
        "performance_tier": tpl["tier"],
        "overall_score": tpl["overall"],
        "metrics": {
            "steering_control": tpl["steering"],
            "lane_discipline": tpl["lane"],
            "speed_management": tpl["speed"],
            "braking_control": tpl["braking"],
            "turning_technique": tpl["turning"],
        },
        "safety_observations": tpl["safety_observations"],
        "improvement_recommendations": tpl["recommendations"],
        "review_status": "Reviewed (Simulated)",
    }

    result = DrivingAnalysisResult(
        job_id=job.id,
        student_id=student.id,
        model_version_id=mv.id,
        frames_analyzed=180,
        seatbelt_status=tpl["seatbelt_status"],
        dominant_head_orientation=tpl["head_orientation"],
        hand_position_status=tpl["hand_position"],
        posture_status=tpl["posture"],
        summary_json=summary,
        created_at=report_dt,
    )
    db.add(result)
    db.flush()

    db.add(
        DrivingDetectionEvent(
            result_id=result.id,
            timestamp_sec=120.0,
            module_name="simulated_demo",
            event_type="session_observation",
            observation_kind="simulated_metric",
            label=f"{tpl['tier']} Session Benchmark ({tpl['overall']}/100)",
            confidence=0.95,
            review_status=ReviewDecision.ACCEPTED,
            instructor_comment=tpl["instructor_comment"],
            reviewed_by_user_id=instructor_user_id,
            reviewed_at=report_dt,
        )
    )

    db.add(
        InstructorAnalysisReview(
            result_id=result.id,
            instructor_user_id=instructor_user_id,
            comments=tpl["instructor_comment"],
            recommended_practice=tpl["recommended_practice"],
            created_at=report_dt,
        )
    )
    return True


def seed_simulated_driving_analysis_reports(db: Session) -> int:
    """Idempotently seed simulated Driving Analysis reports for demo.student@drivex.app and DEMO-STU cohorts."""
    mv = _ensure_sim_model_version(db)
    created = 0

    # 1. Legacy showcase student demo.student@drivex.app (3-session progression: Average -> Good -> Excellent)
    legacy_user = db.scalar(select(User).where(User.email == "demo.student@drivex.app"))
    if legacy_user is not None:
        legacy_stu = db.scalar(select(Student).where(Student.user_id == legacy_user.id))
        if legacy_stu is not None:
            assign = db.scalar(
                select(StudentInstructorAssignment).where(
                    StudentInstructorAssignment.student_id == legacy_stu.id,
                    StudentInstructorAssignment.is_active.is_(True),
                )
            )
            inst_user_id = None
            if assign is not None:
                inst = db.get(Instructor, assign.instructor_id)
                inst_user_id = inst.user_id if inst else None

            for idx, (tpl_idx, days_ago) in enumerate([(0, 18), (1, 9), (2, 2)], start=1):
                if _create_sim_report(
                    db,
                    mv=mv,
                    student=legacy_stu,
                    instructor_user_id=inst_user_id,
                    idx=idx,
                    tpl=SIMULATED_TEMPLATES[tpl_idx],
                    days_ago=days_ago,
                ):
                    created += 1

    # 2. Seed 4 performance-tier reports per dedicated demo instructor (DEMO-INST-001, 002, 003)
    for inst_code in ("DEMO-INST-001", "DEMO-INST-002", "DEMO-INST-003"):
        inst = db.scalar(select(Instructor).where(Instructor.instructor_code == inst_code))
        if inst is None:
            continue
        assigned_students = list(
            db.scalars(
                select(Student)
                .join(StudentInstructorAssignment, StudentInstructorAssignment.student_id == Student.id)
                .where(
                    StudentInstructorAssignment.instructor_id == inst.id,
                    StudentInstructorAssignment.is_active.is_(True),
                    Student.student_code.like("DEMO-STU-%"),
                )
                .order_by(Student.student_code.asc())
                .limit(4)
            ).all()
        )
        for slot, stu in enumerate(assigned_students):
            tpl = SIMULATED_TEMPLATES[slot % len(SIMULATED_TEMPLATES)]
            if _create_sim_report(
                db,
                mv=mv,
                student=stu,
                instructor_user_id=inst.user_id,
                idx=1,
                tpl=tpl,
                days_ago=4 + slot * 3,
            ):
                created += 1

    db.commit()
    return created
