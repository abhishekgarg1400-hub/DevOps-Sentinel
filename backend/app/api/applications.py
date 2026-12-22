"""Monitored applications CRUD + on-demand health check trigger."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_operator
from app.core.ssrf import SSRFValidationError, validate_target_url
from app.database.session import get_db
from app.incidents.service import ACTIVE_STATUSES
from app.models.application import MonitoredApplication
from app.models.incident import Incident
from app.models.user import User
from app.monitoring.http_checker import perform_http_check
from app.schemas.application import (
    ApplicationCreateRequest,
    ApplicationResponse,
    ApplicationUpdateRequest,
)
from app.schemas.common import MessageResponse
from app.schemas.monitoring import MonitoringResultResponse
from app.services.audit_service import record_audit_log
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/applications", tags=["Applications"])


def _enrich_application(db: Session, app: MonitoredApplication) -> ApplicationResponse:
    open_count = (
        db.scalar(
            select(func.count(Incident.id)).where(
                Incident.application_id == app.id,
                Incident.status.in_(ACTIVE_STATUSES),
            )
        )
        or 0
    )
    total_count = (
        db.scalar(select(func.count(Incident.id)).where(Incident.application_id == app.id)) or 0
    )
    data = ApplicationResponse.model_validate(app)
    data.open_incident_count = open_count
    data.total_incident_count = total_count
    return data


@router.get("", response_model=list[ApplicationResponse])
def list_applications(
    environment: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> list[ApplicationResponse]:
    q = select(MonitoredApplication)
    if environment:
        q = q.where(MonitoredApplication.environment == environment)
    if status_filter:
        q = q.where(MonitoredApplication.status == status_filter.upper())
    if search:
        term = f"%{search.strip()}%"
        q = q.where(
            MonitoredApplication.name.ilike(term) | MonitoredApplication.target_url.ilike(term)
        )
    apps = list(db.scalars(q.order_by(MonitoredApplication.created_at.desc())))
    return [_enrich_application(db, a) for a in apps]


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: ApplicationCreateRequest,
    current_user: User = Depends(require_operator),
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    try:
        safe_url = validate_target_url(payload.target_url, resolve_dns=True)
    except SSRFValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    app = MonitoredApplication(
        name=payload.name.strip(),
        description=payload.description.strip(),
        target_url=safe_url,
        environment=payload.environment.value,
        check_interval_seconds=payload.check_interval_seconds,
        timeout_seconds=payload.timeout_seconds,
        failure_threshold=payload.failure_threshold,
        max_retries=payload.max_retries,
        expected_status_codes=payload.expected_status_codes,
        response_time_threshold_ms=payload.response_time_threshold_ms,
        is_active=payload.is_active,
        created_by_id=current_user.id,
    )
    db.add(app)
    db.flush()
    record_audit_log(
        db,
        user=current_user,
        action="APPLICATION_CREATED",
        resource_type="application",
        resource_id=app.id,
        details=f"Registered '{app.name}' ({app.environment}) -> {app.target_url}",
    )
    db.commit()
    db.refresh(app)
    return _enrich_application(db, app)


@router.get("/{application_id}", response_model=ApplicationResponse)
def get_application(
    application_id: int,
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    app = db.get(MonitoredApplication, application_id)
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    return _enrich_application(db, app)


@router.put("/{application_id}", response_model=ApplicationResponse)
def update_application(
    application_id: int,
    payload: ApplicationUpdateRequest,
    current_user: User = Depends(require_operator),
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    app = db.get(MonitoredApplication, application_id)
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

    if payload.target_url is not None:
        try:
            app.target_url = validate_target_url(payload.target_url, resolve_dns=True)
        except SSRFValidationError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if payload.name is not None:
        app.name = payload.name.strip()
    if payload.description is not None:
        app.description = payload.description.strip()
    if payload.environment is not None:
        app.environment = payload.environment.value
    if payload.check_interval_seconds is not None:
        app.check_interval_seconds = payload.check_interval_seconds
    if payload.timeout_seconds is not None:
        app.timeout_seconds = payload.timeout_seconds
    if payload.failure_threshold is not None:
        app.failure_threshold = payload.failure_threshold
    if payload.max_retries is not None:
        app.max_retries = payload.max_retries
    if payload.expected_status_codes is not None:
        app.expected_status_codes = payload.expected_status_codes
    if payload.response_time_threshold_ms is not None:
        app.response_time_threshold_ms = payload.response_time_threshold_ms
    if payload.is_active is not None:
        app.is_active = payload.is_active

    record_audit_log(
        db,
        user=current_user,
        action="APPLICATION_UPDATED",
        resource_type="application",
        resource_id=app.id,
        details=f"Updated monitored application '{app.name}'.",
    )
    db.commit()
    db.refresh(app)
    return _enrich_application(db, app)


@router.delete("/{application_id}", response_model=MessageResponse)
def delete_application(
    application_id: int,
    current_user: User = Depends(require_operator),
    db: Session = Depends(get_db),
) -> MessageResponse:
    app = db.get(MonitoredApplication, application_id)
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    name = app.name
    record_audit_log(
        db,
        user=current_user,
        action="APPLICATION_DELETED",
        resource_type="application",
        resource_id=application_id,
        details=f"Deleted monitored application '{name}'.",
    )
    db.delete(app)
    db.commit()
    return MessageResponse(message=f"Application '{name}' deleted.")


@router.post("/{application_id}/check", response_model=MonitoringResultResponse)
async def trigger_manual_check(
    application_id: int,
    _current_user: User = Depends(require_operator),
    db: Session = Depends(get_db),
) -> MonitoringResultResponse:
    app = db.get(MonitoredApplication, application_id)
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

    result, events = await perform_http_check(db, app)
    await ws_manager.broadcast(
        "monitoring_result",
        {
            "application_id": app.id,
            "application_name": app.name,
            "status": app.status,
            "http_status_code": result.http_status_code,
            "response_time_ms": result.response_time_ms,
            "is_success": result.is_success,
            "error_message": result.error_message,
            "checked_at": result.checked_at.isoformat(),
        },
    )
    for inc in events["created"]:
        await ws_manager.broadcast(
            "incident_created",
            {"id": inc.id, "title": inc.title, "severity": inc.severity, "status": inc.status},
        )
    for inc in events["resolved"]:
        await ws_manager.broadcast(
            "incident_resolved",
            {"id": inc.id, "title": inc.title, "severity": inc.severity, "status": inc.status},
        )
    return MonitoringResultResponse.model_validate(result)
