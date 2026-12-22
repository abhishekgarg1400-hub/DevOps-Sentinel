"""In-app and optional email notification service with deduplication."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.notification import Notification, UserSettings
from app.models.user import User
from app.notifications.email_sender import send_email_notification

logger = logging.getLogger(__name__)

DEDUP_WINDOW_MINUTES = 15


def get_or_create_user_settings(db: Session, user: User) -> UserSettings:
    """Return a user's settings row, creating sensible defaults if absent."""
    cfg = get_settings()
    existing = db.scalar(select(UserSettings).where(UserSettings.user_id == user.id))
    if existing:
        return existing
    created = UserSettings(
        user_id=user.id,
        cpu_threshold=cfg.default_cpu_threshold,
        memory_threshold=cfg.default_memory_threshold,
        disk_threshold=cfg.default_disk_threshold,
        response_time_threshold_ms=cfg.default_response_time_threshold_ms,
        error_rate_threshold_pct=cfg.default_error_rate_threshold_pct,
        system_collection_interval_seconds=cfg.system_collection_interval_seconds,
        metric_retention_days=cfg.metric_retention_days,
        anomaly_zscore_enabled=cfg.anomaly_zscore_enabled,
        in_app_notifications_enabled=True,
        email_notifications_enabled=False,
        notify_severities="LOW,MEDIUM,HIGH,CRITICAL",
    )
    db.add(created)
    db.commit()
    db.refresh(created)
    return created


def dispatch_notifications(
    db: Session,
    *,
    notification_type: str,
    severity: str,
    title: str,
    message: str,
    incident_id: int | None = None,
    dedup_key: str | None = None,
    send_email: bool = True,
) -> list[Notification]:
    """Create in-app notifications (and optional emails) for all eligible active users."""
    users = list(db.scalars(select(User).where(User.is_active.is_(True))))
    if not users:
        return []

    created: list[Notification] = []
    cutoff = datetime.now(UTC) - timedelta(minutes=DEDUP_WINDOW_MINUTES)
    settings = get_settings()

    for user in users:
        prefs = get_or_create_user_settings(db, user)
        allowed_severities = {s.strip().upper() for s in prefs.notify_severities.split(",") if s.strip()}
        if severity.upper() not in allowed_severities:
            continue

        if dedup_key:
            duplicate = db.scalar(
                select(Notification).where(
                    Notification.user_id == user.id,
                    Notification.dedup_key == dedup_key,
                    Notification.created_at >= cutoff,
                )
            )
            if duplicate:
                continue

        email_sent = False
        email_error: str | None = None
        if send_email and prefs.email_notifications_enabled and settings.smtp_configured:
            email_sent, email_error = send_email_notification(
                to_email=user.email,
                subject=title,
                body=f"{title}\nSeverity: {severity}\n\n{message}\n\n-- DevOps Sentinel",
            )

        if prefs.in_app_notifications_enabled or email_sent:
            notif = Notification(
                user_id=user.id,
                incident_id=incident_id,
                notification_type=notification_type,
                severity=severity.upper(),
                title=title[:255],
                message=message,
                dedup_key=dedup_key,
                is_read=False,
                email_sent=email_sent,
                email_error=email_error,
            )
            db.add(notif)
            created.append(notif)

    if created:
        db.commit()
        for n in created:
            db.refresh(n)
    return created
