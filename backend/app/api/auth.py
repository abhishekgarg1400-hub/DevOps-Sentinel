"""Authentication API: register, login, refresh token rotation, logout, and profile."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.database.session import get_db
from app.models.user import RefreshToken, User, UserRole
from app.notifications.service import get_or_create_user_settings
from app.schemas.auth import (
    LogoutRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
    UserUpdateProfileRequest,
)
from app.schemas.common import MessageResponse
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _issue_tokens(db: Session, user: User) -> TokenResponse:
    settings = get_settings()
    access_token = create_access_token(user.id, user.role)
    raw_refresh, refresh_hash, expires_at = generate_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=refresh_hash, expires_at=expires_at))
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    email = payload.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    # First registered user becomes Administrator automatically for smooth initial bootstrap;
    # subsequent self-registered users default to Developer (can be adjusted by Admin).
    user_count = db.scalar(select(func.count(User.id))) or 0
    assigned_role = UserRole.ADMIN.value if user_count == 0 else UserRole.DEVELOPER.value

    user = User(
        email=email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role=assigned_role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    get_or_create_user_settings(db, user)
    record_audit_log(
        db,
        user=user,
        action="USER_REGISTERED",
        resource_type="user",
        resource_id=user.id,
        details=f"Registered account with role '{assigned_role}'.",
        commit=True,
    )
    return _issue_tokens(db, user)


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact an administrator.",
        )

    record_audit_log(
        db,
        user=user,
        action="USER_LOGIN",
        resource_type="user",
        resource_id=user.id,
        details="User signed in.",
        commit=True,
    )
    return _issue_tokens(db, user)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshTokenRequest, db: Session = Depends(get_db)) -> TokenResponse:
    token_hash = hash_refresh_token(payload.refresh_token)
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    now = datetime.now(UTC)

    if not stored or stored.revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked refresh token.",
        )
    exp = stored.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    if exp < now:
        stored.revoked = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
        )

    user = db.get(User, stored.user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Associated user is inactive or missing.",
        )

    # Rotate refresh token
    stored.revoked = True
    db.commit()
    return _issue_tokens(db, user)


@router.post("/logout", response_model=MessageResponse)
def logout(
    payload: LogoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    if payload.refresh_token:
        token_hash = hash_refresh_token(payload.refresh_token)
        stored = db.scalar(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.user_id == current_user.id,
            )
        )
        if stored:
            stored.revoked = True
    else:
        tokens = list(
            db.scalars(
                select(RefreshToken).where(
                    RefreshToken.user_id == current_user.id,
                    RefreshToken.revoked.is_(False),
                )
            )
        )
        for tok in tokens:
            tok.revoked = True

    record_audit_log(
        db,
        user=current_user,
        action="USER_LOGOUT",
        resource_type="user",
        resource_id=current_user.id,
        details="User logged out and refresh token(s) revoked.",
    )
    db.commit()
    return MessageResponse(message="Logged out successfully.")


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.put("/me", response_model=UserResponse)
def update_me(
    payload: UserUpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()

    if payload.new_password is not None:
        if not payload.current_password or not verify_password(payload.current_password, current_user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is required and must be correct to set a new password.",
            )
        current_user.password_hash = hash_password(payload.new_password)
        # Revoke existing refresh tokens after password change
        active_tokens = list(
            db.scalars(
                select(RefreshToken).where(
                    RefreshToken.user_id == current_user.id,
                    RefreshToken.revoked.is_(False),
                )
            )
        )
        for tok in active_tokens:
            tok.revoked = True

    record_audit_log(
        db,
        user=current_user,
        action="PROFILE_UPDATED",
        resource_type="user",
        resource_id=current_user.id,
        details="Updated user profile.",
    )
    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)
