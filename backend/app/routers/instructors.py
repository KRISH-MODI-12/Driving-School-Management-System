"""Instructor management endpoints: profiles, availability, attendance, assignments, and salaries."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.instructor import (
    EmploymentStatus,
    Instructor,
    InstructorAttendance,
    InstructorAvailability,
    InstructorLeave,
)
from app.models.user import User, UserRole
from app.schemas.instructor import (
    AssignStudentRequest,
    AssignmentOut,
    AttendanceMarkRequest,
    AttendanceOut,
    AvailabilitySlotIn,
    AvailabilitySlotOut,
    InstructorCreate,
    InstructorOut,
    InstructorSelfUpdate,
    InstructorUpdate,
    LeaveCreate,
    LeaveOut,
    LeaveReview,
    MonthlyAttendanceSummaryOut,
    MonthlyPayoutReportOut,
    PaginatedInstructorsOut,
    SalaryCreateRequest,
    SalaryOut,
    SalaryPayRequest,
)
from app.services.instructor_service import (
    assign_student_to_instructor,
    check_in_attendance,
    check_out_attendance,
    create_instructor,
    create_salary_record,
    get_availability,
    get_instructor,
    get_monthly_attendance,
    get_monthly_payout_report,
    list_assigned_students,
    list_instructor_salaries,
    list_instructors,
    list_leaves,
    mark_attendance_admin,
    mark_salary_paid,
    request_leave,
    review_leave,
    update_instructor_admin,
    update_instructor_self,
    upsert_availability,
)

router = APIRouter(prefix="/instructors", tags=["Instructors"])


@router.get("", response_model=PaginatedInstructorsOut)
def get_instructors(
    search: str | None = Query(default=None, max_length=100),
    status_filter: EmploymentStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> PaginatedInstructorsOut:
    """List instructors with search, employment status filtering, and pagination (Admin only)."""
    items, total = list_instructors(
        db, search=search, status_filter=status_filter, page=page, page_size=page_size
    )
    return PaginatedInstructorsOut(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=InstructorOut, status_code=status.HTTP_201_CREATED)
def register_instructor(
    payload: InstructorCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InstructorOut:
    """Create a new instructor profile (Admin only)."""
    return create_instructor(db, payload, actor=actor, request=request)


@router.get("/me", response_model=InstructorOut)
def get_my_instructor_profile(
    current_user: User = Depends(require_roles(UserRole.INSTRUCTOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Instructor:
    """Retrieve the authenticated instructor's own linked profile."""
    instructor = db.scalar(select(Instructor).where(Instructor.user_id == current_user.id))
    if instructor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No instructor profile is linked to this account.",
        )
    return instructor


@router.get("/reports/payouts", response_model=MonthlyPayoutReportOut)
def monthly_payout_report(
    month: str = Query(default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m"), pattern=r"^\d{4}-\d{2}$"),
    _actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MonthlyPayoutReportOut:
    """Monthly instructor payout report (Admin only)."""
    return get_monthly_payout_report(db, month)


@router.patch("/leaves/{leave_id}/review", response_model=LeaveOut)
def review_leave_request(
    leave_id: int,
    payload: LeaveReview,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InstructorLeave:
    """Approve or reject an instructor leave request (Admin only)."""
    return review_leave(db, leave_id, payload, actor=actor, request=request)


@router.patch("/salaries/{salary_id}/pay", response_model=SalaryOut)
def pay_salary(
    salary_id: int,
    payload: SalaryPayRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> SalaryOut:
    """Mark an instructor salary record as paid (Admin only)."""
    return mark_salary_paid(db, salary_id, payload, actor=actor, request=request)


@router.get("/{instructor_id}", response_model=InstructorOut)
def get_instructor_detail(
    instructor_id: int,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> InstructorOut:
    """Get instructor profile (Admin or owning Instructor)."""
    return get_instructor(db, instructor_id, actor=actor, include_vehicle=True)


@router.patch("/{instructor_id}", response_model=InstructorOut)
def patch_instructor(
    instructor_id: int,
    payload: InstructorUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InstructorOut:
    """Update or deactivate an instructor profile (Admin only)."""
    return update_instructor_admin(db, instructor_id, payload, actor=actor, request=request)


@router.patch("/{instructor_id}/self", response_model=InstructorOut)
def patch_instructor_self(
    instructor_id: int,
    payload: InstructorSelfUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.INSTRUCTOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Instructor:
    """Allow an instructor to update permitted personal fields only."""
    return update_instructor_self(db, instructor_id, payload, actor=actor, request=request)


@router.get("/{instructor_id}/availability", response_model=list[AvailabilitySlotOut])
def get_instructor_availability(
    instructor_id: int,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> list[InstructorAvailability]:
    """Get weekly working schedule and break times."""
    return get_availability(db, instructor_id, actor=actor)


@router.put("/{instructor_id}/availability", response_model=list[AvailabilitySlotOut])
def update_instructor_availability(
    instructor_id: int,
    slots: list[AvailabilitySlotIn],
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> list[InstructorAvailability]:
    """Update weekly working hours, break times, and holidays."""
    return upsert_availability(db, instructor_id, slots, actor=actor, request=request)


@router.get("/{instructor_id}/leaves", response_model=list[LeaveOut])
def get_instructor_leaves(
    instructor_id: int,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> list[InstructorLeave]:
    """List leave requests for an instructor."""
    return list_leaves(db, instructor_id, actor=actor)


@router.post("/{instructor_id}/leaves", response_model=LeaveOut, status_code=status.HTTP_201_CREATED)
def create_leave_request(
    instructor_id: int,
    payload: LeaveCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> InstructorLeave:
    """Submit a leave request."""
    return request_leave(db, instructor_id, payload, actor=actor, request=request)


@router.post("/{instructor_id}/attendance/check-in", response_model=AttendanceOut)
def instructor_check_in(
    instructor_id: int,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> InstructorAttendance:
    """Record daily check-in timestamp."""
    return check_in_attendance(db, instructor_id, actor=actor, request=request)


@router.post("/{instructor_id}/attendance/check-out", response_model=AttendanceOut)
def instructor_check_out(
    instructor_id: int,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> InstructorAttendance:
    """Record daily check-out timestamp."""
    return check_out_attendance(db, instructor_id, actor=actor, request=request)


@router.post("/{instructor_id}/attendance", response_model=AttendanceOut)
def admin_mark_attendance(
    instructor_id: int,
    payload: AttendanceMarkRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InstructorAttendance:
    """Mark or correct instructor attendance for a date (Admin only)."""
    return mark_attendance_admin(db, instructor_id, payload, actor=actor, request=request)


@router.get("/{instructor_id}/attendance", response_model=MonthlyAttendanceSummaryOut)
def get_instructor_attendance(
    instructor_id: int,
    month: str = Query(default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m"), pattern=r"^\d{4}-\d{2}$"),
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> MonthlyAttendanceSummaryOut:
    """Monthly attendance history and summary counts."""
    return get_monthly_attendance(db, instructor_id, month=month, actor=actor)


@router.post("/{instructor_id}/assign-student", response_model=AssignmentOut, status_code=status.HTTP_201_CREATED)
def assign_student(
    instructor_id: int,
    payload: AssignStudentRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    """Assign or reassign a student to an instructor with vehicle-category validation (Admin only)."""
    return assign_student_to_instructor(db, instructor_id, payload, actor=actor, request=request)


@router.get("/{instructor_id}/students", response_model=list[AssignmentOut])
def get_assigned_students(
    instructor_id: int,
    active_only: bool = Query(default=True),
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> list[AssignmentOut]:
    """List students assigned to an instructor."""
    return list_assigned_students(db, instructor_id, actor=actor, active_only=active_only)


@router.post("/{instructor_id}/salaries", response_model=SalaryOut, status_code=status.HTTP_201_CREATED)
def create_salary(
    instructor_id: int,
    payload: SalaryCreateRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> SalaryOut:
    """Create a monthly salary record for an instructor (Admin only)."""
    return create_salary_record(db, instructor_id, payload, actor=actor, request=request)


@router.get("/{instructor_id}/salaries", response_model=list[SalaryOut])
def get_salaries(
    instructor_id: int,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> list[SalaryOut]:
    """View salary history for an instructor (Admin or owning Instructor)."""
    return list_instructor_salaries(db, instructor_id, actor=actor)
