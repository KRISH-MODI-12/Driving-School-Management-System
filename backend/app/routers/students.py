"""Student management endpoints: profiles, enrollments, documents, and QR IDs."""

from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.student import Student, StudentDocument, StudentStatus
from app.models.user import User, UserRole
from app.schemas.student import (
    DocumentOut,
    DocumentVerifyRequest,
    EnrollmentCreate,
    EnrollmentOut,
    EnrollmentUpdate,
    PaginatedStudentsOut,
    QRVerifyOut,
    StudentCreate,
    StudentOut,
    StudentProfileOut,
    StudentSelfUpdate,
    StudentUpdate,
)
from app.services.student_service import (
    create_student,
    enroll_student,
    generate_student_qr_svg,
    get_student_document_for_download,
    get_student_profile,
    list_students,
    update_enrollment,
    update_student,
    upload_student_document,
    verify_student_document,
    verify_student_qr_token,
)

router = APIRouter(prefix="/students", tags=["Students"])


@router.get("", response_model=PaginatedStudentsOut)
def get_students(
    search: str | None = Query(default=None, max_length=100),
    status_filter: StudentStatus | None = Query(default=None, alias="status"),
    course_id: int | None = Query(default=None, ge=1),
    instructor_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> PaginatedStudentsOut:
    """List students with search, course/instructor/status filtering, and pagination."""
    items, total = list_students(
        db,
        actor=actor,
        search=search,
        status_filter=status_filter,
        course_id=course_id,
        instructor_id=instructor_id,
        page=page,
        page_size=page_size,
    )
    return PaginatedStudentsOut(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def register_new_student(
    payload: StudentCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Student:
    """Register a new student profile (Admin only)."""
    return create_student(db, payload, actor=actor, request=request)


@router.get("/me", response_model=StudentProfileOut)
def get_my_student_profile(
    current_user: User = Depends(require_roles(UserRole.STUDENT, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> StudentProfileOut:
    """Return the logged-in student's linked profile."""
    student = db.scalar(select(Student).where(Student.user_id == current_user.id))
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No student profile is linked to this account yet.",
        )
    return get_student_profile(db, student.id, actor=current_user)


@router.patch("/me", response_model=StudentOut)
def update_my_student_profile(
    payload: StudentSelfUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.STUDENT, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Student:
    """Allow a student to update only permitted personal/emergency contact fields."""
    student = db.scalar(select(Student).where(Student.user_id == current_user.id))
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No student profile is linked to this account yet.",
        )
    update_payload = StudentUpdate(**payload.model_dump(exclude_unset=True))
    return update_student(db, student.id, update_payload, actor=current_user, request=request)


@router.get("/documents/queue")
def list_document_queue(
    status_filter: str | None = Query(default=None, alias="status"),
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> list[dict]:
    """List student documents for verification (Admin: all; Instructor: assigned students only)."""
    from sqlalchemy.orm import selectinload
    from app.models.student import DocumentStatus
    from app.services.student_service import _instructor_assigned_student_ids

    stmt = (
        select(StudentDocument)
        .options(selectinload(StudentDocument.student))
        .order_by(StudentDocument.id.desc())
    )
    if actor.role == UserRole.INSTRUCTOR:
        assigned_ids = _instructor_assigned_student_ids(db, actor)
        if not assigned_ids:
            return []
        stmt = stmt.where(StudentDocument.student_id.in_(assigned_ids))
    if status_filter in ("pending", "verified", "rejected"):
        stmt = stmt.where(StudentDocument.status == DocumentStatus(status_filter))

    docs = list(db.scalars(stmt.limit(100)).all())
    return [
        {
            "id": d.id,
            "student_id": d.student_id,
            "student_code": d.student.student_code if d.student else "",
            "student_name": d.student.full_name if d.student else "",
            "doc_type": d.doc_type,
            "original_filename": d.original_filename,
            "content_type": d.content_type,
            "file_size_bytes": d.file_size_bytes,
            "expiry_date": d.expiry_date.isoformat() if d.expiry_date else None,
            "status": d.status.value,
            "rejection_reason": d.rejection_reason,
            "created_at": d.created_at.isoformat(),
        }
        for d in docs
    ]


@router.get("/me/documents", response_model=list[DocumentOut])
def list_my_documents(
    current_user: User = Depends(require_roles(UserRole.STUDENT, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[StudentDocument]:
    """Return the logged-in student's uploaded documents."""
    student = db.scalar(select(Student).where(Student.user_id == current_user.id))
    if student is None:
        return []
    return list(
        db.scalars(
            select(StudentDocument)
            .where(StudentDocument.student_id == student.id)
            .order_by(StudentDocument.id.desc())
        ).all()
    )


@router.get("/verify-qr/{qr_token}", response_model=QRVerifyOut)
def verify_qr(
    qr_token: str,
    _actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> QRVerifyOut:
    """Resolve an opaque QR student ID token without exposing private PII in the QR payload."""
    return verify_student_qr_token(db, qr_token)


@router.get("/{student_id}", response_model=StudentProfileOut)
def get_profile(
    student_id: int,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProfileOut:
    """Retrieve full student profile, enrollments, documents, and summaries."""
    return get_student_profile(db, student_id, actor=actor)


@router.patch("/{student_id}", response_model=StudentOut)
def patch_student(
    student_id: int,
    payload: StudentUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Student:
    """Update student profile details or status (Admin only)."""
    return update_student(db, student_id, payload, actor=actor, request=request)


@router.post("/{student_id}/enrollments", response_model=EnrollmentOut, status_code=status.HTTP_201_CREATED)
def add_enrollment(
    student_id: int,
    payload: EnrollmentCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> EnrollmentOut:
    """Enroll a student into a driving course (Admin only)."""
    return enroll_student(db, student_id, payload, actor=actor, request=request)


@router.patch("/enrollments/{enrollment_id}", response_model=EnrollmentOut)
def patch_enrollment(
    enrollment_id: int,
    payload: EnrollmentUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> EnrollmentOut:
    """Update enrollment status or extra lessons (Admin only)."""
    return update_enrollment(db, enrollment_id, payload, actor=actor, request=request)


@router.post("/{student_id}/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    student_id: int,
    request: Request,
    doc_type: str = Form(..., min_length=2, max_length=50),
    expiry_date: date | None = Form(default=None),
    file: UploadFile = File(...),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentDocument:
    """Upload a protected student document (Admin or owning Student)."""
    if actor.role == UserRole.INSTRUCTOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Instructors cannot upload student documents.",
        )
    return await upload_student_document(
        db, student_id, doc_type=doc_type, file=file, expiry_date=expiry_date, actor=actor, request=request
    )


@router.get("/{student_id}/documents/{doc_id}/download")
def download_document(
    student_id: int,
    doc_id: int,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Download a protected student document."""
    doc, path = get_student_document_for_download(db, student_id, doc_id, actor=actor)
    return FileResponse(
        path=path,
        media_type=doc.content_type,
        filename=doc.original_filename,
    )


@router.patch("/{student_id}/documents/{doc_id}/verify", response_model=DocumentOut)
def verify_document(
    student_id: int,
    doc_id: int,
    payload: DocumentVerifyRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> StudentDocument:
    """Verify or reject a student document (Admin only)."""
    return verify_student_document(db, student_id, doc_id, payload, actor=actor, request=request)


@router.get("/{student_id}/qr")
def get_student_qr(
    student_id: int,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Return an SVG QR code encoding only the opaque student QR token."""
    svg_bytes = generate_student_qr_svg(db, student_id, actor=actor)
    return Response(content=svg_bytes, media_type="image/svg+xml")
