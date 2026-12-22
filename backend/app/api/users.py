"""User management API (Admin-only for modifications; readable list for assignments)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_admin, require_any_role
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import AdminUserUpdateRequest, UserResponse
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=list[UserResponse])
def list_users(
    current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    users = list(db.scalars(select(User).order_by(User.created_at.asc())))
    return [UserResponse.model_validate(u) for u in users]


@router.put("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: AdminUserUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserResponse:
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if target.id == admin.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account.",
        )

    changes: list[str] = []
    if payload.full_name is not None:
        target.full_name = payload.full_name.strip()
        changes.append("full_name")
    if payload.role is not None:
        target.role = payload.role.value
        changes.append(f"role={payload.role.value}")
    if payload.is_active is not None:
        target.is_active = payload.is_active
        changes.append(f"is_active={payload.is_active}")

    record_audit_log(
        db,
        user=admin,
        action="USER_UPDATED_BY_ADMIN",
        resource_type="user",
        resource_id=target.id,
        details=f"Updated fields: {', '.join(changes) or 'none'}.",
    )
    db.commit()
    db.refresh(target)
    return UserResponse.model_validate(target)
