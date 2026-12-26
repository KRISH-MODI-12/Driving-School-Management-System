"""Enquiry management and conversion endpoints."""

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.student import EnquiryStatus, Student
from app.models.user import User, UserRole
from app.schemas.student import (
    EnquiryConvertRequest,
    EnquiryCreate,
    EnquiryOut,
    EnquiryUpdate,
    PaginatedEnquiriesOut,
    StudentOut,
)
from app.services.student_service import (
    convert_enquiry_to_student,
    create_enquiry,
    list_enquiries,
    update_enquiry,
)

router = APIRouter(prefix="/enquiries", tags=["Enquiries"])


@router.get("", response_model=PaginatedEnquiriesOut)
def get_enquiries(
    search: str | None = Query(default=None, max_length=100),
    status_filter: EnquiryStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> PaginatedEnquiriesOut:
    """List prospective student enquiries with filtering and pagination."""
    items, total = list_enquiries(
        db, search=search, status_filter=status_filter, page=page, page_size=page_size
    )
    return PaginatedEnquiriesOut(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=EnquiryOut, status_code=status.HTTP_201_CREATED)
def add_enquiry(
    payload: EnquiryCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> EnquiryOut:
    """Register a new prospective learner enquiry."""
    return create_enquiry(db, payload, actor=actor, request=request)


@router.patch("/{enquiry_id}", response_model=EnquiryOut)
def patch_enquiry(
    enquiry_id: int,
    payload: EnquiryUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> EnquiryOut:
    """Update enquiry status, follow-up date, or notes."""
    return update_enquiry(db, enquiry_id, payload, actor=actor, request=request)


@router.post("/{enquiry_id}/convert", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def convert_enquiry(
    enquiry_id: int,
    payload: EnquiryConvertRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Student:
    """Convert an enquiry into a registered student (Admin only)."""
    return convert_enquiry_to_student(db, enquiry_id, payload, actor=actor, request=request)
