"""Phase 10 Vehicle Intelligence, OBD-II Diagnostics & AI Business Assistant REST endpoints."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.user import User, UserRole
from app.schemas.intelligence import (
    BusinessAssistantQuery,
    BusinessAssistantResponse,
    DTCStatusUpdate,
    DiagnosticCodeOut,
    IntelligenceDashboardOut,
    MaintenanceAlertOut,
    TelemetryIngestRequest,
    TelemetrySnapshotOut,
)
from app.services.business_assistant import query_business_assistant
from app.services.intelligence_service import (
    acknowledge_alert,
    get_intelligence_dashboard,
    ingest_telemetry,
    read_from_obd_adapter,
    update_dtc_status,
)
from app.services.obd_adapter import MockOBDIIAdapter

router = APIRouter(prefix="/intelligence", tags=["Vehicle Intelligence & AI Assistant"])


@router.get("/dashboard", response_model=IntelligenceDashboardOut)
def get_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.INSTRUCTOR)),
):
    return get_intelligence_dashboard(db)


@router.post(
    "/vehicles/{vehicle_id}/telemetry",
    response_model=TelemetrySnapshotOut,
    status_code=status.HTTP_201_CREATED,
)
def post_telemetry(
    vehicle_id: int,
    payload: TelemetryIngestRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.ADMIN)),
):
    return ingest_telemetry(db, vehicle_id, payload, actor, request)


@router.post(
    "/vehicles/{vehicle_id}/obd-mock-read",
    response_model=TelemetrySnapshotOut,
    status_code=status.HTTP_201_CREATED,
)
def post_obd_mock_read(
    vehicle_id: int,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.ADMIN)),
):
    return read_from_obd_adapter(db, vehicle_id, MockOBDIIAdapter(), actor, request)


@router.patch("/dtcs/{dtc_id}", response_model=DiagnosticCodeOut)
def patch_dtc_status(
    dtc_id: int,
    payload: DTCStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.ADMIN)),
):
    return update_dtc_status(db, dtc_id, payload, actor, request)


@router.patch("/alerts/{alert_id}/acknowledge", response_model=MaintenanceAlertOut)
def patch_acknowledge_alert(
    alert_id: int,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.ADMIN)),
):
    return acknowledge_alert(db, alert_id, actor, request)


@router.post("/assistant/query", response_model=BusinessAssistantResponse)
def post_assistant_query(
    payload: BusinessAssistantQuery,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    return query_business_assistant(db, payload.question, actor)
