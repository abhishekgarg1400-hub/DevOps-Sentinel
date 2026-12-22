"""Application log viewer and authenticated/API-key ingestion endpoints."""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import require_any_role
from app.core.security import TokenError, decode_access_token
from app.database.session import get_db
from app.models.application import MonitoredApplication
from app.models.log import ApplicationLog
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.operations import LogBatchIngestRequest, LogIngestRequest, LogResponse

router = APIRouter(prefix="/logs", tags=["Logs"])


def _verify_ingest_auth(
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> str:
    """Allow log ingestion via configured X-API-Key OR valid Bearer JWT (operator/admin)."""
    settings = get_settings()
    if x_api_key and settings.log_ingest_api_key and x_api_key == settings.log_ingest_api_key:
        return "api_key"
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        try:
            payload = decode_access_token(token)
            user = db.get(User, int(payload["sub"]))
            if user and user.is_active and user.role in {"admin", "developer"}:
                return user.email
        except TokenError:
            pass
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Provide a valid X-API-Key (LOG_INGEST_API_KEY) or operator Bearer token to ingest logs.",
    )


@router.get("", response_model=PaginatedResponse[LogResponse])
def list_logs(
    level: str | None = Query(default=None),
    application_id: int | None = Query(default=None),
    source: str | None = Query(default=None),
    search: str | None = Query(default=None),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> PaginatedResponse[LogResponse]:
    filters = []
    if level:
        filters.append(ApplicationLog.level == level.upper())
    if application_id is not None:
        filters.append(ApplicationLog.application_id == application_id)
    if source:
        filters.append(ApplicationLog.source.ilike(f"%{source.strip()}%"))
    if search:
        term = f"%{search.strip()}%"
        filters.append(ApplicationLog.message.ilike(term) | ApplicationLog.source.ilike(term))
    if start_time:
        filters.append(ApplicationLog.timestamp >= start_time)
    if end_time:
        filters.append(ApplicationLog.timestamp <= end_time)

    total = db.scalar(select(func.count(ApplicationLog.id)).where(*filters)) or 0
    total_pages = max(math.ceil(total / page_size), 1)
    rows = list(
        db.scalars(
            select(ApplicationLog)
            .options(joinedload(ApplicationLog.application))
            .where(*filters)
            .order_by(desc(ApplicationLog.timestamp))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    items = [
        LogResponse(
            id=r.id,
            application_id=r.application_id,
            application_name=r.application.name if r.application else None,
            source=r.source,
            level=r.level,
            message=r.message,
            metadata_json=r.metadata_json,
            timestamp=r.timestamp,
        )
        for r in rows
    ]
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("/ingest", response_model=LogResponse, status_code=status.HTTP_201_CREATED)
def ingest_log(
    payload: LogIngestRequest,
    _auth_actor: str = Depends(_verify_ingest_auth),
    db: Session = Depends(get_db),
) -> LogResponse:
    app_name: str | None = None
    if payload.application_id is not None:
        app = db.get(MonitoredApplication, payload.application_id)
        if not app:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
        app_name = app.name

    entry = ApplicationLog(
        application_id=payload.application_id,
        source=payload.source.strip(),
        level=payload.level.value,
        message=payload.message,
        metadata_json=json.dumps(payload.metadata, default=str),
        timestamp=payload.timestamp or datetime.now(UTC),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return LogResponse(
        id=entry.id,
        application_id=entry.application_id,
        application_name=app_name,
        source=entry.source,
        level=entry.level,
        message=entry.message,
        metadata_json=entry.metadata_json,
        timestamp=entry.timestamp,
    )


@router.post("/ingest/batch", status_code=status.HTTP_201_CREATED)
def ingest_logs_batch(
    payload: LogBatchIngestRequest,
    _auth_actor: str = Depends(_verify_ingest_auth),
    db: Session = Depends(get_db),
) -> dict:
    count = 0
    for item in payload.logs:
        db.add(
            ApplicationLog(
                application_id=item.application_id,
                source=item.source.strip(),
                level=item.level.value,
                message=item.message,
                metadata_json=json.dumps(item.metadata, default=str),
                timestamp=item.timestamp or datetime.now(UTC),
            )
        )
        count += 1
    db.commit()
    return {"ingested": count}
