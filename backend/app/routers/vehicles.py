"""Vehicle & Fleet Management REST endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.course import VehicleCategory
from app.models.user import User, UserRole
from app.models.vehicle import Vehicle, VehicleDocument, VehicleFuelExpense, VehicleStatus
from app.schemas.vehicle import (
    ExpiringVehicleDocumentOut,
    FleetDashboardOut,
    FuelExpenseCreate,
    FuelExpenseOut,
    MaintenanceCreate,
    MaintenanceOut,
    MaintenanceUpdate,
    PaginatedVehiclesOut,
    VehicleAssignInstructorRequest,
    VehicleAssignmentOut,
    VehicleCreate,
    VehicleDetailOut,
    VehicleDocumentOut,
    VehicleOut,
    VehicleUpdate,
)
from app.services.vehicle_service import (
    add_vehicle_document,
    assign_instructor_to_vehicle,
    create_maintenance_record,
    create_vehicle,
    end_vehicle_assignment,
    get_expiring_documents,
    get_fleet_dashboard,
    get_vehicle_detail,
    get_vehicle_document_for_download,
    list_vehicles,
    record_fuel_expense,
    update_maintenance_record,
    update_vehicle,
)

router = APIRouter(prefix="/vehicles", tags=["Vehicles & Fleet"])


@router.get("/fleet-dashboard", response_model=FleetDashboardOut)
def fleet_dashboard(
    expiring_within_days: int = Query(default=30, ge=1, le=365),
    _actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> FleetDashboardOut:
    """Admin fleet overview dashboard."""
    return get_fleet_dashboard(db, expiring_within_days=expiring_within_days)


@router.get("/documents/expiring", response_model=list[ExpiringVehicleDocumentOut])
def expiring_documents(
    within_days: int = Query(default=30, ge=0, le=365),
    _actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> list[ExpiringVehicleDocumentOut]:
    """List expired and soon-to-expire vehicle compliance documents."""
    return get_expiring_documents(db, within_days=within_days)


@router.get("", response_model=PaginatedVehiclesOut)
def get_vehicles(
    search: str | None = Query(default=None, max_length=100),
    status_filter: VehicleStatus | None = Query(default=None, alias="status"),
    category: VehicleCategory | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> PaginatedVehiclesOut:
    """List vehicles with search, status/category filtering, and pagination."""
    items, total = list_vehicles(
        db,
        search=search,
        status_filter=status_filter,
        category_filter=category,
        page=page,
        page_size=page_size,
    )
    return PaginatedVehiclesOut(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=VehicleOut, status_code=status.HTTP_201_CREATED)
def register_vehicle(
    payload: VehicleCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Vehicle:
    """Register a new training vehicle (Admin only)."""
    return create_vehicle(db, payload, actor=actor, request=request)


@router.get("/{vehicle_id}", response_model=VehicleDetailOut)
def vehicle_detail(
    vehicle_id: int,
    _actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> VehicleDetailOut:
    """Retrieve complete vehicle details, documents, maintenance, assignments, and expenses."""
    return get_vehicle_detail(db, vehicle_id)


@router.patch("/{vehicle_id}", response_model=VehicleOut)
def patch_vehicle(
    vehicle_id: int,
    payload: VehicleUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Vehicle:
    """Update vehicle details or status (Admin only)."""
    return update_vehicle(db, vehicle_id, payload, actor=actor, request=request)


@router.post("/{vehicle_id}/documents", response_model=VehicleDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_vehicle_document(
    vehicle_id: int,
    request: Request,
    doc_type: str = Form(..., min_length=2, max_length=40),
    document_number: str | None = Form(default=None),
    issue_date: date | None = Form(default=None),
    expiry_date: date | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> VehicleDocument:
    """Add a vehicle compliance document with optional protected file upload (Admin only)."""
    return await add_vehicle_document(
        db,
        vehicle_id,
        doc_type=doc_type,
        document_number=document_number,
        issue_date=issue_date,
        expiry_date=expiry_date,
        file=file,
        actor=actor,
        request=request,
    )


@router.get("/{vehicle_id}/documents/{doc_id}/download")
def download_vehicle_document(
    vehicle_id: int,
    doc_id: int,
    _actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Download a protected vehicle document file."""
    doc, path = get_vehicle_document_for_download(db, vehicle_id, doc_id)
    return FileResponse(
        path=path,
        media_type=doc.content_type or "application/octet-stream",
        filename=doc.original_filename or "document",
    )


@router.post("/{vehicle_id}/maintenance", response_model=MaintenanceOut, status_code=status.HTTP_201_CREATED)
def add_maintenance(
    vehicle_id: int,
    payload: MaintenanceCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MaintenanceOut:
    """Record vehicle service, repair, or damage report (Admin only)."""
    return create_maintenance_record(db, vehicle_id, payload, actor=actor, request=request)


@router.patch("/maintenance/{maintenance_id}", response_model=MaintenanceOut)
def patch_maintenance(
    maintenance_id: int,
    payload: MaintenanceUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MaintenanceOut:
    """Update maintenance status or details (Admin only)."""
    return update_maintenance_record(db, maintenance_id, payload, actor=actor, request=request)


@router.post("/{vehicle_id}/assignments", response_model=VehicleAssignmentOut, status_code=status.HTTP_201_CREATED)
def assign_vehicle_instructor(
    vehicle_id: int,
    payload: VehicleAssignInstructorRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> VehicleAssignmentOut:
    """Assign a vehicle to a qualified instructor with overlap prevention (Admin only)."""
    return assign_instructor_to_vehicle(db, vehicle_id, payload, actor=actor, request=request)


@router.patch("/assignments/{assignment_id}/end", response_model=VehicleAssignmentOut)
def end_assignment(
    assignment_id: int,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> VehicleAssignmentOut:
    """End an active vehicle assignment while preserving history (Admin only)."""
    return end_vehicle_assignment(db, assignment_id, actor=actor, request=request)


@router.post("/{vehicle_id}/fuel", response_model=FuelExpenseOut, status_code=status.HTTP_201_CREATED)
def add_fuel_expense(
    vehicle_id: int,
    payload: FuelExpenseCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> VehicleFuelExpense:
    """Record a fuel purchase and odometer reading (Admin only)."""
    return record_fuel_expense(db, vehicle_id, payload, actor=actor, request=request)
