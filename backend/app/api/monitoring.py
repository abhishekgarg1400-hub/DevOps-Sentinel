"""Monitoring overview, live host metrics, and historical metric endpoints."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.deps import require_any_role
from app.database.session import get_db
from app.incidents.service import ACTIVE_STATUSES
from app.models.application import ApplicationStatus, MonitoredApplication
from app.models.incident import Incident
from app.models.metrics import MonitoringResult, SystemMetric
from app.models.user import User
from app.monitoring.system_agent import system_agent
from app.schemas.monitoring import (
    DashboardSummary,
    LiveSystemSnapshot,
    MonitoringResultResponse,
    SystemMetricResponse,
)

router = APIRouter(prefix="/monitoring", tags=["Monitoring"])


@router.get("/overview", response_model=DashboardSummary)
def get_monitoring_overview(
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> DashboardSummary:
    apps = list(db.scalars(select(MonitoredApplication)))
    total_apps = len(apps)
    apps_up = sum(1 for a in apps if a.status == ApplicationStatus.UP.value)
    apps_down = sum(1 for a in apps if a.status == ApplicationStatus.DOWN.value)
    apps_degraded = sum(1 for a in apps if a.status == ApplicationStatus.DEGRADED.value)
    apps_unknown = sum(1 for a in apps if a.status == ApplicationStatus.UNKNOWN.value)

    active_incidents = (
        db.scalar(select(func.count(Incident.id)).where(Incident.status.in_(ACTIVE_STATUSES))) or 0
    )
    critical_incidents = (
        db.scalar(
            select(func.count(Incident.id)).where(
                Incident.status.in_(ACTIVE_STATUSES),
                Incident.severity == "CRITICAL",
            )
        )
        or 0
    )

    since_24h = datetime.now(UTC) - timedelta(hours=24)
    recent_checks = list(
        db.scalars(select(MonitoringResult).where(MonitoringResult.checked_at >= since_24h))
    )
    total_checks_24h = len(recent_checks)
    latencies = [r.response_time_ms for r in recent_checks if r.response_time_ms is not None]
    avg_rt = round(sum(latencies) / len(latencies), 2) if latencies else None
    failed_24h = sum(1 for r in recent_checks if not r.is_success)
    err_rate = round((failed_24h / total_checks_24h) * 100.0, 2) if total_checks_24h > 0 else None

    latest_sys = db.scalar(select(SystemMetric).order_by(desc(SystemMetric.collected_at)).limit(1))

    return DashboardSummary(
        total_applications=total_apps,
        apps_up=apps_up,
        apps_down=apps_down,
        apps_degraded=apps_degraded,
        apps_unknown=apps_unknown,
        active_incidents=active_incidents,
        critical_incidents=critical_incidents,
        avg_response_time_ms=avg_rt,
        error_rate_pct=err_rate,
        total_checks_24h=total_checks_24h,
        host_cpu_percent=latest_sys.cpu_percent if latest_sys else None,
        host_memory_percent=latest_sys.memory_percent if latest_sys else None,
        host_disk_percent=latest_sys.disk_percent if latest_sys else None,
        host_uptime_seconds=latest_sys.uptime_seconds if latest_sys else None,
        host_name=latest_sys.host_name if latest_sys else None,
    )


@router.get("/system", response_model=LiveSystemSnapshot)
def get_live_system_metrics(
    _current_user: User = Depends(require_any_role),
) -> LiveSystemSnapshot:
    snap = system_agent.collect_snapshot()
    return LiveSystemSnapshot(**snap)


@router.get("/history", response_model=list[SystemMetricResponse])
def get_system_history(
    hours: int = Query(default=6, ge=1, le=720),
    limit: int = Query(default=120, ge=10, le=1000),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> list[SystemMetricResponse]:
    since = datetime.now(UTC) - timedelta(hours=hours)
    rows = list(
        db.scalars(
            select(SystemMetric)
            .where(SystemMetric.collected_at >= since)
            .order_by(desc(SystemMetric.collected_at))
            .limit(limit)
        )
    )
    rows.reverse()
    return [SystemMetricResponse.model_validate(r) for r in rows]


@router.get("/applications/{application_id}", response_model=list[MonitoringResultResponse])
def get_application_history(
    application_id: int,
    hours: int = Query(default=24, ge=1, le=720),
    limit: int = Query(default=120, ge=10, le=1000),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> list[MonitoringResultResponse]:
    app = db.get(MonitoredApplication, application_id)
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    since = datetime.now(UTC) - timedelta(hours=hours)
    rows = list(
        db.scalars(
            select(MonitoringResult)
            .where(
                MonitoringResult.application_id == application_id,
                MonitoringResult.checked_at >= since,
            )
            .order_by(desc(MonitoringResult.checked_at))
            .limit(limit)
        )
    )
    rows.reverse()
    return [MonitoringResultResponse.model_validate(r) for r in rows]
