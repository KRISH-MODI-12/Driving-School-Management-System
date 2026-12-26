"""Vehicle Intelligence services: read-only OBD-II ingestion, DTCs, fuel efficiency, and maintenance alerts."""

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit
from app.models.intelligence import (
    AlertSeverity,
    DTCStatus,
    VehicleDiagnosticCode,
    VehicleMaintenanceAlert,
    VehicleTelemetrySnapshot,
)
from app.models.user import User
from app.models.vehicle import (
    MaintenanceStatus,
    Vehicle,
    VehicleDocument,
    VehicleFuelExpense,
    VehicleInstructorAssignment,
    VehicleMaintenance,
)
from app.schemas.intelligence import (
    DTCStatusUpdate,
    DiagnosticCodeOut,
    FuelEfficiencyOut,
    IntelligenceDashboardOut,
    MaintenanceAlertOut,
    TelemetryIngestRequest,
    VehicleDetailSummary,
)
from app.services.obd_adapter import OBDIIAdapter


def _ensure_alert(
    db: Session, vehicle_id: int, alert_type: str, severity: AlertSeverity, message: str
) -> None:
    existing = db.scalar(
        select(VehicleMaintenanceAlert).where(
            VehicleMaintenanceAlert.vehicle_id == vehicle_id,
            VehicleMaintenanceAlert.alert_type == alert_type,
            VehicleMaintenanceAlert.is_acknowledged.is_(False),
        )
    )
    if existing is None:
        db.add(
            VehicleMaintenanceAlert(
                vehicle_id=vehicle_id,
                alert_type=alert_type,
                severity=severity,
                message=message,
            )
        )


def ingest_telemetry(
    db: Session,
    vehicle_id: int,
    payload: TelemetryIngestRequest,
    actor: User,
    request: Request | None = None,
) -> VehicleTelemetrySnapshot:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")

    snap = VehicleTelemetrySnapshot(
        vehicle_id=vehicle.id,
        adapter_name=payload.adapter_name.strip(),
        odometer_km=payload.odometer_km,
        engine_rpm=payload.engine_rpm,
        coolant_temp_c=payload.coolant_temp_c,
        battery_voltage=payload.battery_voltage,
        fuel_level_percent=payload.fuel_level_percent,
        raw_metadata={"dtc_count": len(payload.dtcs)},
    )
    db.add(snap)

    if payload.odometer_km is not None and payload.odometer_km > vehicle.odometer_km:
        vehicle.odometer_km = payload.odometer_km

    # Generate proactive alerts from real sensor readings
    if payload.battery_voltage is not None and payload.battery_voltage < 11.8:
        _ensure_alert(
            db,
            vehicle.id,
            "low_battery_voltage",
            AlertSeverity.WARNING,
            f"Battery voltage reading {payload.battery_voltage}V is below 11.8V threshold.",
        )
    if payload.coolant_temp_c is not None and payload.coolant_temp_c > 105.0:
        _ensure_alert(
            db,
            vehicle.id,
            "high_coolant_temp",
            AlertSeverity.CRITICAL,
            f"Coolant temperature {payload.coolant_temp_c}°C exceeds 105°C threshold.",
        )

    # Record DTCs as INDICATION only (never confirmed automatically, never auto-cleared)
    for dtc in payload.dtcs:
        code = str(dtc.get("dtc_code", "")).strip().upper()
        desc = str(dtc.get("description", "Diagnostic indication")).strip()
        sev_raw = str(dtc.get("severity", "warning")).lower()
        sev = (
            AlertSeverity(sev_raw)
            if sev_raw in ("info", "warning", "critical")
            else AlertSeverity.WARNING
        )
        if not code:
            continue
        existing_open = db.scalar(
            select(VehicleDiagnosticCode).where(
                VehicleDiagnosticCode.vehicle_id == vehicle.id,
                VehicleDiagnosticCode.dtc_code == code,
                VehicleDiagnosticCode.status != DTCStatus.RESOLVED,
            )
        )
        if existing_open is None:
            db.add(
                VehicleDiagnosticCode(
                    vehicle_id=vehicle.id,
                    dtc_code=code[:16],
                    description=desc[:255],
                    severity=sev,
                    status=DTCStatus.INDICATION,
                    source="obd_read",
                )
            )
            _ensure_alert(
                db,
                vehicle.id,
                f"dtc_{code}",
                sev,
                f"Diagnostic indication {code}: {desc[:150]} (requires technician confirmation).",
            )

    # Check odometer-based service due threshold from latest maintenance record
    latest_maint = db.scalar(
        select(VehicleMaintenance)
        .where(
            VehicleMaintenance.vehicle_id == vehicle.id,
            VehicleMaintenance.next_service_due_km.is_not(None),
        )
        .order_by(VehicleMaintenance.service_date.desc())
    )
    if (
        latest_maint
        and latest_maint.next_service_due_km is not None
        and vehicle.odometer_km >= latest_maint.next_service_due_km
    ):
        _ensure_alert(
            db,
            vehicle.id,
            "service_due_odometer",
            AlertSeverity.WARNING,
            f"Odometer {vehicle.odometer_km} km has reached next service threshold ({latest_maint.next_service_due_km} km).",
        )

    record_audit(
        db,
        action="intelligence.telemetry_ingested",
        resource_type="vehicle_telemetry",
        actor_user_id=actor.id,
        resource_id=str(vehicle.id),
        request=request,
        details={"adapter": snap.adapter_name},
    )
    db.commit()
    db.refresh(snap)
    return snap


def read_from_obd_adapter(
    db: Session, vehicle_id: int, adapter: OBDIIAdapter, actor: User, request: Request | None = None
) -> VehicleTelemetrySnapshot:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
    reading = adapter.read_telemetry(vehicle.registration_number)
    dtcs = adapter.read_dtcs(vehicle.registration_number)
    return ingest_telemetry(
        db,
        vehicle_id,
        TelemetryIngestRequest(
            adapter_name=reading.adapter_name,
            odometer_km=reading.odometer_km,
            engine_rpm=reading.engine_rpm,
            coolant_temp_c=reading.coolant_temp_c,
            battery_voltage=reading.battery_voltage,
            fuel_level_percent=reading.fuel_level_percent,
            dtcs=[
                {"dtc_code": d.dtc_code, "description": d.description, "severity": d.severity}
                for d in dtcs
            ],
        ),
        actor=actor,
        request=request,
    )


def update_dtc_status(
    db: Session, dtc_id: int, payload: DTCStatusUpdate, actor: User, request: Request | None = None
) -> DiagnosticCodeOut:
    dtc = db.scalar(
        select(VehicleDiagnosticCode)
        .options(selectinload(VehicleDiagnosticCode.vehicle))
        .where(VehicleDiagnosticCode.id == dtc_id)
    )
    if dtc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DTC record not found.")

    dtc.status = payload.status
    if payload.technician_notes is not None:
        dtc.technician_notes = payload.technician_notes.strip() if payload.technician_notes else None
    if payload.status == DTCStatus.RESOLVED:
        dtc.resolved_at = datetime.now(timezone.utc)
        dtc.resolved_by_user_id = actor.id

    record_audit(
        db,
        action="intelligence.dtc_updated",
        resource_type="vehicle_dtc",
        actor_user_id=actor.id,
        resource_id=str(dtc.id),
        request=request,
        details={"dtc_code": dtc.dtc_code, "status": dtc.status.value},
    )
    db.commit()
    db.refresh(dtc)
    return DiagnosticCodeOut(
        id=dtc.id,
        vehicle_id=dtc.vehicle_id,
        vehicle_reg=dtc.vehicle.registration_number if dtc.vehicle else None,
        dtc_code=dtc.dtc_code,
        description=dtc.description,
        severity=dtc.severity,
        status=dtc.status,
        source=dtc.source,
        technician_notes=dtc.technician_notes,
        detected_at=dtc.detected_at,
        resolved_at=dtc.resolved_at,
    )


def acknowledge_alert(db: Session, alert_id: int, actor: User, request: Request | None = None) -> MaintenanceAlertOut:
    alert = db.scalar(
        select(VehicleMaintenanceAlert)
        .options(selectinload(VehicleMaintenanceAlert.vehicle))
        .where(VehicleMaintenanceAlert.id == alert_id)
    )
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    alert.is_acknowledged = True
    record_audit(
        db,
        action="intelligence.alert_acknowledged",
        resource_type="vehicle_maintenance_alert",
        actor_user_id=actor.id,
        resource_id=str(alert.id),
        request=request,
    )
    db.commit()
    return MaintenanceAlertOut(
        id=alert.id,
        vehicle_id=alert.vehicle_id,
        vehicle_reg=alert.vehicle.registration_number if alert.vehicle else None,
        alert_type=alert.alert_type,
        severity=alert.severity,
        message=alert.message,
        is_acknowledged=alert.is_acknowledged,
        created_at=alert.created_at,
    )


def compute_fuel_efficiency(db: Session) -> list[FuelEfficiencyOut]:
    vehicles = list(db.scalars(select(Vehicle).order_by(Vehicle.id.asc())).all())
    results: list[FuelEfficiencyOut] = []
    for v in vehicles:
        logs = list(
            db.scalars(
                select(VehicleFuelExpense)
                .where(VehicleFuelExpense.vehicle_id == v.id)
                .order_by(VehicleFuelExpense.odometer_km.asc())
            ).all()
        )
        if not logs:
            continue
        total_liters = round(sum(float(x.quantity_liters) for x in logs), 2)
        total_cost = sum((Decimal(x.amount_inr) for x in logs), Decimal("0.00"))
        dist = max(0, logs[-1].odometer_km - logs[0].odometer_km) if len(logs) >= 2 else 0
        km_per_l = round(dist / total_liters, 2) if dist > 0 and total_liters > 0 else None
        cost_per_km = (
            (total_cost / Decimal(dist)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if dist > 0
            else None
        )
        results.append(
            FuelEfficiencyOut(
                vehicle_id=v.id,
                registration_number=v.registration_number,
                distance_tracked_km=dist,
                total_fuel_liters=total_liters,
                total_fuel_cost_inr=total_cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                km_per_liter=km_per_l,
                cost_per_km_inr=cost_per_km,
            )
        )
    return results


def get_intelligence_dashboard(db: Session) -> IntelligenceDashboardOut:
    vehicles = list(db.scalars(select(Vehicle)).all())
    open_dtcs = list(
        db.scalars(
            select(VehicleDiagnosticCode)
            .options(selectinload(VehicleDiagnosticCode.vehicle))
            .where(VehicleDiagnosticCode.status != DTCStatus.RESOLVED)
            .order_by(VehicleDiagnosticCode.detected_at.desc())
        ).all()
    )
    alerts = list(
        db.scalars(
            select(VehicleMaintenanceAlert)
            .options(selectinload(VehicleMaintenanceAlert.vehicle))
            .where(VehicleMaintenanceAlert.is_acknowledged.is_(False))
            .order_by(VehicleMaintenanceAlert.created_at.desc())
        ).all()
    )

    ind_vehs = {d.vehicle_id for d in open_dtcs if d.status == DTCStatus.INDICATION}
    fault_vehs = {d.vehicle_id for d in open_dtcs if d.status == DTCStatus.CONFIRMED_FAULT}
    unhealthy = ind_vehs | fault_vehs

    # Vehicle details with documents, assignments, and service dates
    docs = list(db.scalars(select(VehicleDocument)).all())
    docs_by_veh: dict[int, dict[str, VehicleDocument]] = {}
    for doc in docs:
        docs_by_veh.setdefault(doc.vehicle_id, {})[doc.doc_type] = doc

    assigns = list(
        db.scalars(
            select(VehicleInstructorAssignment)
            .options(selectinload(VehicleInstructorAssignment.instructor))
            .where(VehicleInstructorAssignment.is_active.is_(True))
        ).all()
    )
    instr_by_veh = {
        a.vehicle_id: a.instructor.full_name for a in assigns if a.instructor is not None
    }

    maints = list(
        db.scalars(select(VehicleMaintenance).order_by(VehicleMaintenance.service_date.asc())).all()
    )
    maint_by_veh: dict[int, list[VehicleMaintenance]] = {}
    maint_cost_by_month: dict[str, int] = {}
    for m in maints:
        maint_by_veh.setdefault(m.vehicle_id, []).append(m)
        m_key = m.service_date.strftime("%b %Y")
        maint_cost_by_month[m_key] = maint_cost_by_month.get(m_key, 0) + int(m.cost_inr)

    vehicle_details: list[VehicleDetailSummary] = []
    for v in sorted(vehicles, key=lambda x: x.id):
        v_docs = docs_by_veh.get(v.id, {})
        rc_doc = v_docs.get("rc")
        ins_doc = v_docs.get("insurance")
        puc_doc = v_docs.get("puc")
        v_maints = maint_by_veh.get(v.id, [])
        completed_maints = [m for m in v_maints if m.status == MaintenanceStatus.COMPLETED]
        last_srv = completed_maints[-1].service_date.isoformat() if completed_maints else None
        next_dates = [m.next_service_due_date for m in v_maints if m.next_service_due_date is not None]
        next_srv = max(next_dates).isoformat() if next_dates else None
        health = (
            "Confirmed Fault"
            if v.id in fault_vehs
            else ("With Indications" if v.id in ind_vehs else "Healthy")
        )
        vehicle_details.append(
            VehicleDetailSummary(
                id=v.id,
                vehicle_code=v.vehicle_code,
                registration_number=v.registration_number,
                brand=v.brand,
                model=v.model,
                category=v.category.value,
                assigned_instructor=instr_by_veh.get(v.id),
                registration_date=rc_doc.issue_date.isoformat() if rc_doc and rc_doc.issue_date else None,
                insurance_expiry=ins_doc.expiry_date.isoformat() if ins_doc and ins_doc.expiry_date else None,
                puc_expiry=puc_doc.expiry_date.isoformat() if puc_doc and puc_doc.expiry_date else None,
                last_service_date=last_srv,
                next_service_date=next_srv,
                status=v.status.value,
                odometer_km=v.odometer_km,
                health_status=health,
                is_simulated_demo=v.vehicle_code.startswith("DEMO-"),
            )
        )

    # Monthly vehicle usage from fuel odometer deltas
    fuel_logs = list(
        db.scalars(select(VehicleFuelExpense).order_by(VehicleFuelExpense.vehicle_id, VehicleFuelExpense.odometer_km)).all()
    )
    usage_by_month: dict[str, int] = {}
    prev_by_veh: dict[int, int] = {}
    for fl in fuel_logs:
        prev_odo = prev_by_veh.get(fl.vehicle_id)
        if prev_odo is not None and fl.odometer_km > prev_odo:
            m_key = fl.expense_date.strftime("%b %Y")
            usage_by_month[m_key] = usage_by_month.get(m_key, 0) + (fl.odometer_km - prev_odo)
        prev_by_veh[fl.vehicle_id] = fl.odometer_km

    monthly_usage = [{"month": k, "distance_km": v} for k, v in usage_by_month.items()]
    maintenance_cost_trends = [{"month": k, "cost_inr": v} for k, v in maint_cost_by_month.items()]
    healthy_count = max(0, len(vehicles) - len(unhealthy))
    health_distribution = [
        {"status": "Healthy", "count": healthy_count},
        {"status": "With Indications", "count": len(ind_vehs)},
        {"status": "Confirmed Faults", "count": len(fault_vehs)},
    ]

    return IntelligenceDashboardOut(
        total_vehicles=len(vehicles),
        healthy_vehicles=healthy_count,
        vehicles_with_indications=len(ind_vehs),
        vehicles_with_confirmed_faults=len(fault_vehs),
        unacknowledged_alerts=len(alerts),
        active_dtcs=[
            DiagnosticCodeOut(
                id=d.id,
                vehicle_id=d.vehicle_id,
                vehicle_reg=d.vehicle.registration_number if d.vehicle else None,
                dtc_code=d.dtc_code,
                description=d.description,
                severity=d.severity,
                status=d.status,
                source=d.source,
                technician_notes=d.technician_notes,
                detected_at=d.detected_at,
                resolved_at=d.resolved_at,
            )
            for d in open_dtcs
        ],
        alerts=[
            MaintenanceAlertOut(
                id=a.id,
                vehicle_id=a.vehicle_id,
                vehicle_reg=a.vehicle.registration_number if a.vehicle else None,
                alert_type=a.alert_type,
                severity=a.severity,
                message=a.message,
                is_acknowledged=a.is_acknowledged,
                created_at=a.created_at,
            )
            for a in alerts
        ],
        fuel_efficiency=compute_fuel_efficiency(db),
        vehicle_details=vehicle_details,
        monthly_usage=monthly_usage,
        maintenance_cost_trends=maintenance_cost_trends,
        health_distribution=health_distribution,
    )
