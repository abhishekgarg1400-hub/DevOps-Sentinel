"""Incident lifecycle management with deduplication, timeline tracking, and auto-recovery."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.incident import (
    Incident,
    IncidentAssignment,
    IncidentSeverity,
    IncidentStatus,
    IncidentTimeline,
)
from app.models.log import ApplicationLog, LogLevel
from app.models.user import User
from app.notifications.service import dispatch_notifications

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = {
    IncidentStatus.OPEN.value,
    IncidentStatus.ACKNOWLEDGED.value,
    IncidentStatus.INVESTIGATING.value,
}


def add_timeline_event(
    db: Session,
    *,
    incident_id: int,
    event_type: str,
    message: str,
    user: User | None = None,
) -> IncidentTimeline:
    entry = IncidentTimeline(
        incident_id=incident_id,
        user_id=user.id if user else None,
        event_type=event_type,
        message=message,
    )
    db.add(entry)
    return entry


def _log_incident_event(
    db: Session,
    *,
    level: str,
    message: str,
    application_id: int | None = None,
) -> None:
    db.add(
        ApplicationLog(
            application_id=application_id,
            source="incident-engine",
            level=level,
            message=message,
        )
    )


def create_or_update_detected_incident(
    db: Session,
    *,
    dedup_key: str,
    title: str,
    description: str,
    severity: IncidentSeverity,
    source_type: str,
    detection_rule: str,
    application_id: int | None = None,
    root_cause: str = "",
    recommended_resolution: str = "",
    notification_type: str = "INCIDENT_DETECTED",
) -> tuple[Incident, bool]:
    """Create a new incident or update an active duplicate instead of spamming duplicates.

    Returns (incident, is_newly_created).
    """
    now = datetime.now(UTC)
    existing = db.scalar(
        select(Incident)
        .where(
            Incident.dedup_key == dedup_key,
            Incident.status.in_(ACTIVE_STATUSES),
        )
        .order_by(Incident.detected_at.desc())
    )

    if existing:
        existing.occurrence_count += 1
        existing.last_seen_at = now
        existing.description = description
        severity_rank = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
        if severity_rank.get(severity.value, 0) > severity_rank.get(existing.severity, 0):
            existing.severity = severity.value
            add_timeline_event(
                db,
                incident_id=existing.id,
                event_type="SEVERITY_ESCALATED",
                message=f"Severity escalated to {severity.value}: {description}",
            )
        elif existing.occurrence_count % 5 == 0:
            add_timeline_event(
                db,
                incident_id=existing.id,
                event_type="RECURRENCE",
                message=f"Condition persists (occurrence #{existing.occurrence_count}).",
            )
        db.commit()
        db.refresh(existing)
        return existing, False

    incident = Incident(
        title=title[:255],
        description=description,
        application_id=application_id,
        source_type=source_type,
        detection_rule=detection_rule,
        dedup_key=dedup_key,
        severity=severity.value,
        status=IncidentStatus.OPEN.value,
        occurrence_count=1,
        root_cause=root_cause,
        recommended_resolution=recommended_resolution,
        detected_at=now,
        last_seen_at=now,
    )
    db.add(incident)
    db.flush()

    add_timeline_event(
        db,
        incident_id=incident.id,
        event_type="DETECTED",
        message=f"Incident automatically detected by rule '{detection_rule}': {description}",
    )
    _log_incident_event(
        db,
        level=LogLevel.CRITICAL.value if severity == IncidentSeverity.CRITICAL else LogLevel.ERROR.value,
        message=f"[{severity.value}] {title} — {description}",
        application_id=application_id,
    )
    db.commit()
    db.refresh(incident)

    dispatch_notifications(
        db,
        notification_type=notification_type,
        severity=severity.value,
        title=title,
        message=description,
        incident_id=incident.id,
        dedup_key=f"inc:{dedup_key}:{incident.id}",
    )
    return incident, True


def resolve_detected_incident(
    db: Session,
    *,
    dedup_key: str,
    recovery_message: str,
    notification_type: str = "APP_RECOVERED",
) -> Incident | None:
    """Automatically resolve an active incident when the underlying condition recovers."""
    incident = db.scalar(
        select(Incident)
        .where(
            Incident.dedup_key == dedup_key,
            Incident.status.in_(ACTIVE_STATUSES),
        )
        .order_by(Incident.detected_at.desc())
    )
    if not incident:
        return None

    now = datetime.now(UTC)
    incident.status = IncidentStatus.RESOLVED.value
    incident.resolved_at = now
    incident.auto_resolved = True
    incident.resolution_notes = recovery_message

    add_timeline_event(
        db,
        incident_id=incident.id,
        event_type="AUTO_RESOLVED",
        message=recovery_message,
    )
    _log_incident_event(
        db,
        level=LogLevel.INFO.value,
        message=f"Auto-resolved incident #{incident.id} ({incident.title}): {recovery_message}",
        application_id=incident.application_id,
    )
    db.commit()
    db.refresh(incident)

    dispatch_notifications(
        db,
        notification_type=notification_type,
        severity="LOW",
        title=f"Recovered: {incident.title}",
        message=recovery_message,
        incident_id=incident.id,
        dedup_key=f"rec:{dedup_key}:{incident.id}",
    )
    return incident


def acknowledge_incident(
    db: Session,
    incident: Incident,
    user: User,
    notes: str = "",
) -> Incident:
    now = datetime.now(UTC)
    incident.status = IncidentStatus.ACKNOWLEDGED.value
    if not incident.acknowledged_at:
        incident.acknowledged_at = now
    msg = f"Incident acknowledged by {user.full_name} ({user.email})."
    if notes:
        msg += f" Notes: {notes}"
    add_timeline_event(db, incident_id=incident.id, event_type="ACKNOWLEDGED", message=msg, user=user)
    db.commit()
    db.refresh(incident)
    return incident


def resolve_incident_manually(
    db: Session,
    incident: Incident,
    user: User,
    notes: str = "",
) -> Incident:
    now = datetime.now(UTC)
    incident.status = IncidentStatus.RESOLVED.value
    if not incident.acknowledged_at:
        incident.acknowledged_at = now
    incident.resolved_at = now
    incident.auto_resolved = False
    if notes:
        incident.resolution_notes = notes
    msg = f"Incident manually resolved by {user.full_name} ({user.email})."
    if notes:
        msg += f" Resolution notes: {notes}"
    add_timeline_event(db, incident_id=incident.id, event_type="RESOLVED", message=msg, user=user)
    db.commit()
    db.refresh(incident)
    return incident


def assign_incident(
    db: Session,
    incident: Incident,
    assignee: User,
    assigned_by: User,
) -> IncidentAssignment:
    existing = db.scalar(
        select(IncidentAssignment).where(
            IncidentAssignment.incident_id == incident.id,
            IncidentAssignment.user_id == assignee.id,
        )
    )
    if existing:
        return existing

    assignment = IncidentAssignment(
        incident_id=incident.id,
        user_id=assignee.id,
        assigned_by_id=assigned_by.id,
    )
    db.add(assignment)
    add_timeline_event(
        db,
        incident_id=incident.id,
        event_type="ASSIGNED",
        message=f"Assigned to {assignee.full_name} ({assignee.email}) by {assigned_by.full_name}.",
        user=assigned_by,
    )
    db.commit()
    db.refresh(assignment)
    return assignment
