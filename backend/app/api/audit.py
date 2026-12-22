"""Audit logs endpoint (Admin only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.deps import require_admin
from app.database.session import get_db
from app.models.notification import AuditLog
from app.models.user import User
from app.schemas.operations import AuditLogResponse

router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get("", response_model=list[AuditLogResponse])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AuditLogResponse]:
    rows = list(db.scalars(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit)))
    return [AuditLogResponse.model_validate(r) for r in rows]
