"""Real HTTP health-check monitoring engine with SSRF protection, timeouts, and retries."""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime

import httpx
from sqlalchemy.orm import Session

from app.core.ssrf import SSRFValidationError, validate_target_url
from app.detection.engine import evaluate_application_check
from app.models.application import ApplicationStatus, MonitoredApplication
from app.models.metrics import MonitoringResult
from app.monitoring.prometheus_metrics import record_http_check_metric

logger = logging.getLogger(__name__)


def _parse_expected_codes(raw: str) -> set[int]:
    codes: set[int] = set()
    for part in raw.split(","):
        p = part.strip()
        if p.isdigit():
            codes.add(int(p))
    return codes or {200, 201, 204, 301, 302}


async def perform_http_check(
    db: Session,
    app: MonitoredApplication,
) -> tuple[MonitoringResult, dict]:
    """Send a real HTTP GET request to the application, persist result, and run detection."""
    now = datetime.now(UTC)
    expected_codes = _parse_expected_codes(app.expected_status_codes)

    http_status_code: int | None = None
    response_time_ms: float | None = None
    is_success = False
    error_message: str | None = None
    attempts = 0

    try:
        safe_url = validate_target_url(app.target_url, resolve_dns=True)
    except SSRFValidationError as exc:
        error_message = f"Blocked by SSRF policy: {exc}"
        attempts = 1
        safe_url = ""

    if safe_url:
        max_attempts = max(app.max_retries, 0) + 1
        timeout = httpx.Timeout(timeout=float(app.timeout_seconds))
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=False,
            headers={"User-Agent": "DevOps-Sentinel-Monitor/1.0"},
        ) as client:
            for attempt in range(1, max_attempts + 1):
                attempts = attempt
                start = time.perf_counter()
                try:
                    response = await client.get(safe_url)
                    elapsed_ms = (time.perf_counter() - start) * 1000.0
                    http_status_code = response.status_code
                    response_time_ms = round(elapsed_ms, 2)
                    if response.status_code in expected_codes:
                        is_success = True
                        error_message = None
                        break
                    error_message = (
                        f"Unexpected HTTP status {response.status_code} "
                        f"(expected: {app.expected_status_codes})"
                    )
                except httpx.TimeoutException:
                    response_time_ms = round((time.perf_counter() - start) * 1000.0, 2)
                    error_message = f"Request timed out after {app.timeout_seconds}s"
                except httpx.ConnectError as exc:
                    error_message = f"Connection failed: {exc}"
                except httpx.RequestError as exc:
                    error_message = f"HTTP request error: {exc}"

    # Determine application status transitions
    if is_success:
        app.consecutive_failures = 0
        app.consecutive_successes += 1
        if response_time_ms is not None and response_time_ms > app.response_time_threshold_ms:
            new_status = ApplicationStatus.DEGRADED.value
        else:
            new_status = ApplicationStatus.UP.value
    else:
        app.consecutive_successes = 0
        app.consecutive_failures += 1
        if app.consecutive_failures >= app.failure_threshold:
            new_status = ApplicationStatus.DOWN.value
        else:
            new_status = ApplicationStatus.DEGRADED.value

    app.status = new_status
    app.last_status_code = http_status_code
    app.last_response_time_ms = response_time_ms
    app.last_error_message = error_message
    app.last_checked_at = now

    result = MonitoringResult(
        application_id=app.id,
        status=new_status,
        http_status_code=http_status_code,
        response_time_ms=response_time_ms,
        is_success=is_success,
        error_message=error_message,
        attempts=attempts,
        checked_at=now,
    )
    db.add(result)
    db.commit()
    db.refresh(result)
    db.refresh(app)

    record_http_check_metric(
        app_id=app.id,
        app_name=app.name,
        environment=app.environment,
        status=new_status,
        response_time_ms=response_time_ms,
        is_success=is_success,
    )

    detection_events = evaluate_application_check(db, app, result)
    return result, detection_events
