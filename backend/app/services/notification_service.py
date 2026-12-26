"""Replaceable notification provider interface for booking lifecycle events."""

from typing import Protocol

from sqlalchemy.orm import Session

from app.models.booking import NotificationLog


class NotificationProvider(Protocol):
    """Abstract notification provider interface (in-app, email, SMS, WhatsApp)."""

    def send(
        self,
        db: Session,
        *,
        event_type: str,
        subject: str,
        message: str,
        recipient_user_id: int | None = None,
        recipient_email: str | None = None,
        booking_id: int | None = None,
    ) -> NotificationLog: ...


class InAppNotificationProvider:
    """Lightweight database-backed in-app notification logger."""

    def send(
        self,
        db: Session,
        *,
        event_type: str,
        subject: str,
        message: str,
        recipient_user_id: int | None = None,
        recipient_email: str | None = None,
        booking_id: int | None = None,
    ) -> NotificationLog:
        entry = NotificationLog(
            recipient_user_id=recipient_user_id,
            recipient_email=recipient_email,
            booking_id=booking_id,
            event_type=event_type,
            channel="in_app",
            subject=subject,
            message=message,
            status="recorded",
        )
        db.add(entry)
        return entry


def get_notification_provider() -> NotificationProvider:
    """Factory returning the active notification provider."""
    return InAppNotificationProvider()
