"""Automated reminder sweep service with deduplication and honest delivery status."""

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.booking import ACTIVE_BOOKING_STATUSES, Booking, NotificationLog
from app.models.finance import Invoice, InvoiceStatus
from app.models.rto import DrivingLicenceApplication, LearnerLicenceApplication
from app.models.student import Student
from app.models.user import User, UserRole
from app.models.vehicle import MaintenanceStatus, VehicleDocument, VehicleMaintenance


def _already_sent_today(
    db: Session,
    *,
    recipient_user_id: int | None,
    event_type: str,
    subject: str,
    today_start: datetime,
) -> bool:
    stmt = select(NotificationLog.id).where(
        NotificationLog.event_type == event_type,
        NotificationLog.subject == subject,
        NotificationLog.created_at >= today_start,
    )
    if recipient_user_id is not None:
        stmt = stmt.where(NotificationLog.recipient_user_id == recipient_user_id)
    return db.scalar(stmt) is not None


def _record_in_app_reminder(
    db: Session,
    *,
    recipient_user_id: int | None,
    recipient_email: str | None,
    event_type: str,
    subject: str,
    message: str,
    today_start: datetime,
    booking_id: int | None = None,
) -> bool:
    if _already_sent_today(
        db,
        recipient_user_id=recipient_user_id,
        event_type=event_type,
        subject=subject,
        today_start=today_start,
    ):
        return False
    db.add(
        NotificationLog(
            recipient_user_id=recipient_user_id,
            recipient_email=recipient_email,
            booking_id=booking_id,
            event_type=event_type,
            channel="in_app",
            subject=subject,
            message=message,
            status="sent",
        )
    )
    return True


def run_automated_reminders(db: Session, lookahead_days: int | None = None) -> dict[str, int]:
    """Scan lessons, invoices, licences, vehicle docs, and maintenance for due reminders."""
    settings = get_settings()
    days = lookahead_days if lookahead_days is not None else settings.REMINDER_LOOKAHEAD_DAYS
    now = datetime.now(timezone.utc)
    today = now.date()
    today_start = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc)
    cutoff_date = today + timedelta(days=days)

    admin_user = db.scalar(
        select(User).where(User.role == UserRole.ADMIN, User.is_active.is_(True)).order_by(User.id.asc())
    )
    admin_uid = admin_user.id if admin_user else None

    counts = {
        "lesson_reminders": 0,
        "payment_reminders": 0,
        "licence_expiry_reminders": 0,
        "vehicle_compliance_reminders": 0,
        "maintenance_reminders": 0,
    }

    # 1. Upcoming lessons within 24 hours
    horizon = now + timedelta(hours=24)
    upcoming_bks = list(
        db.scalars(
            select(Booking)
            .options(selectinload(Booking.student), selectinload(Booking.course))
            .where(
                Booking.status.in_(ACTIVE_BOOKING_STATUSES),
                Booking.start_time >= now,
                Booking.start_time <= horizon,
            )
        ).all()
    )
    for b in upcoming_bks:
        if b.student and b.student.user_id:
            created = _record_in_app_reminder(
                db,
                recipient_user_id=b.student.user_id,
                recipient_email=b.student.email,
                event_type="upcoming_lesson_reminder",
                subject=f"Upcoming Lesson ({b.booking_code})",
                message=f"Reminder: {b.course.name if b.course else 'Driving lesson'} scheduled at {b.start_time.strftime('%d %b %Y %H:%M UTC')}.",
                today_start=today_start,
                booking_id=b.id,
            )
            if created:
                counts["lesson_reminders"] += 1

    # 2. Pending course payments
    pending_invs = list(
        db.scalars(
            select(Invoice)
            .options(selectinload(Invoice.student))
            .where(
                Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE]),
                Invoice.balance_due > 0,
            )
        ).all()
    )
    for inv in pending_invs:
        if inv.student and inv.student.user_id:
            created = _record_in_app_reminder(
                db,
                recipient_user_id=inv.student.user_id,
                recipient_email=inv.student.email,
                event_type="payment_due_reminder",
                subject=f"Payment Reminder ({inv.invoice_number})",
                message=f"Balance of ₹{inv.balance_due} is pending on invoice {inv.invoice_number}.",
                today_start=today_start,
            )
            if created:
                counts["payment_reminders"] += 1

    # 3. Learner's Licence & Driving Licence expiry
    for ll in db.scalars(
        select(LearnerLicenceApplication)
        .options(selectinload(LearnerLicenceApplication.student))
        .where(
            LearnerLicenceApplication.expiry_date.is_not(None),
            LearnerLicenceApplication.expiry_date <= cutoff_date,
        )
    ).all():
        if ll.student and ll.student.user_id:
            created = _record_in_app_reminder(
                db,
                recipient_user_id=ll.student.user_id,
                recipient_email=ll.student.email,
                event_type="ll_expiry_reminder",
                subject=f"Learner Licence Expiry ({ll.application_ref})",
                message=f"Learner's Licence ({ll.ll_number or ll.application_ref}) expires on {ll.expiry_date}.",
                today_start=today_start,
            )
            if created:
                counts["licence_expiry_reminders"] += 1
        if admin_uid is not None:
            _record_in_app_reminder(
                db,
                recipient_user_id=admin_uid,
                recipient_email=admin_user.email if admin_user else None,
                event_type="admin_ll_expiry_alert",
                subject=f"LL Expiry Alert ({ll.application_ref})",
                message=f"{ll.student.full_name if ll.student else ll.student_id} LL expires on {ll.expiry_date}.",
                today_start=today_start,
            )

    for dl in db.scalars(
        select(DrivingLicenceApplication)
        .options(selectinload(DrivingLicenceApplication.student))
        .where(
            DrivingLicenceApplication.expiry_date.is_not(None),
            DrivingLicenceApplication.expiry_date <= cutoff_date,
        )
    ).all():
        if dl.student and dl.student.user_id:
            created = _record_in_app_reminder(
                db,
                recipient_user_id=dl.student.user_id,
                recipient_email=dl.student.email,
                event_type="dl_expiry_reminder",
                subject=f"Driving Licence Expiry ({dl.application_ref})",
                message=f"Driving Licence ({dl.dl_number or dl.application_ref}) expires on {dl.expiry_date}.",
                today_start=today_start,
            )
            if created:
                counts["licence_expiry_reminders"] += 1

    # 4. Vehicle Insurance & PUC expiry
    if admin_uid is not None:
        for vdoc in db.scalars(
            select(VehicleDocument)
            .options(selectinload(VehicleDocument.vehicle))
            .where(
                VehicleDocument.doc_type.in_(["insurance", "puc"]),
                VehicleDocument.expiry_date.is_not(None),
                VehicleDocument.expiry_date <= cutoff_date,
            )
        ).all():
            reg = vdoc.vehicle.registration_number if vdoc.vehicle else str(vdoc.vehicle_id)
            created = _record_in_app_reminder(
                db,
                recipient_user_id=admin_uid,
                recipient_email=admin_user.email if admin_user else None,
                event_type="vehicle_doc_expiry_reminder",
                subject=f"{vdoc.doc_type.upper()} Expiry ({reg})",
                message=f"{reg} {vdoc.doc_type.upper()} expires on {vdoc.expiry_date}.",
                today_start=today_start,
            )
            if created:
                counts["vehicle_compliance_reminders"] += 1

        # 5. Vehicle maintenance due
        maint_cutoff = today + timedelta(days=14)
        for vm in db.scalars(
            select(VehicleMaintenance)
            .options(selectinload(VehicleMaintenance.vehicle))
            .where(
                VehicleMaintenance.next_service_due_date.is_not(None),
                VehicleMaintenance.next_service_due_date <= maint_cutoff,
                VehicleMaintenance.status != MaintenanceStatus.COMPLETED,
            )
        ).all():
            reg = vm.vehicle.registration_number if vm.vehicle else str(vm.vehicle_id)
            created = _record_in_app_reminder(
                db,
                recipient_user_id=admin_uid,
                recipient_email=admin_user.email if admin_user else None,
                event_type="vehicle_maintenance_due_reminder",
                subject=f"Service Due ({reg})",
                message=f"{reg} has scheduled servicing due on {vm.next_service_due_date}.",
                today_start=today_start,
            )
            if created:
                counts["maintenance_reminders"] += 1

    db.commit()
    return counts


def list_notification_logs(db: Session, limit: int = 100) -> list[dict]:
    logs = list(
        db.scalars(select(NotificationLog).order_by(NotificationLog.id.desc()).limit(limit)).all()
    )
    return [
        {
            "id": l.id,
            "recipient_user_id": l.recipient_user_id,
            "recipient_email": l.recipient_email,
            "event_type": l.event_type,
            "channel": l.channel,
            "subject": l.subject,
            "message": l.message,
            "status": l.status,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
