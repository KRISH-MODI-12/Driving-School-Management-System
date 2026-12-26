"""Audit logging helper for security-sensitive and administrative actions."""

from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.models.user import AuditLog


def record_audit(
    db: Session,
    *,
    action: str,
    resource_type: str,
    actor_user_id: int | None = None,
    resource_id: str | None = None,
    request: Request | None = None,
    details: dict[str, Any] | None = None,
    notes: str | None = None,
) -> AuditLog:
    """Persist an audit log entry in the current database session."""
    ip_address = request.client.host if request and request.client else None
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        details=details,
        notes=notes,
    )
    db.add(entry)
    return entry
