"""Analytics, trend series, and CSV report export endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.deps import require_any_role
from app.database.session import get_db
from app.models.incident import Incident
from app.models.metrics import MonitoringResult
from app.models.user import User
from app.schemas.monitoring import AvailabilityPoint
from app.schemas.operations import AnalyticsOverviewResponse
from app.services.analytics_service import (
    compute_analytics_overview,
    compute_timeseries_buckets,
    export_incidents_csv,
    export_monitoring_csv,
    resolve_time_range,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def analytics_overview(
    range_key: str = Query(default="24h", alias="range", pattern="^(24h|7d|30d|custom)$"),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    application_id: int | None = Query(default=None),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> AnalyticsOverviewResponse:
    s, e, label = resolve_time_range(range_key, start_time, end_time)
    data = compute_analytics_overview(
        db, start_time=s, end_time=e, range_label=label, application_id=application_id
    )
    return AnalyticsOverviewResponse(**data)


@router.get("/uptime", response_model=list[AvailabilityPoint])
def analytics_uptime(
    range_key: str = Query(default="24h", alias="range", pattern="^(24h|7d|30d|custom)$"),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    application_id: int | None = Query(default=None),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> list[AvailabilityPoint]:
    s, e, _ = resolve_time_range(range_key, start_time, end_time)
    points = compute_timeseries_buckets(db, start_time=s, end_time=e, application_id=application_id)
    return [AvailabilityPoint(**p) for p in points]


@router.get("/performance", response_model=list[AvailabilityPoint])
def analytics_performance(
    range_key: str = Query(default="24h", alias="range", pattern="^(24h|7d|30d|custom)$"),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    application_id: int | None = Query(default=None),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> list[AvailabilityPoint]:
    s, e, _ = resolve_time_range(range_key, start_time, end_time)
    points = compute_timeseries_buckets(db, start_time=s, end_time=e, application_id=application_id)
    return [AvailabilityPoint(**p) for p in points]


@router.get("/incidents")
def analytics_incidents(
    range_key: str = Query(default="30d", alias="range", pattern="^(24h|7d|30d|custom)$"),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> dict:
    s, e, label = resolve_time_range(range_key, start_time, end_time)
    rows = list(
        db.scalars(
            select(Incident).where(Incident.detected_at >= s, Incident.detected_at <= e)
        )
    )
    by_severity = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    by_status = {"OPEN": 0, "ACKNOWLEDGED": 0, "INVESTIGATING": 0, "RESOLVED": 0}
    for inc in rows:
        by_severity[inc.severity] = by_severity.get(inc.severity, 0) + 1
        by_status[inc.status] = by_status.get(inc.status, 0) + 1
    return {
        "range": label,
        "total": len(rows),
        "by_severity": by_severity,
        "by_status": by_status,
    }


@router.get("/export/incidents.csv")
def export_incidents_report(
    range_key: str = Query(default="30d", alias="range", pattern="^(24h|7d|30d|custom)$"),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> Response:
    s, e, label = resolve_time_range(range_key, start_time, end_time)
    rows = list(
        db.scalars(
            select(Incident)
            .where(Incident.detected_at >= s, Incident.detected_at <= e)
            .order_by(desc(Incident.detected_at))
        )
    )
    csv_data = export_incidents_csv(rows)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="incidents-report-{label}.csv"'},
    )


@router.get("/export/monitoring.csv")
def export_monitoring_report(
    range_key: str = Query(default="24h", alias="range", pattern="^(24h|7d|30d|custom)$"),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    application_id: int | None = Query(default=None),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> Response:
    s, e, label = resolve_time_range(range_key, start_time, end_time)
    q = select(MonitoringResult).where(MonitoringResult.checked_at >= s, MonitoringResult.checked_at <= e)
    if application_id is not None:
        q = q.where(MonitoringResult.application_id == application_id)
    rows = list(db.scalars(q.order_by(desc(MonitoringResult.checked_at)).limit(5000)))
    csv_data = export_monitoring_csv(rows)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="monitoring-report-{label}.csv"'},
    )
