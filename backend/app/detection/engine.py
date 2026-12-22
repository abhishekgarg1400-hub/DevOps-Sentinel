"""Anomaly and failure detection engine.

Combines:
1. Deterministic configurable threshold checks (CPU, Memory, Disk, Latency, Error Rate).
2. Application unavailability & consecutive HTTP failure-streak rules.
3. Optional rolling Z-score statistical outlier detector (explicitly NOT labeled ML).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.incidents.service import create_or_update_detected_incident, resolve_detected_incident
from app.models.application import ApplicationStatus, MonitoredApplication
from app.models.incident import Incident, IncidentSeverity
from app.models.metrics import MonitoringResult, SystemMetric
from app.models.notification import UserSettings

logger = logging.getLogger(__name__)


@dataclass
class ActiveThresholds:
    cpu_threshold: float
    memory_threshold: float
    disk_threshold: float
    response_time_threshold_ms: float
    error_rate_threshold_pct: float
    anomaly_zscore_enabled: bool


def load_active_thresholds(db: Session) -> ActiveThresholds:
    """Load thresholds from the latest updated user_settings row, falling back to env defaults."""
    cfg = get_settings()
    settings_row = db.scalar(select(UserSettings).order_by(desc(UserSettings.updated_at)).limit(1))
    if settings_row:
        return ActiveThresholds(
            cpu_threshold=settings_row.cpu_threshold,
            memory_threshold=settings_row.memory_threshold,
            disk_threshold=settings_row.disk_threshold,
            response_time_threshold_ms=settings_row.response_time_threshold_ms,
            error_rate_threshold_pct=settings_row.error_rate_threshold_pct,
            anomaly_zscore_enabled=settings_row.anomaly_zscore_enabled,
        )
    return ActiveThresholds(
        cpu_threshold=cfg.default_cpu_threshold,
        memory_threshold=cfg.default_memory_threshold,
        disk_threshold=cfg.default_disk_threshold,
        response_time_threshold_ms=cfg.default_response_time_threshold_ms,
        error_rate_threshold_pct=cfg.default_error_rate_threshold_pct,
        anomaly_zscore_enabled=cfg.anomaly_zscore_enabled,
    )


def compute_zscore_anomaly(values: list[float], latest: float, min_samples: int = 10, z_limit: float = 3.0) -> tuple[bool, float]:
    """Check whether `latest` exceeds `mean + z_limit * std` over historical `values`.

    Simple statistical control check (not a machine learning model).
    """
    if len(values) < min_samples:
        return False, 0.0
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    std = math.sqrt(variance)
    if std < 1e-6:
        return False, 0.0
    z_score = (latest - mean) / std
    return z_score >= z_limit, round(z_score, 2)


def evaluate_application_check(
    db: Session,
    app: MonitoredApplication,
    result: MonitoringResult,
) -> dict[str, list[Incident]]:
    """Run failure, latency, error-rate, and statistical anomaly rules after an HTTP check."""
    thresholds = load_active_thresholds(db)
    created: list[Incident] = []
    resolved: list[Incident] = []

    down_key = f"app:{app.id}:down"
    latency_key = f"app:{app.id}:high_latency"
    err_rate_key = f"app:{app.id}:high_error_rate"
    zscore_key = f"app:{app.id}:latency_anomaly"

    # 1. Application unavailable / repeated failures
    if not result.is_success:
        if app.consecutive_failures >= app.failure_threshold:
            inc, is_new = create_or_update_detected_incident(
                db,
                dedup_key=down_key,
                title=f"Application DOWN: {app.name}",
                description=(
                    f"{app.name} ({app.target_url}) failed {app.consecutive_failures} consecutive "
                    f"health checks. Latest status: {result.http_status_code or 'No response'}. "
                    f"Error: {result.error_message or 'Unknown error'}."
                ),
                severity=IncidentSeverity.CRITICAL if app.environment == "Production" else IncidentSeverity.HIGH,
                source_type="application",
                detection_rule="consecutive_http_failures",
                application_id=app.id,
                root_cause="Pending investigation — could be service crash, network error, DNS issue, or upstream timeout.",
                recommended_resolution="Check target service health, recent deployments, firewall/DNS settings, and application logs.",
                notification_type="APP_DOWN",
            )
            if is_new:
                created.append(inc)
    else:
        # Recover down incident on successful health check
        rec = resolve_detected_incident(
            db,
            dedup_key=down_key,
            recovery_message=(
                f"{app.name} recovered with HTTP {result.http_status_code} "
                f"in {result.response_time_ms:.1f} ms."
            ),
            notification_type="APP_RECOVERED",
        )
        if rec:
            resolved.append(rec)

    # 2. High response time (threshold check)
    latency_limit = min(app.response_time_threshold_ms, thresholds.response_time_threshold_ms)
    if result.is_success and result.response_time_ms is not None:
        if result.response_time_ms > latency_limit:
            sev = IncidentSeverity.HIGH if result.response_time_ms > latency_limit * 2 else IncidentSeverity.MEDIUM
            inc, is_new = create_or_update_detected_incident(
                db,
                dedup_key=latency_key,
                title=f"High Response Time: {app.name}",
                description=(
                    f"{app.name} responded in {result.response_time_ms:.1f} ms, exceeding the "
                    f"configured threshold of {latency_limit:.0f} ms."
                ),
                severity=sev,
                source_type="application",
                detection_rule="high_response_time",
                application_id=app.id,
                root_cause="Possible causes include slow database queries, resource contention, or network latency.",
                recommended_resolution="Inspect application logs, check CPU/memory saturation, and profile slow endpoints or DB queries.",
                notification_type="HIGH_RESPONSE_TIME",
            )
            if is_new:
                created.append(inc)
        else:
            rec = resolve_detected_incident(
                db,
                dedup_key=latency_key,
                recovery_message=(
                    f"{app.name} response time returned to normal ({result.response_time_ms:.1f} ms <= {latency_limit:.0f} ms)."
                ),
                notification_type="APP_RECOVERED",
            )
            if rec:
                resolved.append(rec)

        # 3. Optional rolling Z-score latency spike detection
        if thresholds.anomaly_zscore_enabled:
            hist_rows = list(
                db.scalars(
                    select(MonitoringResult.response_time_ms)
                    .where(
                        MonitoringResult.application_id == app.id,
                        MonitoringResult.id != result.id,
                        MonitoringResult.is_success.is_(True),
                        MonitoringResult.response_time_ms.is_not(None),
                    )
                    .order_by(desc(MonitoringResult.checked_at))
                    .limit(30)
                )
            )
            is_outlier, z_score = compute_zscore_anomaly(hist_rows, result.response_time_ms, min_samples=10, z_limit=3.5)
            if is_outlier and result.response_time_ms > 250:
                inc, is_new = create_or_update_detected_incident(
                    db,
                    dedup_key=zscore_key,
                    title=f"Latency Anomaly (Z-Score): {app.name}",
                    description=(
                        f"{app.name} latency spiked to {result.response_time_ms:.1f} ms "
                        f"(statistical Z-score={z_score} vs last {len(hist_rows)} samples)."
                    ),
                    severity=IncidentSeverity.MEDIUM,
                    source_type="application",
                    detection_rule="rolling_zscore_latency",
                    application_id=app.id,
                    root_cause="Statistical outlier detected relative to recent baseline response times.",
                    recommended_resolution="Compare recent deployments, traffic volume, and downstream dependencies.",
                    notification_type="HIGH_RESPONSE_TIME",
                )
                if is_new:
                    created.append(inc)
            elif not is_outlier:
                rec = resolve_detected_incident(
                    db,
                    dedup_key=zscore_key,
                    recovery_message=f"{app.name} response time returned within statistical baseline ({result.response_time_ms:.1f} ms).",
                    notification_type="APP_RECOVERED",
                )
                if rec:
                    resolved.append(rec)

    # 4. Abnormal increase in error rate over recent 15-minute window
    window_start = datetime.now(UTC) - timedelta(minutes=15)
    recent_checks = list(
        db.scalars(
            select(MonitoringResult.is_success).where(
                MonitoringResult.application_id == app.id,
                MonitoringResult.checked_at >= window_start,
            )
        )
    )
    if len(recent_checks) >= 4:
        failures = sum(1 for ok in recent_checks if not ok)
        error_rate_pct = (failures / len(recent_checks)) * 100.0
        if error_rate_pct >= thresholds.error_rate_threshold_pct and app.status != ApplicationStatus.UP.value:
            inc, is_new = create_or_update_detected_incident(
                db,
                dedup_key=err_rate_key,
                title=f"Elevated Error Rate: {app.name}",
                description=(
                    f"{app.name} error rate reached {error_rate_pct:.1f}% "
                    f"({failures}/{len(recent_checks)} failed checks in the last 15 minutes), "
                    f"exceeding threshold {thresholds.error_rate_threshold_pct:.0f}%."
                ),
                severity=IncidentSeverity.HIGH if error_rate_pct >= 50 else IncidentSeverity.MEDIUM,
                source_type="application",
                detection_rule="high_error_rate",
                application_id=app.id,
                root_cause="Repeated monitoring probe errors inside the rolling 15-minute window.",
                recommended_resolution="Review recent error logs and check upstream service stability.",
                notification_type="APP_DOWN",
            )
            if is_new:
                created.append(inc)
        elif error_rate_pct < thresholds.error_rate_threshold_pct:
            rec = resolve_detected_incident(
                db,
                dedup_key=err_rate_key,
                recovery_message=(
                    f"{app.name} error rate decreased to {error_rate_pct:.1f}% "
                    f"(below {thresholds.error_rate_threshold_pct:.0f}% threshold)."
                ),
                notification_type="APP_RECOVERED",
            )
            if rec:
                resolved.append(rec)

    return {"created": created, "resolved": resolved}


def evaluate_system_metrics(db: Session, metric: SystemMetric) -> dict[str, list[Incident]]:
    """Run threshold checks on host CPU, memory, and disk usage."""
    thresholds = load_active_thresholds(db)
    created: list[Incident] = []
    resolved: list[Incident] = []

    checks = [
        (
            f"system:{metric.host_name}:cpu",
            metric.cpu_percent,
            thresholds.cpu_threshold,
            "High Host CPU Usage",
            "HIGH_CPU",
            "high_cpu_usage",
            "%",
            IncidentSeverity.CRITICAL if metric.cpu_percent >= 95 else IncidentSeverity.HIGH,
        ),
        (
            f"system:{metric.host_name}:memory",
            metric.memory_percent,
            thresholds.memory_threshold,
            "High Host Memory Usage",
            "HIGH_MEMORY",
            "high_memory_usage",
            "%",
            IncidentSeverity.CRITICAL if metric.memory_percent >= 95 else IncidentSeverity.HIGH,
        ),
        (
            f"system:{metric.host_name}:disk",
            metric.disk_percent,
            thresholds.disk_threshold,
            "High Host Disk Usage",
            "HIGH_DISK",
            "high_disk_usage",
            "%",
            IncidentSeverity.CRITICAL if metric.disk_percent >= 96 else IncidentSeverity.HIGH,
        ),
    ]

    for dedup_key, value, limit, title, notif_type, rule, unit, sev in checks:
        if value >= limit:
            inc, is_new = create_or_update_detected_incident(
                db,
                dedup_key=dedup_key,
                title=f"{title} ({metric.host_name})",
                description=(
                    f"Monitoring host '{metric.host_name}' reported {value:.1f}{unit}, "
                    f"exceeding the configured threshold of {limit:.0f}{unit}."
                ),
                severity=sev,
                source_type="system",
                detection_rule=rule,
                application_id=None,
                root_cause=f"Host resource utilization reached {value:.1f}{unit}.",
                recommended_resolution="Inspect top running processes, free unused resources, or consider scaling host capacity.",
                notification_type=notif_type,
            )
            if is_new:
                created.append(inc)
        elif value < max(limit - 5.0, 0.0):
            rec = resolve_detected_incident(
                db,
                dedup_key=dedup_key,
                recovery_message=(
                    f"Monitoring host '{metric.host_name}' metric returned to {value:.1f}{unit} "
                    f"(below recovery threshold {max(limit - 5.0, 0.0):.0f}{unit})."
                ),
                notification_type="APP_RECOVERED",
            )
            if rec:
                resolved.append(rec)

    return {"created": created, "resolved": resolved}
