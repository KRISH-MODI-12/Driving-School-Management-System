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


@router.get("/incidents")
def list_vehicle_incidents(
    vehicle_id: int | None = Query(default=None, ge=1),
    _actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> list[dict]:
    """List vehicle breakdown and incident reports."""
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from app.models.vehicle import VehicleIncident

    stmt = select(VehicleIncident).options(selectinload(VehicleIncident.vehicle)).order_by(VehicleIncident.id.desc())
    if vehicle_id is not None:
        stmt = stmt.where(VehicleIncident.vehicle_id == vehicle_id)
    rows = list(db.scalars(stmt.limit(100)).all())
    return [
        {
            "id": r.id,
            "vehicle_id": r.vehicle_id,
            "vehicle_reg": r.vehicle.registration_number if r.vehicle else "",
            "vehicle_name": f"{r.vehicle.brand} {r.vehicle.model}" if r.vehicle else "",
            "incident_date": r.incident_date.isoformat(),
            "severity": r.severity.value,
            "status": r.status.value,
            "description": r.description,
            "repair_cost_inr": r.repair_cost_inr,
            "resolution_notes": r.resolution_notes,
            "has_photo": bool(r.photo_stored_name),
            "photo_filename": r.photo_filename,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/{vehicle_id}/incidents", status_code=status.HTTP_201_CREATED)
async def report_vehicle_incident(
    vehicle_id: int,
    request: Request,
    incident_date: date = Form(...),
    severity: str = Form("medium"),
    description: str = Form(..., min_length=5, max_length=2000),
    mark_unavailable: bool = Form(True),
    photo: UploadFile | None = File(None),
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> dict:
    """Report a vehicle breakdown/incident, optionally attach photo, and mark vehicle unavailable."""
    from fastapi import HTTPException
    from sqlalchemy import select
    from app.core.audit import record_audit
    from app.models.booking import NotificationLog
    from app.models.vehicle import IncidentSeverity, IncidentStatus, VehicleIncident
    from app.services.upload_service import save_validated_document

    veh = db.get(Vehicle, vehicle_id)
    if veh is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
    if severity not in ("low", "medium", "high"):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid severity.")

    saved_photo = None
    if photo is not None and photo.filename:
        saved_photo = await save_validated_document(photo, subdir="incidents")

    inc = VehicleIncident(
        vehicle_id=veh.id,
        incident_date=incident_date,
        severity=IncidentSeverity(severity),
        status=IncidentStatus.REPORTED,
        description=description.strip(),
        photo_filename=saved_photo.original_filename if saved_photo else None,
        photo_stored_name=saved_photo.stored_rel if saved_photo else None,
        photo_content_type=saved_photo.content_type if saved_photo else None,
        reported_by_user_id=actor.id,
    )
    db.add(inc)
    if mark_unavailable or severity in ("medium", "high"):
        veh.status = VehicleStatus.UNAVAILABLE

    admin_u = db.scalar(select(User).where(User.role == UserRole.ADMIN, User.is_active.is_(True)).order_by(User.id.asc()))
    if admin_u is not None:
        db.add(
            NotificationLog(
                recipient_user_id=admin_u.id,
                recipient_email=admin_u.email,
                event_type="vehicle_breakdown_reported",
                channel="in_app",
                subject=f"Vehicle Breakdown: {veh.registration_number}",
                message=f"[{severity.upper()}] {description.strip()}",
                status="sent",
            )
        )
    db.flush()
    record_audit(
        db,
        action="vehicle.incident_reported",
        resource_type="vehicle_incident",
        resource_id=str(inc.id),
        actor_user_id=actor.id,
        request=request,
        details={"vehicle_id": veh.id, "severity": severity},
    )
    db.commit()
    db.refresh(inc)
    return {
        "id": inc.id,
        "vehicle_id": inc.vehicle_id,
        "vehicle_reg": veh.registration_number,
        "incident_date": inc.incident_date.isoformat(),
        "severity": inc.severity.value,
        "status": inc.status.value,
        "description": inc.description,
        "repair_cost_inr": inc.repair_cost_inr,
        "has_photo": bool(inc.photo_stored_name),
    }


@router.patch("/incidents/{incident_id}")
def update_vehicle_incident(
    incident_id: int,
    request: Request,
    payload: dict,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Update incident status, repair cost, and optionally restore vehicle availability (Admin only)."""
    from fastapi import HTTPException
    from app.core.audit import record_audit
    from app.models.vehicle import (
        IncidentStatus,
        MaintenanceStatus,
        MaintenanceType,
        VehicleIncident,
        VehicleMaintenance,
    )

    inc = db.get(VehicleIncident, incident_id)
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    if "status" in payload and payload["status"] in ("reported", "under_inspection", "repairing", "resolved"):
        inc.status = IncidentStatus(payload["status"])
    if "repair_cost_inr" in payload and isinstance(payload["repair_cost_inr"], int) and payload["repair_cost_inr"] >= 0:
        inc.repair_cost_inr = payload["repair_cost_inr"]
    if "resolution_notes" in payload and isinstance(payload["resolution_notes"], str):
        inc.resolution_notes = payload["resolution_notes"].strip()

    veh = db.get(Vehicle, inc.vehicle_id)
    if inc.status == IncidentStatus.RESOLVED and veh is not None:
        if payload.get("restore_active", True):
            veh.status = VehicleStatus.ACTIVE
        if inc.repair_cost_inr > 0:
            db.add(
                VehicleMaintenance(
                    vehicle_id=veh.id,
                    maintenance_type=MaintenanceType.REPAIR,
                    status=MaintenanceStatus.COMPLETED,
                    service_date=date.today(),
                    odometer_km=veh.odometer_km,
                    description=f"Incident #{inc.id} repair: {inc.description[:120]}",
                    cost_inr=inc.repair_cost_inr,
                    reported_by_user_id=actor.id,
                )
            )

    record_audit(
        db,
        action="vehicle.incident_updated",
        resource_type="vehicle_incident",
        resource_id=str(inc.id),
        actor_user_id=actor.id,
        request=request,
        details={"status": inc.status.value, "repair_cost_inr": inc.repair_cost_inr},
    )
    db.commit()
    return {
        "id": inc.id,
        "status": inc.status.value,
        "repair_cost_inr": inc.repair_cost_inr,
        "resolution_notes": inc.resolution_notes,
        "vehicle_status": veh.status.value if veh else None,
    }


@router.get("/incidents/{incident_id}/photo")
def download_incident_photo(
    incident_id: int,
    _actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Download protected breakdown photo."""
    from pathlib import Path
    from fastapi import HTTPException
    from app.core.config import get_settings
    from app.models.vehicle import VehicleIncident

    inc = db.get(VehicleIncident, incident_id)
    if inc is None or not inc.photo_stored_name:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident photo not found.")
    upload_root = Path(get_settings().UPLOAD_DIR).resolve()
    target = (upload_root / inc.photo_stored_name).resolve()
    if not target.is_relative_to(upload_root) or not target.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo file not found.")
    return FileResponse(path=target, media_type=inc.photo_content_type or "image/jpeg", filename=inc.photo_filename)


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
