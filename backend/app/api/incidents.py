"""Incident management API endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.core.deps import require_any_role, require_operator
from app.database.session import get_db
from app.incidents.service import (
    acknowledge_incident,
    add_timeline_event,
    assign_incident,
    resolve_incident_manually,
)
from app.models.application import MonitoredApplication
from app.models.incident import Incident, IncidentAssignment, IncidentStatus
from app.models.user import User
from app.notifications.service import dispatch_notifications
from app.schemas.incident import (
    AIAnalysisResponse,
    IncidentActionRequest,
    IncidentAssignmentResponse,
    IncidentAssignRequest,
    IncidentCreateRequest,
    IncidentDetailResponse,
    IncidentResponse,
    IncidentTimelineResponse,
    IncidentUpdateRequest,
)
from app.services.audit_service import record_audit_log
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/incidents", tags=["Incidents"])


def _to_response(inc: Incident) -> IncidentResponse:
    assignments = [
        IncidentAssignmentResponse(
            id=a.id,
            incident_id=a.incident_id,
            user_id=a.user_id,
            user_email=a.user.email if a.user else None,
            user_name=a.user.full_name if a.user else None,
            assigned_by_id=a.assigned_by_id,
            assigned_at=a.assigned_at,
        )
        for a in inc.assignments
    ]
    return IncidentResponse(
        id=inc.id,
        title=inc.title,
        description=inc.description,
        application_id=inc.application_id,
        application_name=inc.application.name if inc.application else "Host System",
        source_type=inc.source_type,
        detection_rule=inc.detection_rule,
        severity=inc.severity,
        status=inc.status,
        occurrence_count=inc.occurrence_count,
        root_cause=inc.root_cause,
        recommended_resolution=inc.recommended_resolution,
        resolution_notes=inc.resolution_notes,
        auto_resolved=inc.auto_resolved,
        detected_at=inc.detected_at,
        acknowledged_at=inc.acknowledged_at,
        resolved_at=inc.resolved_at,
        last_seen_at=inc.last_seen_at,
        updated_at=inc.updated_at,
        assignments=assignments,
    )


def _to_detail_response(inc: Incident) -> IncidentDetailResponse:
    base = _to_response(inc)
    timeline = [
        IncidentTimelineResponse(
            id=t.id,
            incident_id=t.incident_id,
            user_id=t.user_id,
            user_email=t.user.email if t.user else "system",
            event_type=t.event_type,
            message=t.message,
            created_at=t.created_at,
        )
        for t in inc.timeline
    ]
    analyses = [AIAnalysisResponse.model_validate(a) for a in inc.ai_analyses]
    return IncidentDetailResponse(**base.model_dump(), timeline=timeline, ai_analyses=analyses)


def _load_incident(db: Session, incident_id: int) -> Incident:
    inc = db.scalar(
        select(Incident)
        .options(
            joinedload(Incident.application),
            joinedload(Incident.assignments).joinedload(IncidentAssignment.user),
            joinedload(Incident.timeline),
            joinedload(Incident.ai_analyses),
        )
        .where(Incident.id == incident_id)
    )
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return inc


@router.get("", response_model=list[IncidentResponse])
def list_incidents(
    severity: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    application_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> list[IncidentResponse]:
    q = select(Incident).options(
        joinedload(Incident.application),
        joinedload(Incident.assignments).joinedload(IncidentAssignment.user),
    )
    if severity:
        q = q.where(Incident.severity == severity.upper())
    if status_filter:
        q = q.where(Incident.status == status_filter.upper())
    if application_id is not None:
        q = q.where(Incident.application_id == application_id)
    if search:
        term = f"%{search.strip()}%"
        q = q.where(Incident.title.ilike(term) | Incident.description.ilike(term))
    rows = list(db.scalars(q.order_by(desc(Incident.detected_at)).limit(limit)).unique())
    return [_to_response(inc) for inc in rows]


@router.post("", response_model=IncidentDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_manual_incident(
    payload: IncidentCreateRequest,
    current_user: User = Depends(require_operator),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    if payload.application_id is not None and not db.get(MonitoredApplication, payload.application_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced application not found.")

    now = datetime.now(UTC)
    inc = Incident(
        title=payload.title.strip(),
        description=payload.description.strip(),
        application_id=payload.application_id,
        source_type="manual",
        detection_rule="manual",
        severity=payload.severity.value,
        status=IncidentStatus.OPEN.value,
        root_cause=payload.root_cause.strip(),
        recommended_resolution=payload.recommended_resolution.strip(),
        detected_at=now,
        last_seen_at=now,
        created_by_id=current_user.id,
    )
    db.add(inc)
    db.flush()
    add_timeline_event(
        db,
        incident_id=inc.id,
        event_type="CREATED_MANUALLY",
        message=f"Incident created manually by {current_user.full_name}.",
        user=current_user,
    )
    record_audit_log(
        db,
        user=current_user,
        action="INCIDENT_CREATED",
        resource_type="incident",
        resource_id=inc.id,
        details=f"Manual incident '{inc.title}' ({inc.severity}).",
    )
    db.commit()

    dispatch_notifications(
        db,
        notification_type="CRITICAL_INCIDENT" if inc.severity == "CRITICAL" else "INCIDENT_DETECTED",
        severity=inc.severity,
        title=inc.title,
        message=inc.description,
        incident_id=inc.id,
    )
    await ws_manager.broadcast(
        "incident_created",
        {"id": inc.id, "title": inc.title, "severity": inc.severity, "status": inc.status},
    )
    return _to_detail_response(_load_incident(db, inc.id))


@router.get("/{incident_id}", response_model=IncidentDetailResponse)
def get_incident(
    incident_id: int,
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    return _to_detail_response(_load_incident(db, incident_id))


@router.put("/{incident_id}", response_model=IncidentDetailResponse)
def update_incident(
    incident_id: int,
    payload: IncidentUpdateRequest,
    current_user: User = Depends(require_operator),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    inc = db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    notes: list[str] = []
    if payload.title is not None:
        inc.title = payload.title.strip()
        notes.append("title")
    if payload.description is not None:
        inc.description = payload.description.strip()
        notes.append("description")
    if payload.severity is not None:
        inc.severity = payload.severity.value
        notes.append(f"severity={payload.severity.value}")
    if payload.status is not None:
        inc.status = payload.status.value
        now = datetime.now(UTC)
        if payload.status == IncidentStatus.ACKNOWLEDGED and not inc.acknowledged_at:
            inc.acknowledged_at = now
        if payload.status == IncidentStatus.RESOLVED and not inc.resolved_at:
            inc.resolved_at = now
        notes.append(f"status={payload.status.value}")
    if payload.root_cause is not None:
        inc.root_cause = payload.root_cause.strip()
        notes.append("root_cause")
    if payload.recommended_resolution is not None:
        inc.recommended_resolution = payload.recommended_resolution.strip()
        notes.append("recommended_resolution")
    if payload.resolution_notes is not None:
        inc.resolution_notes = payload.resolution_notes.strip()
        notes.append("resolution_notes")

    add_timeline_event(
        db,
        incident_id=inc.id,
        event_type="UPDATED",
        message=f"Updated by {current_user.full_name}: {', '.join(notes) or 'no changes'}.",
        user=current_user,
    )
    db.commit()
    return _to_detail_response(_load_incident(db, inc.id))


@router.post("/{incident_id}/acknowledge", response_model=IncidentDetailResponse)
async def ack_incident(
    incident_id: int,
    payload: IncidentActionRequest = IncidentActionRequest(),
    current_user: User = Depends(require_operator),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    inc = db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    acknowledge_incident(db, inc, current_user, payload.notes)
    await ws_manager.broadcast(
        "incident_updated",
        {"id": inc.id, "title": inc.title, "severity": inc.severity, "status": inc.status},
    )
    return _to_detail_response(_load_incident(db, inc.id))


@router.post("/{incident_id}/resolve", response_model=IncidentDetailResponse)
async def resolve_incident(
    incident_id: int,
    payload: IncidentActionRequest = IncidentActionRequest(),
    current_user: User = Depends(require_operator),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    inc = db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    resolve_incident_manually(db, inc, current_user, payload.notes)
    await ws_manager.broadcast(
        "incident_resolved",
        {"id": inc.id, "title": inc.title, "severity": inc.severity, "status": inc.status},
    )
    return _to_detail_response(_load_incident(db, inc.id))


@router.post("/{incident_id}/assign", response_model=IncidentDetailResponse)
def assign_incident_endpoint(
    incident_id: int,
    payload: IncidentAssignRequest,
    current_user: User = Depends(require_operator),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    inc = db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    assignee = db.get(User, payload.user_id)
    if not assignee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignee user not found.")
    assign_incident(db, inc, assignee, current_user)
    return _to_detail_response(_load_incident(db, inc.id))
