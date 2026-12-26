"""Booking & scheduling REST endpoints."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.booking import BookingStatus, NotificationLog
from app.models.user import User, UserRole
from app.schemas.booking import (
    BookingCancelRequest,
    BookingCreate,
    BookingOut,
    BookingReschedule,
    BookingStatusUpdate,
    LessonCompleteRequest,
    NotificationOut,
    PaginatedBookingsOut,
)
from app.services.booking_service import (
    cancel_booking,
    complete_lesson,
    create_booking,
    get_booking_detail,
    list_bookings,
    reschedule_booking,
    update_booking_status,
)

router = APIRouter(prefix="/bookings", tags=["Bookings & Scheduling"])


@router.get("", response_model=PaginatedBookingsOut)
def get_bookings(
    student_id: int | None = Query(default=None),
    instructor_id: int | None = Query(default=None),
    vehicle_id: int | None = Query(default=None),
    status_filter: BookingStatus | None = Query(default=None, alias="status"),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedBookingsOut:
    """List bookings scoped by role (Admin: all, Instructor: own, Student: own)."""
    items, total = list_bookings(
        db,
        actor,
        student_id=student_id,
        instructor_id=instructor_id,
        vehicle_id=vehicle_id,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return PaginatedBookingsOut(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def book_lesson(
    payload: BookingCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Atomically book a driving lesson validating student, instructor, and vehicle (Admin only)."""
    return create_booking(db, payload, actor=actor, request=request)


@router.get("/notifications/me", response_model=list[NotificationOut])
def my_notifications(
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NotificationLog]:
    """Retrieve recent in-app notifications for the current user (or all for Admin)."""
    stmt = select(NotificationLog).order_by(NotificationLog.id.desc()).limit(30)
    if actor.role != UserRole.ADMIN:
        stmt = stmt.where(NotificationLog.recipient_user_id == actor.id)
    return list(db.scalars(stmt).all())


@router.get("/{booking_id}", response_model=BookingOut)
def get_booking(
    booking_id: int,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Get booking details (role-scoped)."""
    return get_booking_detail(db, booking_id, actor=actor)


@router.post("/{booking_id}/reschedule", response_model=BookingOut)
def reschedule(
    booking_id: int,
    payload: BookingReschedule,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Reschedule a booking after validating all resources and cutoff rules."""
    return reschedule_booking(db, booking_id, payload, actor=actor, request=request)


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel(
    booking_id: int,
    payload: BookingCancelRequest,
    request: Request,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Cancel a booking enforcing the configurable 3-hour cutoff for students."""
    return cancel_booking(db, booking_id, payload, actor=actor, request=request)


@router.patch("/{booking_id}/status", response_model=BookingOut)
def patch_status(
    booking_id: int,
    payload: BookingStatusUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Transition booking status (Admin or assigned Instructor)."""
    return update_booking_status(db, booking_id, payload, actor=actor, request=request)


@router.post("/{booking_id}/complete", response_model=BookingOut)
def complete(
    booking_id: int,
    payload: LessonCompleteRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Mark a lesson as completed, record session outcome/notes, and update attendance."""
    return complete_lesson(db, booking_id, payload, actor=actor, request=request)
