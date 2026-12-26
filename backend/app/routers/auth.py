"""Authentication endpoints: register, login, refresh, logout, and current user."""

from fastapi import APIRouter, Depends, Header, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import decode_token, revoke_access_token_jti
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services.auth_service import (
    authenticate_user,
    logout_user,
    register_student,
    rotate_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    _: None = Depends(enforce_auth_rate_limit),
    db: Session = Depends(get_db),
) -> User:
    """Register a new student account."""
    return register_student(db, payload, request=request)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    _: None = Depends(enforce_auth_rate_limit),
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate and return access and refresh JWT tokens."""
    return authenticate_user(
        db,
        payload.email,
        payload.password,
        portal_role=payload.portal_role,
        request=request,
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    payload: RefreshRequest,
    request: Request,
    _: None = Depends(enforce_auth_rate_limit),
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Rotate a valid refresh token for a new access + refresh token pair."""
    return rotate_refresh_token(db, payload.refresh_token, request=request)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutRequest | None = None,
    request: Request = None,
    authorization: str | None = Header(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Revoke refresh token(s) and the current access token for the caller."""
    if authorization and authorization.lower().startswith("bearer "):
        raw_access = authorization.split(" ", 1)[1].strip()
        try:
            access_payload = decode_token(raw_access)
            if access_payload.get("jti"):
                revoke_access_token_jti(access_payload["jti"], access_payload.get("exp"))
        except Exception:
            pass
    logout_user(
        db,
        current_user=current_user,
        raw_refresh_token=payload.refresh_token if payload else None,
        request=request,
    )


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)) -> User:
    """Return the authenticated user's profile."""
    return current_user
