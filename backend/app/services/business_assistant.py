"""Restricted, RBAC-scoped AI Business Assistant grounded strictly in live database queries."""

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.booking import ACTIVE_BOOKING_STATUSES, Booking
from app.models.instructor import Instructor
from app.models.student import Student, StudentStatus
from app.models.user import User, UserRole
from app.models.vehicle import VehicleDocument, VehicleMaintenance
from app.schemas.intelligence import BusinessAssistantResponse
from app.services.finance_service import get_finance_dashboard
from app.services.intelligence_service import compute_fuel_efficiency, get_intelligence_dashboard


def query_business_assistant(db: Session, question: str, actor: User) -> BusinessAssistantResponse:
    """Answer operational questions using whitelisted read-only backend tools (no raw SQL/FS/exec)."""
    q = question.lower()
    tools_used: list[str] = []
    data_grounded: dict = {}

    if actor.role == UserRole.STUDENT:
        # Students can only query their own operational summary
        st = db.scalar(select(Student).where(Student.user_id == actor.id))
        tools_used.append("student_self_summary")
        if st is None:
            return BusinessAssistantResponse(
                answer="No student profile is linked to your account yet.",
                tools_used=tools_used,
                data_grounded={},
                role_scope="student",
            )
        if any(word in q for word in ("revenue", "all students", "fleet", "salary", "other")):
            return BusinessAssistantResponse(
                answer="Access restricted: students can only view their own lessons, progress, and invoices.",
                tools_used=tools_used,
                data_grounded={"student_code": st.student_code},
                role_scope="student",
            )
        upcoming = (
            db.scalar(
                select(func.count(Booking.id)).where(
                    Booking.student_id == st.id, Booking.status.in_(ACTIVE_BOOKING_STATUSES)
                )
            )
            or 0
        )
        data_grounded = {"student_code": st.student_code, "upcoming_lessons": upcoming}
        return BusinessAssistantResponse(
            answer=f"You currently have {upcoming} upcoming scheduled lesson(s) under student ID {st.student_code}.",
            tools_used=tools_used,
            data_grounded=data_grounded,
            role_scope="student",
        )

    if actor.role == UserRole.INSTRUCTOR:
        if any(word in q for word in ("revenue", "profit", "invoice", "payment", "salary")):
            return BusinessAssistantResponse(
                answer="Access restricted: instructors cannot query school financial revenue or invoice records.",
                tools_used=["rbac_guard"],
                data_grounded={},
                role_scope="instructor",
            )
        if any(word in q for word in ("vehicle", "maintenance", "dtc", "health", "fuel")):
            intel = get_intelligence_dashboard(db)
            tools_used.append("vehicle_intelligence_summary")
            data_grounded = {
                "total_vehicles": intel.total_vehicles,
                "healthy_vehicles": intel.healthy_vehicles,
                "unacknowledged_alerts": intel.unacknowledged_alerts,
            }
            return BusinessAssistantResponse(
                answer=(
                    f"Fleet status: {intel.healthy_vehicles}/{intel.total_vehicles} vehicles have no open DTCs, "
                    f"with {intel.unacknowledged_alerts} active maintenance alert(s)."
                ),
                tools_used=tools_used,
                data_grounded=data_grounded,
                role_scope="instructor",
            )
        inst = db.scalar(select(Instructor).where(Instructor.user_id == actor.id))
        tools_used.append("instructor_schedule_summary")
        upcoming = (
            db.scalar(
                select(func.count(Booking.id)).where(
                    Booking.instructor_id == inst.id, Booking.status.in_(ACTIVE_BOOKING_STATUSES)
                )
            )
            if inst
            else 0
        )
        data_grounded = {"upcoming_assigned_lessons": upcoming}
        return BusinessAssistantResponse(
            answer=f"You have {upcoming} active/upcoming driving lesson(s) scheduled.",
            tools_used=tools_used,
            data_grounded=data_grounded,
            role_scope="instructor",
        )

    # Admin: full authorized operational insights
    if any(word in q for word in ("revenue", "finance", "invoice", "outstanding", "payment", "money")):
        fin = get_finance_dashboard(db)
        tools_used.append("finance_dashboard_summary")
        data_grounded = {
            "total_revenue_collected": str(fin.total_revenue_collected),
            "outstanding_receivables": str(fin.outstanding_receivables),
            "paid_invoices": fin.paid_invoices,
            "total_invoices": fin.total_invoices,
        }
        return BusinessAssistantResponse(
            answer=(
                f"Net revenue collected is ₹{fin.total_revenue_collected}, with ₹{fin.outstanding_receivables} "
                f"outstanding across {fin.total_invoices} non-cancelled invoice(s)."
            ),
            tools_used=tools_used,
            data_grounded=data_grounded,
            role_scope="admin",
        )

    if any(word in q for word in ("insurance", "puc", "expiry", "expiring")):
        cutoff = date.today() + timedelta(days=30)
        expiring_docs = list(
            db.scalars(
                select(VehicleDocument)
                .options(selectinload(VehicleDocument.vehicle))
                .where(
                    VehicleDocument.doc_type.in_(["insurance", "puc"]),
                    VehicleDocument.expiry_date.is_not(None),
                    VehicleDocument.expiry_date <= cutoff,
                )
                .order_by(VehicleDocument.expiry_date.asc())
            ).all()
        )
        tools_used.append("vehicle_document_expiry_query")
        items = [
            f"{d.vehicle.registration_number if d.vehicle else d.vehicle_id} ({d.doc_type.upper()} expires {d.expiry_date})"
            for d in expiring_docs
        ]
        data_grounded = {"expiring_within_30_days": items}
        ans = (
            f"{len(items)} vehicle document(s) expiring within 30 days: " + ", ".join(items)
            if items
            else "No vehicle insurance or PUC documents are expiring within the next 30 days."
        )
        return BusinessAssistantResponse(
            answer=ans,
            tools_used=tools_used,
            data_grounded=data_grounded,
            role_scope="admin",
        )

    if any(word in q for word in ("servicing", "service due", "need service")):
        intel = get_intelligence_dashboard(db)
        cutoff = date.today() + timedelta(days=14)
        due_vehicles = [
            f"{v.registration_number} (next due {v.next_service_date})"
            for v in intel.vehicle_details
            if v.next_service_date and date.fromisoformat(v.next_service_date) <= cutoff
        ]
        tools_used.append("vehicle_servicing_query")
        data_grounded = {"vehicles_needing_service": due_vehicles}
        ans = (
            f"{len(due_vehicles)} vehicle(s) need servicing within 14 days: " + ", ".join(due_vehicles)
            if due_vehicles
            else "No vehicles are currently due for servicing within the next 14 days."
        )
        return BusinessAssistantResponse(
            answer=ans,
            tools_used=tools_used,
            data_grounded=data_grounded,
            role_scope="admin",
        )

    if any(word in q for word in ("fuel", "efficiency", "mileage")):
        eff = [f for f in compute_fuel_efficiency(db) if f.km_per_liter is not None]
        eff.sort(key=lambda x: x.km_per_liter or 999.0)
        tools_used.append("fuel_efficiency_analytics")
        low = [f"{f.registration_number} ({f.km_per_liter} km/l)" for f in eff[:3]]
        data_grounded = {"lowest_efficiency_vehicles": low}
        ans = (
            "Lowest fuel efficiency vehicles: " + ", ".join(low)
            if low
            else "Not enough odometer-tracked fuel logs to compute km/l efficiency yet."
        )
        return BusinessAssistantResponse(
            answer=ans,
            tools_used=tools_used,
            data_grounded=data_grounded,
            role_scope="admin",
        )

    if any(word in q for word in ("maintenance", "expense", "cost")):
        total_maint = int(
            db.scalar(select(func.coalesce(func.sum(VehicleMaintenance.cost_inr), 0))) or 0
        )
        count_maint = int(db.scalar(select(func.count(VehicleMaintenance.id))) or 0)
        tools_used.append("maintenance_expense_query")
        data_grounded = {"total_maintenance_cost_inr": total_maint, "records": count_maint}
        return BusinessAssistantResponse(
            answer=f"Total recorded maintenance expenses are ₹{total_maint:,} across {count_maint} service/repair record(s).",
            tools_used=tools_used,
            data_grounded=data_grounded,
            role_scope="admin",
        )

    if any(word in q for word in ("vehicle", "fleet", "dtc", "health")):
        intel = get_intelligence_dashboard(db)
        tools_used.append("vehicle_intelligence_summary")
        data_grounded = {
            "total_vehicles": intel.total_vehicles,
            "healthy_vehicles": intel.healthy_vehicles,
            "indications": intel.vehicles_with_indications,
            "confirmed_faults": intel.vehicles_with_confirmed_faults,
            "alerts": intel.unacknowledged_alerts,
        }
        return BusinessAssistantResponse(
            answer=(
                f"Fleet health: {intel.healthy_vehicles}/{intel.total_vehicles} healthy, "
                f"{intel.vehicles_with_indications} vehicle(s) with diagnostic indications, "
                f"{intel.vehicles_with_confirmed_faults} with confirmed faults, and {intel.unacknowledged_alerts} open alert(s)."
            ),
            tools_used=tools_used,
            data_grounded=data_grounded,
            role_scope="admin",
        )

    # Default operational overview
    tools_used.append("school_operations_summary")
    active_students = (
        db.scalar(select(func.count(Student.id)).where(Student.status == StudentStatus.ACTIVE)) or 0
    )
    active_bookings = (
        db.scalar(select(func.count(Booking.id)).where(Booking.status.in_(ACTIVE_BOOKING_STATUSES))) or 0
    )
    intel = get_intelligence_dashboard(db)
    data_grounded = {
        "active_students": active_students,
        "upcoming_lessons": active_bookings,
        "total_vehicles": intel.total_vehicles,
        "open_alerts": intel.unacknowledged_alerts,
    }
    return BusinessAssistantResponse(
        answer=(
            f"Operations summary: {active_students} active student(s), {active_bookings} upcoming lesson(s), "
            f"{intel.total_vehicles} registered vehicle(s), and {intel.unacknowledged_alerts} open fleet alert(s)."
        ),
        tools_used=tools_used,
        data_grounded=data_grounded,
        role_scope="admin",
    )
