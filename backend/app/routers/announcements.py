"""Website announcements and content management endpoints."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.announcement import Announcement
from app.models.user import User, UserRole

router = APIRouter(prefix="/announcements", tags=["Announcements"])


class AnnouncementOut(BaseModel):
    id: int
    title: str
    body: str
    audience: str
    is_active: bool
    created_at: datetime


class AnnouncementCreateIn(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    body: str = Field(min_length=5, max_length=2000)
    audience: str = Field(default="all", pattern="^(all|student|instructor)$")


class AnnouncementUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    body: str | None = Field(default=None, min_length=5, max_length=2000)
    audience: str | None = Field(default=None, pattern="^(all|student|instructor)$")
    is_active: bool | None = None


@router.get("", response_model=list[AnnouncementOut])
def list_announcements(
    audience: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[Announcement]:
    stmt = (
        select(Announcement)
        .where(Announcement.is_active.is_(True))
        .order_by(Announcement.id.desc())
    )
    if audience in ("student", "instructor"):
        stmt = stmt.where(Announcement.audience.in_(["all", audience]))
    return list(db.scalars(stmt.limit(25)).all())


@router.get("/admin", response_model=list[AnnouncementOut])
def list_all_announcements_admin(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[Announcement]:
    return list(db.scalars(select(Announcement).order_by(Announcement.id.desc()).limit(50)).all())


@router.post("", response_model=AnnouncementOut, status_code=status.HTTP_201_CREATED)
def create_announcement(
    payload: AnnouncementCreateIn,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Announcement:
    item = Announcement(
        title=payload.title.strip(),
        body=payload.body.strip(),
        audience=payload.audience,
        is_active=True,
        created_by_user_id=admin.id,
    )
    db.add(item)
    db.flush()
    record_audit(
        db,
        action="announcement_created",
        resource_type="announcement",
        resource_id=str(item.id),
        actor_user_id=admin.id,
        request=request,
    )
    db.commit()
    db.refresh(item)
    return item


@router.patch("/{announcement_id}", response_model=AnnouncementOut)
def update_announcement(
    announcement_id: int,
    payload: AnnouncementUpdateIn,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Announcement:
    item = db.get(Announcement, announcement_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Announcement not found.")
    for field in ("title", "body", "audience", "is_active"):
        val = getattr(payload, field)
        if val is not None:
            setattr(item, field, val)
    record_audit(
        db,
        action="announcement_updated",
        resource_type="announcement",
        resource_id=str(item.id),
        actor_user_id=admin.id,
        request=request,
    )
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{announcement_id}")
def delete_announcement(
    announcement_id: int,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    item = db.get(Announcement, announcement_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Announcement not found.")
    db.delete(item)
    record_audit(
        db,
        action="announcement_deleted",
        resource_type="announcement",
        resource_id=str(announcement_id),
        actor_user_id=admin.id,
        request=request,
    )
    db.commit()
    return {"id": announcement_id, "deleted": True}
