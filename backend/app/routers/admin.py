"""Admin-only endpoints: user management, audit logs, and database backups."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.user import AuditLog, User, UserRole
from app.schemas.auth import AdminUserCreateRequest, AuditLogOut, UserOut, UserRoleUpdate
from app.services.auth_service import create_user_by_admin
from app.services.backup_service import create_database_backup, list_database_backups
from app.services.reminder_service import list_notification_logs, run_automated_reminders

router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db)) -> list[User]:
    """List all registered users."""
    return list(db.scalars(select(User).order_by(User.id.asc())).all())


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminUserCreateRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> User:
    """Create a user with a specified role."""
    return create_user_by_admin(db, payload, actor=actor, request=request)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user_role_or_status(
    user_id: int,
    payload: UserRoleUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> User:
    """Update a user's role or active status."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if user.id == actor.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account.",
        )
    if user.id == actor.id and payload.role is not None and payload.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot demote their own role.",
        )

    changes: dict[str, str | bool] = {}
    if payload.role is not None and payload.role != user.role:
        user.role = payload.role
        changes["role"] = payload.role.value
    if payload.is_active is not None and payload.is_active != user.is_active:
        user.is_active = payload.is_active
        changes["is_active"] = payload.is_active

    if changes:
        record_audit(
            db,
            action="admin.user_updated",
            resource_type="user",
            actor_user_id=actor.id,
            resource_id=str(user.id),
            request=request,
            details=changes,
        )
        db.commit()
        db.refresh(user)
    return user


@router.get("/audit-logs", response_model=list[AuditLogOut])
def get_audit_logs(limit: int = 50, db: Session = Depends(get_db)) -> list[AuditLog]:
    """Retrieve recent security and administrative audit logs."""
    safe_limit = min(max(limit, 1), 200)
    return list(db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(safe_limit)).all())


@router.get("/backups")
def get_backups() -> list[dict[str, str | int]]:
    """List available database backup files."""
    return list_database_backups()


@router.post("/backups", status_code=status.HTTP_201_CREATED)
def trigger_backup(
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    """Create an on-demand database backup."""
    result = create_database_backup()
    record_audit(
        db,
        action="admin.backup_created",
        resource_type="database",
        actor_user_id=actor.id,
        resource_id=str(result["filename"]),
        request=request,
    )
    db.commit()
    return {k: v for k, v in result.items() if k != "path"}


@router.get("/reminders")
def get_notification_logs(limit: int = 100, db: Session = Depends(get_db)) -> list[dict]:
    """List notification & reminder delivery logs (Admin only)."""
    return list_notification_logs(db, limit=min(max(limit, 1), 200))


@router.post("/reminders/run")
def trigger_reminder_sweep(
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Run automated reminder sweep across lessons, payments, licences, and vehicles."""
    counts = run_automated_reminders(db)
    record_audit(
        db,
        action="admin.reminders_sweep",
        resource_type="notification_log",
        actor_user_id=actor.id,
        request=request,
        details=counts,
    )
    db.commit()
    return counts
