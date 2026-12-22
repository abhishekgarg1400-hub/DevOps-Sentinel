"""Audit logging helper for recording security and operational actions."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.notification import AuditLog
from app.models.user import User


def record_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str | int = "",
    details: str = "",
    user: User | None = None,
    commit: bool = False,
) -> AuditLog:
    """Create an immutable audit log record."""
    entry = AuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else "system",
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        details=details[:2000],
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry
