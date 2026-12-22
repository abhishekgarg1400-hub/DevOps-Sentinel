"""User threshold & notification settings API."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.notifications.service import get_or_create_user_settings
from app.schemas.operations import UserSettingsResponse, UserSettingsUpdateRequest
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/settings", tags=["Settings"])


def _build_response(prefs) -> UserSettingsResponse:
    cfg = get_settings()
    resp = UserSettingsResponse.model_validate(prefs)
    resp.smtp_configured = cfg.smtp_configured
    resp.ai_provider_mode = cfg.ai_provider
    resp.gemini_configured = bool(cfg.gemini_api_key)
    return resp


@router.get("", response_model=UserSettingsResponse)
def get_settings_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserSettingsResponse:
    prefs = get_or_create_user_settings(db, current_user)
    return _build_response(prefs)


@router.put("", response_model=UserSettingsResponse)
def update_settings_endpoint(
    payload: UserSettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserSettingsResponse:
    prefs = get_or_create_user_settings(db, current_user)
    for field_name, value in payload.model_dump(exclude_none=True).items():
        setattr(prefs, field_name, value)
    record_audit_log(
        db,
        user=current_user,
        action="SETTINGS_UPDATED",
        resource_type="user_settings",
        resource_id=prefs.id,
        details="Updated monitoring thresholds or notification preferences.",
    )
    db.commit()
    db.refresh(prefs)
    return _build_response(prefs)
