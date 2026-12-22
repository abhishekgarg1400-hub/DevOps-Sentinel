"""Background monitoring scheduler for system metrics, HTTP probes, and retention pruning."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select

from app.core.config import get_settings
from app.database.session import SessionLocal
from app.detection.engine import evaluate_system_metrics
from app.models.application import MonitoredApplication
from app.models.log import ApplicationLog
from app.models.metrics import MonitoringResult, SystemMetric
from app.monitoring.http_checker import perform_http_check
from app.monitoring.system_agent import system_agent
from app.websocket.manager import ws_manager

logger = logging.getLogger(__name__)


class MonitoringScheduler:
    """Async background task runner integrated into FastAPI lifespan."""

    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._running = False
        self._last_system_collection: float = 0.0
        self._last_retention_prune: float = 0.0

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._loop(), name="monitoring-scheduler")
        logger.info("Monitoring background scheduler started.")

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("Monitoring background scheduler stopped.")

    async def _loop(self) -> None:
        settings = get_settings()
        loop = asyncio.get_running_loop()

        # Perform an immediate initial host sample so dashboard has real data right away
        await self._collect_system_once()
        self._last_system_collection = loop.time()

        while self._running:
            try:
                now_mono = loop.time()

                # 1. Host system metrics collection
                if now_mono - self._last_system_collection >= settings.system_collection_interval_seconds:
                    await self._collect_system_once()
                    self._last_system_collection = now_mono

                # 2. Due HTTP application checks
                await self._check_due_applications()

                # 3. Hourly retention cleanup
                if now_mono - self._last_retention_prune >= 3600:
                    self._prune_old_records()
                    self._last_retention_prune = now_mono

            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("Monitoring scheduler tick failed: %s", exc)

            await asyncio.sleep(max(settings.monitoring_tick_seconds, 2))

    async def _collect_system_once(self) -> None:
        db = SessionLocal()
        try:
            metric, snap = system_agent.collect_and_persist(db)
            events = evaluate_system_metrics(db, metric)
            await ws_manager.broadcast(
                "system_metrics",
                {
                    "id": metric.id,
                    "host_name": metric.host_name,
                    "os_info": metric.os_info,
                    "cpu_percent": metric.cpu_percent,
                    "cpu_per_core": snap["cpu_per_core"],
                    "memory_percent": metric.memory_percent,
                    "memory_used_mb": metric.memory_used_mb,
                    "memory_total_mb": metric.memory_total_mb,
                    "disk_percent": metric.disk_percent,
                    "net_send_rate_kbps": metric.net_send_rate_kbps,
                    "net_recv_rate_kbps": metric.net_recv_rate_kbps,
                    "process_count": metric.process_count,
                    "uptime_seconds": metric.uptime_seconds,
                    "collected_at": metric.collected_at.isoformat(),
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
        finally:
            db.close()

    async def _check_due_applications(self) -> None:
        db = SessionLocal()
        try:
            now = datetime.now(UTC)
            apps = list(
                db.scalars(select(MonitoredApplication).where(MonitoredApplication.is_active.is_(True)))
            )
            for app in apps:
                due = True
                if app.last_checked_at is not None:
                    last_ts = app.last_checked_at
                    if last_ts.tzinfo is None:
                        last_ts = last_ts.replace(tzinfo=UTC)
                    due = (now - last_ts).total_seconds() >= app.check_interval_seconds
                if not due:
                    continue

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
        finally:
            db.close()

    def _prune_old_records(self) -> None:
        settings = get_settings()
        db = SessionLocal()
        try:
            metric_cutoff = datetime.now(UTC) - timedelta(days=settings.metric_retention_days)
            log_cutoff = datetime.now(UTC) - timedelta(days=settings.log_retention_days)
            db.execute(delete(MonitoringResult).where(MonitoringResult.checked_at < metric_cutoff))
            db.execute(delete(SystemMetric).where(SystemMetric.collected_at < metric_cutoff))
            db.execute(delete(ApplicationLog).where(ApplicationLog.timestamp < log_cutoff))
            db.commit()
        finally:
            db.close()


monitoring_scheduler = MonitoringScheduler()
