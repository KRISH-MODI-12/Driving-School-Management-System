"""Authentication service with refresh token rotation and reuse detection."""

import uuid
from datetime import datetime, timezone

import jwt
from fastapi import HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.student import Student, StudentStatus
from app.models.user import RefreshToken, User, UserRole
from app.schemas.auth import AdminUserCreateRequest, RegisterRequest, TokenResponse, UserOut


def _issue_tokens(db: Session, user: User) -> TokenResponse:
    settings = get_settings()
    access_token, _ = create_access_token(subject=str(user.id), role=user.role.value)
    refresh_token, jti, expires_at = create_refresh_token(subject=str(user.id))

    db.add(RefreshToken(jti=jti, user_id=user.id, expires_at=expires_at))
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserOut.model_validate(user),
    )


def register_student(db: Session, payload: RegisterRequest, request: Request | None = None) -> User:
    """Register a new student account (public self-registration is strictly student-only)."""
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        password_hash=hash_password(payload.password),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db.add(user)
    db.flush()

    existing_student = db.scalar(select(Student).where(Student.email == user.email))
    if existing_student is not None:
        if existing_student.user_id is None:
            existing_student.user_id = user.id
    else:
        db.add(
            Student(
                user_id=user.id,
                student_code=f"STU-{user.id:05d}",
                qr_token=f"DRX-STU-{uuid.uuid4().hex[:10].upper()}",
                full_name=user.full_name,
                email=user.email,
                phone=user.phone or f"00000{user.id:05d}",
                emergency_contact_name="Pending Update",
                emergency_contact_phone="Pending",
                status=StudentStatus.ACTIVE,
            )
        )
    db.flush()

    record_audit(
        db,
        action="user.registered",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=str(user.id),
        request=request,
        details={"role": user.role.value},
    )
    db.commit()
    db.refresh(user)
    return user


def create_user_by_admin(
    db: Session, payload: AdminUserCreateRequest, actor: User, request: Request | None = None
) -> User:
    """Create a user with any role (admin-only)."""
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.flush()

    existing_student = db.scalar(select(Student).where(Student.email == user.email))
    if existing_student is not None:
        if existing_student.user_id is None:
            existing_student.user_id = user.id
    else:
        db.add(
            Student(
                user_id=user.id,
                student_code=f"STU-{user.id:05d}",
                qr_token=f"DRX-STU-{uuid.uuid4().hex[:10].upper()}",
                full_name=user.full_name,
                email=user.email,
                phone=user.phone or f"00000{user.id:05d}",
                emergency_contact_name="Pending Update",
                emergency_contact_phone="Pending",
                status=StudentStatus.ACTIVE,
            )
        )
    db.flush()

    record_audit(
        db,
        action="admin.user_created",
        resource_type="user",
        actor_user_id=actor.id,
        resource_id=str(user.id),
        request=request,
        details={"role": user.role.value},
    )
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(
    db: Session,
    email: str,
    password: str,
    portal_role: UserRole | None = None,
    request: Request | None = None,
) -> TokenResponse:
    """Validate credentials and optional portal role, then issue access + refresh tokens."""
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None or not verify_password(password, user.password_hash):
        record_audit(
            db,
            action="auth.login_failed",
            resource_type="user",
            request=request,
            details={"email": email.lower()},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        record_audit(
            db,
            action="auth.login_inactive_user",
            resource_type="user",
            actor_user_id=user.id,
            resource_id=str(user.id),
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact an administrator.",
        )

    if portal_role is not None and user.role != portal_role:
        record_audit(
            db,
            action="auth.login_portal_mismatch",
            resource_type="user",
            actor_user_id=user.id,
            resource_id=str(user.id),
            request=request,
            details={"expected_portal": portal_role.value},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account does not belong to the selected portal.",
        )

    tokens = _issue_tokens(db, user)
    record_audit(
        db,
        action="auth.login_success",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=str(user.id),
        request=request,
    )
    db.commit()
    return tokens


def rotate_refresh_token(
    db: Session, raw_refresh_token: str, request: Request | None = None
) -> TokenResponse:
    """Validate refresh token, detect token reuse, and rotate to a new token pair."""
    try:
        payload = decode_token(raw_refresh_token)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        ) from exc

    if payload.get("type") != "refresh" or not payload.get("jti") or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token payload.",
        )

    jti = payload["jti"]
    if db.bind is not None:
        if db.bind.dialect.name == "sqlite":
            if db.in_transaction():
                db.commit()
            db.connection().exec_driver_sql("BEGIN IMMEDIATE")
            stored = db.scalar(select(RefreshToken).where(RefreshToken.jti == jti))
        elif db.bind.dialect.name == "postgresql":
            stored = db.scalar(select(RefreshToken).where(RefreshToken.jti == jti).with_for_update())
        else:
            stored = db.scalar(select(RefreshToken).where(RefreshToken.jti == jti))
    else:
        stored = db.scalar(select(RefreshToken).where(RefreshToken.jti == jti))
    if stored is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token not recognized.",
        )

    now = datetime.now(timezone.utc)

    # Reuse detection: if a previously rotated/revoked token is replayed, revoke all active tokens for user
    if stored.revoked_at is not None:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == stored.user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        record_audit(
            db,
            action="auth.refresh_reuse_detected",
            resource_type="refresh_token",
            actor_user_id=stored.user_id,
            resource_id=jti,
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has already been revoked. Please sign in again.",
        )

    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
        )

    user = db.get(User, stored.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive.",
        )

    new_tokens = _issue_tokens(db, user)
    new_payload = decode_token(new_tokens.refresh_token)
    upd = db.execute(
        update(RefreshToken)
        .where(RefreshToken.jti == jti, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now, replaced_by_jti=new_payload["jti"])
    )
    if upd.rowcount != 1:
        db.rollback()
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == stored.user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        record_audit(
            db,
            action="auth.refresh_reuse_detected",
            resource_type="refresh_token",
            actor_user_id=stored.user_id,
            resource_id=jti,
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has already been revoked. Please sign in again.",
        )
    db.commit()
    return new_tokens


def logout_user(
    db: Session,
    current_user: User,
    raw_refresh_token: str | None = None,
    request: Request | None = None,
) -> None:
    """Revoke the provided refresh token (or all active tokens for the user if omitted)."""
    now = datetime.now(timezone.utc)
    if raw_refresh_token:
        try:
            payload = decode_token(raw_refresh_token)
            jti = payload.get("jti")
            if jti:
                stored = db.scalar(
                    select(RefreshToken).where(
                        RefreshToken.jti == jti, RefreshToken.user_id == current_user.id
                    )
                )
                if stored and stored.revoked_at is None:
                    stored.revoked_at = now
        except jwt.PyJWTError:
            pass
    else:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == current_user.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )

    record_audit(
        db,
        action="auth.logout",
        resource_type="user",
        actor_user_id=current_user.id,
        resource_id=str(current_user.id),
        request=request,
    )
    db.commit()
