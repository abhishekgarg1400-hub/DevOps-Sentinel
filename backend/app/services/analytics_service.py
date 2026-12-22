"""Analytics computation service backed strictly by actual database records."""

from __future__ import annotations

import csv
import io
import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.incident import Incident, IncidentStatus
from app.models.metrics import MonitoringResult


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def resolve_time_range(
    range_key: str,
    start: datetime | None = None,
    end: datetime | None = None,
) -> tuple[datetime, datetime, str]:
    now = datetime.now(UTC)
    if start and end:
        return _ensure_utc(start), _ensure_utc(end), "custom"
    if range_key == "7d":
        return now - timedelta(days=7), now, "7d"
    if range_key == "30d":
        return now - timedelta(days=30), now, "30d"
    return now - timedelta(hours=24), now, "24h"


def compute_percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    sorted_vals = sorted(values)
    k = (len(sorted_vals) - 1) * (percentile / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(sorted_vals[int(k)], 2)
    return round(sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f), 2)


def compute_analytics_overview(
    db: Session,
    *,
    start_time: datetime,
    end_time: datetime,
    range_label: str,
    application_id: int | None = None,
) -> dict:
    res_q = select(MonitoringResult).where(
        MonitoringResult.checked_at >= start_time,
        MonitoringResult.checked_at <= end_time,
    )
    inc_q = select(Incident).where(
        Incident.detected_at >= start_time,
        Incident.detected_at <= end_time,
    )
    if application_id is not None:
        res_q = res_q.where(MonitoringResult.application_id == application_id)
        inc_q = inc_q.where(Incident.application_id == application_id)

    results = list(db.scalars(res_q))
    incidents = list(db.scalars(inc_q))

    total_checks = len(results)
    successful_checks = sum(1 for r in results if r.is_success)
    failed_checks = total_checks - successful_checks
    uptime_pct = round((successful_checks / total_checks) * 100.0, 2) if total_checks > 0 else None

    latencies = [r.response_time_ms for r in results if r.response_time_ms is not None]
    avg_rt = round(sum(latencies) / len(latencies), 2) if latencies else None
    p95_rt = compute_percentile(latencies, 95.0)

    ack_durations = [
        (_ensure_utc(i.acknowledged_at) - _ensure_utc(i.detected_at)).total_seconds()
        for i in incidents
        if i.acknowledged_at is not None
    ]
    res_durations = [
        (_ensure_utc(i.resolved_at) - _ensure_utc(i.detected_at)).total_seconds()
        for i in incidents
        if i.resolved_at is not None
    ]
    mtta = round(sum(ack_durations) / len(ack_durations), 1) if ack_durations else None
    mttr = round(sum(res_durations) / len(res_durations), 1) if res_durations else None

    open_incidents = sum(1 for i in incidents if i.status != IncidentStatus.RESOLVED.value)
    critical_incidents = sum(1 for i in incidents if i.severity == "CRITICAL")

    return {
        "range_label": range_label,
        "start_time": start_time,
        "end_time": end_time,
        "uptime_pct": uptime_pct,
        "total_checks": total_checks,
        "successful_checks": successful_checks,
        "failed_checks": failed_checks,
        "avg_response_time_ms": avg_rt,
        "p95_response_time_ms": p95_rt,
        "total_incidents": len(incidents),
        "open_incidents": open_incidents,
        "critical_incidents": critical_incidents,
        "mtta_seconds": mtta,
        "mttr_seconds": mttr,
        "availability_methodology": (
            "Uptime % = (successful HTTP checks / total recorded HTTP checks) × 100 within the selected window. "
            "Returns null when zero checks exist so incomplete history is never reported as 100%."
        ),
        "insufficient_data": total_checks == 0,
    }


def compute_timeseries_buckets(
    db: Session,
    *,
    start_time: datetime,
    end_time: datetime,
    application_id: int | None = None,
) -> list[dict]:
    q = select(MonitoringResult).where(
        MonitoringResult.checked_at >= start_time,
        MonitoringResult.checked_at <= end_time,
    )
    if application_id is not None:
        q = q.where(MonitoringResult.application_id == application_id)
    results = list(db.scalars(q.order_by(MonitoringResult.checked_at.asc())))
    if not results:
        return []

    span_hours = max((end_time - start_time).total_seconds() / 3600.0, 1.0)
    buckets: dict[str, list[MonitoringResult]] = defaultdict(list)
    for r in results:
        ts = _ensure_utc(r.checked_at)
        if span_hours <= 24:
            key = ts.strftime("%Y-%m-%d %H:00")
        else:
            key = ts.strftime("%Y-%m-%d")
        buckets[key].append(r)

    series = []
    for key in sorted(buckets.keys()):
        items = buckets[key]
        total = len(items)
        ok = sum(1 for x in items if x.is_success)
        fail = total - ok
        rts = [x.response_time_ms for x in items if x.response_time_ms is not None]
        series.append(
            {
                "timestamp": key,
                "total_checks": total,
                "successful_checks": ok,
                "failed_checks": fail,
                "uptime_pct": round((ok / total) * 100.0, 2),
                "avg_response_time_ms": round(sum(rts) / len(rts), 2) if rts else None,
                "error_rate_pct": round((fail / total) * 100.0, 2),
            }
        )
    return series


def export_incidents_csv(incidents: list[Incident]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "title",
            "severity",
            "status",
            "source_type",
            "detection_rule",
            "application_id",
            "occurrence_count",
            "auto_resolved",
            "detected_at",
            "acknowledged_at",
            "resolved_at",
            "resolution_notes",
        ]
    )
    for inc in incidents:
        writer.writerow(
            [
                inc.id,
                inc.title,
                inc.severity,
                inc.status,
                inc.source_type,
                inc.detection_rule,
                inc.application_id or "",
                inc.occurrence_count,
                inc.auto_resolved,
                inc.detected_at.isoformat() if inc.detected_at else "",
                inc.acknowledged_at.isoformat() if inc.acknowledged_at else "",
                inc.resolved_at.isoformat() if inc.resolved_at else "",
                inc.resolution_notes,
            ]
        )
    return buffer.getvalue()


def export_monitoring_csv(results: list[MonitoringResult]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "application_id",
            "status",
            "http_status_code",
            "response_time_ms",
            "is_success",
            "attempts",
            "error_message",
            "checked_at",
        ]
    )
    for r in results:
        writer.writerow(
            [
                r.id,
                r.application_id,
                r.status,
                r.http_status_code or "",
                r.response_time_ms if r.response_time_ms is not None else "",
                r.is_success,
                r.attempts,
                r.error_message or "",
                r.checked_at.isoformat() if r.checked_at else "",
            ]
        )
    return buffer.getvalue()
