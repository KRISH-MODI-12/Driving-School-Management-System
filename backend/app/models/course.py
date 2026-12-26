"""Course ORM model and default DriveX course catalog."""

import enum
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class VehicleCategory(str, enum.Enum):
    TWO_WHEELER = "two_wheeler"
    CAR = "car"


class Course(Base):
    """Driving course offering with fee, lesson count, and duration."""

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    vehicle_type: Mapped[VehicleCategory] = mapped_column(
        Enum(VehicleCategory, name="vehicle_category", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    base_fee_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    lessons_count: Mapped[int] = mapped_column(Integer, nullable=False)
    lesson_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    includes_rto: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    validity_days: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


DEFAULT_COURSES: list[dict] = [
    {
        "code": "TWO_WHEELER",
        "name": "Two-Wheeler",
        "vehicle_type": VehicleCategory.TWO_WHEELER,
        "base_fee_inr": 3500,
        "lessons_count": 10,
        "lesson_duration_minutes": 30,
        "includes_rto": False,
        "description": "10 practical scooter training lessons (30 minutes each).",
    },
    {
        "code": "CAR_LEARNER",
        "name": "Car Learner",
        "vehicle_type": VehicleCategory.CAR,
        "base_fee_inr": 7500,
        "lessons_count": 20,
        "lesson_duration_minutes": 45,
        "includes_rto": False,
        "description": "20 dual-control car training lessons (45 minutes each).",
    },
    {
        "code": "CAR_LICENCE",
        "name": "Car + Licence",
        "vehicle_type": VehicleCategory.CAR,
        "base_fee_inr": 10500,
        "lessons_count": 20,
        "lesson_duration_minutes": 45,
        "includes_rto": True,
        "description": "Complete Car Learner course plus licence assistance and RTO test booking.",
    },
    {
        "code": "REFRESHER",
        "name": "Refresher",
        "vehicle_type": VehicleCategory.CAR,
        "base_fee_inr": 700,
        "lessons_count": 1,
        "lesson_duration_minutes": 60,
        "includes_rto": False,
        "description": "One-hour confidence and traffic refresher lesson.",
    },
]


def ensure_default_courses(db: Session) -> list[Course]:
    """Idempotently seed the 4 standard DriveX courses if missing."""
    existing_codes = set(db.scalars(select(Course.code)).all())
    added = False
    for item in DEFAULT_COURSES:
        if item["code"] not in existing_codes:
            db.add(Course(**item))
            added = True
    if added:
        db.commit()
    return list(db.scalars(select(Course).order_by(Course.id.asc())).all())
