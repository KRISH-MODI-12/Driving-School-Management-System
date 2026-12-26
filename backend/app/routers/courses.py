"""Course catalog, Admin CRUD, and Student enrollment/renewal/upgrade endpoints."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.course import Course, VehicleCategory, ensure_default_courses
from app.models.student import Enrollment, EnrollmentStatus, Student
from app.models.user import User, UserRole
from app.schemas.student import CourseOut

router = APIRouter(prefix="/courses", tags=["Courses"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CourseCreateIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    name: str = Field(min_length=3, max_length=120)
    vehicle_type: VehicleCategory = VehicleCategory.CAR
    base_fee_inr: int = Field(ge=100, le=500000)
    lessons_count: int = Field(ge=1, le=200)
    lesson_duration_minutes: int = Field(ge=15, le=180)
    includes_rto: bool = False
    validity_days: int = Field(default=90, ge=7, le=730)
    description: str | None = Field(default=None, max_length=1000)


class CourseUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=120)
    base_fee_inr: int | None = Field(default=None, ge=100, le=500000)
    lessons_count: int | None = Field(default=None, ge=1, le=200)
    lesson_duration_minutes: int | None = Field(default=None, ge=15, le=180)
    includes_rto: bool | None = None
    validity_days: int | None = Field(default=None, ge=7, le=730)
    is_active: bool | None = None
    description: str | None = Field(default=None, max_length=1000)


class StudentEnrollmentOut(BaseModel):
    id: int
    course_id: int
    course_code: str
    course_name: str
    vehicle_type: str
    includes_rto: bool
    status: str
    total_lessons_allocated: int
    lessons_completed: int
    extra_lessons: int
    fee_snapshot_inr: int
    amount_paid_inr: int
    enrolled_at: datetime
    expires_at: datetime | None
    is_expired: bool


class UpgradeCourseIn(BaseModel):
    target_course_id: int


def _serialize_course_dict(c: Course) -> dict:
    return {
        "id": c.id,
        "code": c.code,
        "name": c.name,
        "vehicle_type": c.vehicle_type.value if hasattr(c.vehicle_type, "value") else str(c.vehicle_type),
        "base_fee_inr": c.base_fee_inr,
        "lessons_count": c.lessons_count,
        "lesson_duration_minutes": c.lesson_duration_minutes,
        "includes_rto": c.includes_rto,
        "validity_days": c.validity_days,
        "is_active": c.is_active,
        "description": c.description,
    }


def _serialize_enrollment(e: Enrollment) -> StudentEnrollmentOut:
    now = _utcnow()
    exp = e.expires_at
    if exp is not None and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    is_exp = bool(exp is not None and exp < now)
    return StudentEnrollmentOut(
        id=e.id,
        course_id=e.course_id,
        course_code=e.course.code if e.course else "",
        course_name=e.course.name if e.course else "Course",
        vehicle_type=(
            e.course.vehicle_type.value
            if e.course and hasattr(e.course.vehicle_type, "value")
            else "car"
        ),
        includes_rto=bool(e.course.includes_rto) if e.course else False,
        status="expired" if is_exp and e.status == EnrollmentStatus.ACTIVE else e.status.value,
        total_lessons_allocated=e.total_lessons_allocated,
        lessons_completed=e.lessons_completed,
        extra_lessons=e.extra_lessons,
        fee_snapshot_inr=e.fee_snapshot_inr,
        amount_paid_inr=e.amount_paid_inr,
        enrolled_at=e.enrolled_at,
        expires_at=e.expires_at,
        is_expired=is_exp,
    )


@router.get("", response_model=list[CourseOut])
def get_courses(
    include_inactive: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Course]:
    """Return driving courses (Admin can view inactive courses too)."""
    ensure_default_courses(db)
    stmt = select(Course).order_by(Course.id)
    if not (include_inactive and current_user.role == UserRole.ADMIN):
        stmt = stmt.where(Course.is_active.is_(True))
    return list(db.scalars(stmt).all())


@router.get("/manage")
def list_courses_manage(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Admin view of all courses including validity_days and active status."""
    ensure_default_courses(db)
    return [_serialize_course_dict(c) for c in db.scalars(select(Course).order_by(Course.id)).all()]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreateIn,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    ensure_default_courses(db)
    code_up = payload.code.strip().upper()
    if db.scalar(select(Course).where(Course.code == code_up)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Course code already exists.")
    c = Course(
        code=code_up,
        name=payload.name.strip(),
        vehicle_type=payload.vehicle_type,
        base_fee_inr=payload.base_fee_inr,
        lessons_count=payload.lessons_count,
        lesson_duration_minutes=payload.lesson_duration_minutes,
        includes_rto=payload.includes_rto,
        validity_days=payload.validity_days,
        is_active=True,
        description=payload.description,
    )
    db.add(c)
    db.flush()
    record_audit(
        db,
        action="course_created",
        resource_type="course",
        resource_id=str(c.id),
        actor_user_id=admin.id,
        details={"code": c.code, "fee_inr": c.base_fee_inr},
        request=request,
    )
    db.commit()
    db.refresh(c)
    return _serialize_course_dict(c)


@router.patch("/{course_id}")
def update_course(
    course_id: int,
    payload: CourseUpdateIn,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    c = db.get(Course, course_id)
    if c is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")
    for field in (
        "name",
        "base_fee_inr",
        "lessons_count",
        "lesson_duration_minutes",
        "includes_rto",
        "validity_days",
        "is_active",
        "description",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(c, field, val)
    record_audit(
        db,
        action="course_updated",
        resource_type="course",
        resource_id=str(c.id),
        actor_user_id=admin.id,
        request=request,
    )
    db.commit()
    db.refresh(c)
    return _serialize_course_dict(c)


@router.delete("/{course_id}")
def delete_or_deactivate_course(
    course_id: int,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    c = db.get(Course, course_id)
    if c is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")
    enr_cnt = db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == c.id)) or 0
    if enr_cnt > 0:
        c.is_active = False
        action = "deactivated"
    else:
        db.delete(c)
        action = "deleted"
    record_audit(
        db,
        action=f"course_{action}",
        resource_type="course",
        resource_id=str(course_id),
        actor_user_id=admin.id,
        request=request,
    )
    db.commit()
    return {"id": course_id, "result": action}


@router.get("/my-enrollments", response_model=list[StudentEnrollmentOut])
def my_enrollments(
    student_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> list[StudentEnrollmentOut]:
    student = db.scalar(select(Student).where(Student.user_id == student_user.id))
    if student is None:
        return []
    rows = db.scalars(
        select(Enrollment)
        .options(selectinload(Enrollment.course))
        .where(Enrollment.student_id == student.id)
        .order_by(Enrollment.id.desc())
    ).all()
    return [_serialize_enrollment(e) for e in rows]


@router.post("/{course_id}/enroll", response_model=StudentEnrollmentOut, status_code=status.HTTP_201_CREATED)
def student_self_enroll(
    course_id: int,
    request: Request,
    student_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentEnrollmentOut:
    student = db.scalar(select(Student).where(Student.user_id == student_user.id))
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    course = db.get(Course, course_id)
    if course is None or not course.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active course not found.")

    now = _utcnow()
    enr = Enrollment(
        student_id=student.id,
        course_id=course.id,
        status=EnrollmentStatus.ACTIVE,
        total_lessons_allocated=course.lessons_count,
        lessons_completed=0,
        fee_snapshot_inr=course.base_fee_inr,
        amount_paid_inr=0,
        enrolled_at=now,
        expires_at=now + timedelta(days=course.validity_days),
    )
    db.add(enr)
    db.flush()
    record_audit(
        db,
        action="student_course_enrolled",
        resource_type="enrollment",
        resource_id=str(enr.id),
        actor_user_id=student_user.id,
        details={"course_code": course.code},
        request=request,
    )
    db.commit()
    db.expire(enr)
    loaded = db.scalar(
        select(Enrollment).options(selectinload(Enrollment.course)).where(Enrollment.id == enr.id)
    )
    assert loaded is not None
    return _serialize_enrollment(loaded)


@router.post("/enrollments/{enrollment_id}/renew", response_model=StudentEnrollmentOut)
def student_renew_enrollment(
    enrollment_id: int,
    request: Request,
    student_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentEnrollmentOut:
    student = db.scalar(select(Student).where(Student.user_id == student_user.id))
    enr = db.scalar(
        select(Enrollment).options(selectinload(Enrollment.course)).where(Enrollment.id == enrollment_id)
    )
    if student is None or enr is None or enr.student_id != student.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found.")
    now = _utcnow()
    base_dt = enr.expires_at if enr.expires_at and enr.expires_at.replace(tzinfo=timezone.utc) > now else now
    if base_dt.tzinfo is None:
        base_dt = base_dt.replace(tzinfo=timezone.utc)
    days = enr.course.validity_days if enr.course else 90
    enr.expires_at = base_dt + timedelta(days=days)
    enr.status = EnrollmentStatus.ACTIVE
    record_audit(
        db,
        action="student_enrollment_renewed",
        resource_type="enrollment",
        resource_id=str(enr.id),
        actor_user_id=student_user.id,
        request=request,
    )
    db.commit()
    db.refresh(enr)
    return _serialize_enrollment(enr)


@router.post("/enrollments/{enrollment_id}/upgrade", response_model=StudentEnrollmentOut)
def student_upgrade_enrollment(
    enrollment_id: int,
    payload: UpgradeCourseIn,
    request: Request,
    student_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentEnrollmentOut:
    student = db.scalar(select(Student).where(Student.user_id == student_user.id))
    enr = db.scalar(
        select(Enrollment).options(selectinload(Enrollment.course)).where(Enrollment.id == enrollment_id)
    )
    if student is None or enr is None or enr.student_id != student.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found.")
    target = db.get(Course, payload.target_course_id)
    if target is None or not target.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target course not found.")
    if target.id == enr.course_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Already enrolled in this course.")

    now = _utcnow()
    enr.course_id = target.id
    enr.total_lessons_allocated = max(enr.total_lessons_allocated, target.lessons_count)
    enr.fee_snapshot_inr = max(enr.fee_snapshot_inr, target.base_fee_inr)
    enr.expires_at = now + timedelta(days=target.validity_days)
    enr.status = EnrollmentStatus.ACTIVE
    record_audit(
        db,
        action="student_enrollment_upgraded",
        resource_type="enrollment",
        resource_id=str(enr.id),
        actor_user_id=student_user.id,
        details={"target_course": target.code},
        request=request,
    )
    db.commit()
    db.expire(enr)
    loaded = db.scalar(
        select(Enrollment).options(selectinload(Enrollment.course)).where(Enrollment.id == enr.id)
    )
    assert loaded is not None
    return _serialize_enrollment(loaded)
