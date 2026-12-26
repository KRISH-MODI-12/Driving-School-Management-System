"""Business services for Phase 4 Vehicle & Fleet Management."""

import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit
from app.services.upload_service import (
    cleanup_upload_file,
    resolve_safe_upload_path,
    save_validated_document,
)
from app.models.course import VehicleCategory
from app.models.instructor import EmploymentStatus, Instructor
from app.models.student import DocumentStatus
from app.models.user import User
from app.models.vehicle import (
    MaintenanceStatus,
    Vehicle,
    VehicleDocument,
    VehicleFuelExpense,
    VehicleInstructorAssignment,
    VehicleMaintenance,
    VehicleStatus,
)
from app.schemas.vehicle import (
    ExpiringVehicleDocumentOut,
    FleetDashboardOut,
    FuelExpenseCreate,
    MaintenanceCreate,
    MaintenanceOut,
    MaintenanceUpdate,
    VehicleAssignInstructorRequest,
    VehicleAssignmentOut,
    VehicleCreate,
    VehicleDetailOut,
    VehicleExpenseSummaryOut,
    VehicleUpdate,
)
from app.services.student_service import ALLOWED_DOC_MIME_TYPES, MAX_DOC_SIZE_BYTES


def _generate_vehicle_code(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"VEH-{year}-"
    count = (
        db.scalar(select(func.count(Vehicle.id)).where(Vehicle.vehicle_code.like(f"{prefix}%")))
        or 0
    )
    seq = count + 1
    while True:
        candidate = f"{prefix}{seq:04d}"
        if db.scalar(select(Vehicle.id).where(Vehicle.vehicle_code == candidate)) is None:
            return candidate
        seq += 1


def _normalize_reg(reg: str) -> str:
    return "".join(reg.upper().split())


def _serialize_maintenance(m: VehicleMaintenance) -> MaintenanceOut:
    return MaintenanceOut(
        id=m.id,
        vehicle_id=m.vehicle_id,
        vehicle_code=m.vehicle.vehicle_code if m.vehicle else None,
        registration_number=m.vehicle.registration_number if m.vehicle else None,
        maintenance_type=m.maintenance_type,
        status=m.status,
        service_date=m.service_date,
        odometer_km=m.odometer_km,
        description=m.description,
        workshop=m.workshop,
        cost_inr=m.cost_inr,
        next_service_due_date=m.next_service_due_date,
        next_service_due_km=m.next_service_due_km,
        created_at=m.created_at,
    )


def _serialize_assignment(a: VehicleInstructorAssignment) -> VehicleAssignmentOut:
    return VehicleAssignmentOut(
        id=a.id,
        vehicle_id=a.vehicle_id,
        vehicle_code=a.vehicle.vehicle_code if a.vehicle else None,
        registration_number=a.vehicle.registration_number if a.vehicle else None,
        instructor_id=a.instructor_id,
        instructor_name=a.instructor.full_name if a.instructor else None,
        instructor_code=a.instructor.instructor_code if a.instructor else None,
        assigned_from=a.assigned_from,
        assigned_until=a.assigned_until,
        is_active=a.is_active,
        notes=a.notes,
        created_at=a.created_at,
    )


def _compute_expense_summary(db: Session, vehicle_id: int) -> VehicleExpenseSummaryOut:
    fuel_totals = db.execute(
        select(
            func.coalesce(func.sum(VehicleFuelExpense.quantity_liters), 0.0),
            func.coalesce(func.sum(VehicleFuelExpense.amount_inr), 0),
        ).where(VehicleFuelExpense.vehicle_id == vehicle_id)
    ).one()
    maint_total = (
        db.scalar(
            select(func.coalesce(func.sum(VehicleMaintenance.cost_inr), 0)).where(
                VehicleMaintenance.vehicle_id == vehicle_id,
                VehicleMaintenance.status != MaintenanceStatus.CANCELLED,
            )
        )
        or 0
    )
    liters = round(float(fuel_totals[0] or 0.0), 2)
    fuel_inr = int(fuel_totals[1] or 0)
    maint_inr = int(maint_total)
    return VehicleExpenseSummaryOut(
        vehicle_id=vehicle_id,
        total_fuel_liters=liters,
        total_fuel_inr=fuel_inr,
        total_maintenance_inr=maint_inr,
        total_expense_inr=fuel_inr + maint_inr,
    )


def create_vehicle(
    db: Session, payload: VehicleCreate, actor: User, request: Request | None = None
) -> Vehicle:
    reg_norm = _normalize_reg(payload.registration_number)
    dup = db.scalar(select(Vehicle).where(Vehicle.registration_number == reg_norm))
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A vehicle with this registration number already exists.",
        )

    vehicle = Vehicle(
        vehicle_code=_generate_vehicle_code(db),
        registration_number=reg_norm,
        brand=payload.brand.strip(),
        model=payload.model.strip(),
        manufacturing_year=payload.manufacturing_year,
        category=payload.category,
        transmission_type=payload.transmission_type,
        fuel_type=payload.fuel_type,
        seating_capacity=payload.seating_capacity,
        is_dual_control=payload.is_dual_control,
        odometer_km=payload.odometer_km,
        status=VehicleStatus.ACTIVE,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(vehicle)
    db.flush()
    record_audit(
        db,
        action="vehicle.created",
        resource_type="vehicle",
        actor_user_id=actor.id,
        resource_id=str(vehicle.id),
        request=request,
        details={"vehicle_code": vehicle.vehicle_code, "registration_number": reg_norm},
    )
    db.commit()
    db.refresh(vehicle)
    return vehicle


def list_vehicles(
    db: Session,
    *,
    search: str | None = None,
    status_filter: VehicleStatus | None = None,
    category_filter: VehicleCategory | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Vehicle], int]:
    stmt = select(Vehicle)
    count_stmt = select(func.count(Vehicle.id))

    if search:
        pattern = f"%{search.strip()}%"
        cond = or_(
            Vehicle.registration_number.ilike(pattern),
            Vehicle.vehicle_code.ilike(pattern),
            Vehicle.brand.ilike(pattern),
            Vehicle.model.ilike(pattern),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if status_filter is not None:
        stmt = stmt.where(Vehicle.status == status_filter)
        count_stmt = count_stmt.where(Vehicle.status == status_filter)

    if category_filter is not None:
        stmt = stmt.where(Vehicle.category == category_filter)
        count_stmt = count_stmt.where(Vehicle.category == category_filter)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(Vehicle.id.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
    )
    return items, total


def get_vehicle_detail(db: Session, vehicle_id: int) -> VehicleDetailOut:
    vehicle = db.scalar(
        select(Vehicle)
        .options(
            selectinload(Vehicle.documents),
            selectinload(Vehicle.maintenance_records).selectinload(VehicleMaintenance.vehicle),
            selectinload(Vehicle.assignments).selectinload(VehicleInstructorAssignment.instructor),
            selectinload(Vehicle.assignments).selectinload(VehicleInstructorAssignment.vehicle),
            selectinload(Vehicle.fuel_expenses),
        )
        .where(Vehicle.id == vehicle_id)
    )
    if vehicle is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")

    return VehicleDetailOut(
        vehicle=vehicle,
        documents=sorted(vehicle.documents, key=lambda d: d.id, reverse=True),
        maintenance_records=[
            _serialize_maintenance(m)
            for m in sorted(vehicle.maintenance_records, key=lambda x: x.service_date, reverse=True)
        ],
        assignments=[
            _serialize_assignment(a)
            for a in sorted(vehicle.assignments, key=lambda x: x.assigned_from, reverse=True)
        ],
        fuel_expenses=sorted(vehicle.fuel_expenses, key=lambda f: f.expense_date, reverse=True),
        expense_summary=_compute_expense_summary(db, vehicle.id),
    )


def update_vehicle(
    db: Session,
    vehicle_id: int,
    payload: VehicleUpdate,
    actor: User,
    request: Request | None = None,
) -> Vehicle:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, val in updates.items():
        setattr(vehicle, field, val.strip() if isinstance(val, str) else val)

    record_audit(
        db,
        action="vehicle.updated",
        resource_type="vehicle",
        actor_user_id=actor.id,
        resource_id=str(vehicle.id),
        request=request,
        details={"updated_fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(vehicle)
    return vehicle


async def add_vehicle_document(
    db: Session,
    vehicle_id: int,
    *,
    doc_type: str,
    document_number: str | None,
    issue_date: date | None,
    expiry_date: date | None,
    file: UploadFile | None,
    actor: User,
    request: Request | None = None,
) -> VehicleDocument:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")

    if issue_date and expiry_date and expiry_date < issue_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document expiry_date cannot be earlier than issue_date.",
        )

    orig_name = None
    stored_rel = None
    content_type = None
    size_bytes = None

    saved_target: Path | None = None

    if file is not None and file.filename:
        saved = await save_validated_document(file, subdir=f"vehicle_{vehicle.id}")
        saved_target = saved.target_path
        orig_name = saved.original_filename
        stored_rel = saved.stored_rel
        content_type = saved.content_type
        size_bytes = saved.size_bytes

    doc = VehicleDocument(
        vehicle_id=vehicle.id,
        doc_type=doc_type.strip().lower()[:40],
        document_number=document_number.strip()[:80] if document_number else None,
        issue_date=issue_date,
        expiry_date=expiry_date,
        original_filename=orig_name,
        stored_filename=stored_rel,
        content_type=content_type,
        file_size_bytes=size_bytes,
        status=DocumentStatus.VERIFIED,
        uploaded_by_user_id=actor.id,
    )
    try:
        db.add(doc)
        db.flush()
        record_audit(
            db,
            action="vehicle.document_added",
            resource_type="vehicle_document",
            actor_user_id=actor.id,
            resource_id=str(doc.id),
            request=request,
            details={"vehicle_id": vehicle.id, "doc_type": doc.doc_type},
        )
        db.commit()
    except Exception:
        db.rollback()
        cleanup_upload_file(saved_target)
        raise
    db.refresh(doc)
    return doc


def get_vehicle_document_for_download(
    db: Session, vehicle_id: int, doc_id: int
) -> tuple[VehicleDocument, Path]:
    doc = db.scalar(
        select(VehicleDocument).where(
            VehicleDocument.id == doc_id, VehicleDocument.vehicle_id == vehicle_id
        )
    )
    if doc is None or not doc.stored_filename:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document file not found.")

    return doc, resolve_safe_upload_path(doc.stored_filename)


def get_expiring_documents(db: Session, within_days: int = 30) -> list[ExpiringVehicleDocumentOut]:
    today = datetime.now(timezone.utc).date()
    cutoff = today + timedelta(days=within_days)
    rows = list(
        db.scalars(
            select(VehicleDocument)
            .options(selectinload(VehicleDocument.vehicle))
            .where(VehicleDocument.expiry_date.is_not(None), VehicleDocument.expiry_date <= cutoff)
            .order_by(VehicleDocument.expiry_date.asc())
        ).all()
    )
    return [
        ExpiringVehicleDocumentOut(
            id=d.id,
            vehicle_id=d.vehicle_id,
            vehicle_code=d.vehicle.vehicle_code,
            registration_number=d.vehicle.registration_number,
            doc_type=d.doc_type,
            document_number=d.document_number,
            expiry_date=d.expiry_date,
            days_remaining=(d.expiry_date - today).days,
            is_expired=d.expiry_date < today,
        )
        for d in rows
        if d.expiry_date is not None and d.vehicle is not None
    ]


def create_maintenance_record(
    db: Session,
    vehicle_id: int,
    payload: MaintenanceCreate,
    actor: User,
    request: Request | None = None,
) -> MaintenanceOut:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")

    if payload.odometer_km > vehicle.odometer_km:
        vehicle.odometer_km = payload.odometer_km

    if payload.status == MaintenanceStatus.IN_PROGRESS:
        vehicle.status = VehicleStatus.MAINTENANCE

    rec = VehicleMaintenance(
        vehicle_id=vehicle.id,
        maintenance_type=payload.maintenance_type,
        status=payload.status,
        service_date=payload.service_date,
        odometer_km=payload.odometer_km,
        description=payload.description.strip(),
        workshop=payload.workshop.strip() if payload.workshop else None,
        cost_inr=payload.cost_inr,
        next_service_due_date=payload.next_service_due_date,
        next_service_due_km=payload.next_service_due_km,
        reported_by_user_id=actor.id,
    )
    db.add(rec)
    db.flush()
    record_audit(
        db,
        action="vehicle.maintenance_recorded",
        resource_type="vehicle_maintenance",
        actor_user_id=actor.id,
        resource_id=str(rec.id),
        request=request,
        details={"vehicle_id": vehicle.id, "status": rec.status.value},
    )
    db.commit()
    db.refresh(rec)
    rec.vehicle = vehicle
    return _serialize_maintenance(rec)


def update_maintenance_record(
    db: Session,
    maintenance_id: int,
    payload: MaintenanceUpdate,
    actor: User,
    request: Request | None = None,
) -> MaintenanceOut:
    rec = db.scalar(
        select(VehicleMaintenance)
        .options(selectinload(VehicleMaintenance.vehicle))
        .where(VehicleMaintenance.id == maintenance_id)
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maintenance record not found.")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(rec, k, v.strip() if isinstance(v, str) else v)

    vehicle = rec.vehicle
    if rec.status == MaintenanceStatus.IN_PROGRESS:
        vehicle.status = VehicleStatus.MAINTENANCE
    elif rec.status in (MaintenanceStatus.COMPLETED, MaintenanceStatus.CANCELLED):
        other_active = db.scalar(
            select(VehicleMaintenance.id).where(
                VehicleMaintenance.vehicle_id == vehicle.id,
                VehicleMaintenance.id != rec.id,
                VehicleMaintenance.status == MaintenanceStatus.IN_PROGRESS,
            )
        )
        if other_active is None and vehicle.status == VehicleStatus.MAINTENANCE:
            vehicle.status = VehicleStatus.ACTIVE

    record_audit(
        db,
        action="vehicle.maintenance_updated",
        resource_type="vehicle_maintenance",
        actor_user_id=actor.id,
        resource_id=str(rec.id),
        request=request,
        details={"status": rec.status.value if hasattr(rec.status, "value") else str(rec.status)},
    )
    db.commit()
    db.refresh(rec)
    return _serialize_maintenance(rec)


def assign_instructor_to_vehicle(
    db: Session,
    vehicle_id: int,
    payload: VehicleAssignInstructorRequest,
    actor: User,
    request: Request | None = None,
) -> VehicleAssignmentOut:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
    if vehicle.status != VehicleStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot assign vehicle while status is '{vehicle.status.value}'.",
        )

    instructor = db.get(Instructor, payload.instructor_id)
    if instructor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instructor not found.")
    if instructor.employment_status != EmploymentStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign a vehicle to an inactive or on-leave instructor.",
        )
    if vehicle.category.value not in instructor.qualified_vehicles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Instructor is not qualified for {vehicle.category.value} vehicles.",
        )

    start_dt = payload.assigned_from or datetime.now(timezone.utc)
    end_dt = payload.assigned_until
    if end_dt is not None and end_dt <= start_dt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="assigned_until must be after assigned_from.",
        )

    # Check overlapping active vehicle assignments
    active_veh_assignments = list(
        db.scalars(
            select(VehicleInstructorAssignment).where(
                VehicleInstructorAssignment.vehicle_id == vehicle.id,
                VehicleInstructorAssignment.is_active.is_(True),
            )
        ).all()
    )
    for existing in active_veh_assignments:
        ex_start = existing.assigned_from
        ex_end = existing.assigned_until
        if (end_dt is None or ex_start < end_dt) and (ex_end is None or ex_end > start_dt):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Vehicle already has an overlapping active instructor assignment.",
            )

    assignment = VehicleInstructorAssignment(
        vehicle_id=vehicle.id,
        instructor_id=instructor.id,
        assigned_from=start_dt,
        assigned_until=end_dt,
        is_active=True,
        assigned_by_user_id=actor.id,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(assignment)
    db.flush()
    record_audit(
        db,
        action="vehicle.instructor_assigned",
        resource_type="vehicle_assignment",
        actor_user_id=actor.id,
        resource_id=str(assignment.id),
        request=request,
        details={"vehicle_id": vehicle.id, "instructor_id": instructor.id},
    )
    db.commit()
    db.refresh(assignment)
    assignment.vehicle = vehicle
    assignment.instructor = instructor
    return _serialize_assignment(assignment)


def end_vehicle_assignment(
    db: Session,
    assignment_id: int,
    actor: User,
    request: Request | None = None,
) -> VehicleAssignmentOut:
    assignment = db.scalar(
        select(VehicleInstructorAssignment)
        .options(
            selectinload(VehicleInstructorAssignment.vehicle),
            selectinload(VehicleInstructorAssignment.instructor),
        )
        .where(VehicleInstructorAssignment.id == assignment_id)
    )
    if assignment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")

    assignment.is_active = False
    if assignment.assigned_until is None:
        assignment.assigned_until = datetime.now(timezone.utc)

    record_audit(
        db,
        action="vehicle.assignment_ended",
        resource_type="vehicle_assignment",
        actor_user_id=actor.id,
        resource_id=str(assignment.id),
        request=request,
    )
    db.commit()
    db.refresh(assignment)
    return _serialize_assignment(assignment)


def record_fuel_expense(
    db: Session,
    vehicle_id: int,
    payload: FuelExpenseCreate,
    actor: User,
    request: Request | None = None,
) -> VehicleFuelExpense:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")

    if payload.odometer_km > vehicle.odometer_km:
        vehicle.odometer_km = payload.odometer_km

    expense = VehicleFuelExpense(
        vehicle_id=vehicle.id,
        expense_date=payload.expense_date,
        quantity_liters=payload.quantity_liters,
        amount_inr=payload.amount_inr,
        odometer_km=payload.odometer_km,
        notes=payload.notes.strip() if payload.notes else None,
        recorded_by_user_id=actor.id,
    )
    db.add(expense)
    db.flush()
    record_audit(
        db,
        action="vehicle.fuel_recorded",
        resource_type="vehicle_fuel_expense",
        actor_user_id=actor.id,
        resource_id=str(expense.id),
        request=request,
        details={"vehicle_id": vehicle.id, "amount_inr": expense.amount_inr},
    )
    db.commit()
    db.refresh(expense)
    return expense


def get_fleet_dashboard(db: Session, expiring_within_days: int = 30) -> FleetDashboardOut:
    total = db.scalar(select(func.count(Vehicle.id))) or 0
    active = db.scalar(select(func.count(Vehicle.id)).where(Vehicle.status == VehicleStatus.ACTIVE)) or 0
    maint = (
        db.scalar(select(func.count(Vehicle.id)).where(Vehicle.status == VehicleStatus.MAINTENANCE))
        or 0
    )
    unavail = (
        db.scalar(select(func.count(Vehicle.id)).where(Vehicle.status == VehicleStatus.UNAVAILABLE))
        or 0
    )
    inactive = (
        db.scalar(select(func.count(Vehicle.id)).where(Vehicle.status == VehicleStatus.INACTIVE)) or 0
    )

    expiring = get_expiring_documents(db, within_days=expiring_within_days)
    recent_maint = list(
        db.scalars(
            select(VehicleMaintenance)
            .options(selectinload(VehicleMaintenance.vehicle))
            .order_by(VehicleMaintenance.service_date.desc(), VehicleMaintenance.id.desc())
            .limit(8)
        ).all()
    )

    fuel_total = int(db.scalar(select(func.coalesce(func.sum(VehicleFuelExpense.amount_inr), 0))) or 0)
    maint_total = int(
        db.scalar(
            select(func.coalesce(func.sum(VehicleMaintenance.cost_inr), 0)).where(
                VehicleMaintenance.status != MaintenanceStatus.CANCELLED
            )
        )
        or 0
    )

    return FleetDashboardOut(
        total_vehicles=total,
        active_vehicles=active,
        maintenance_vehicles=maint,
        unavailable_vehicles=unavail,
        inactive_vehicles=inactive,
        expiring_documents=expiring,
        recent_maintenance=[_serialize_maintenance(m) for m in recent_maint],
        total_fleet_fuel_inr=fuel_total,
        total_fleet_maintenance_inr=maint_total,
        total_fleet_expense_inr=fuel_total + maint_total,
    )
