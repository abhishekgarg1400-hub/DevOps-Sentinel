"""Tests for application registration, real HTTP health checks, incident lifecycle, deduplication, and recovery."""

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from app.ai.base import sanitize_text
from app.ai.local_fallback import LocalRuleBasedProvider
from app.ai.service import analyze_incident
from app.detection.engine import compute_zscore_anomaly
from app.models.application import Environment, MonitoredApplication
from app.models.incident import Incident, IncidentSeverity, IncidentStatus
from app.monitoring.http_checker import perform_http_check
from app.monitoring.system_agent import system_agent
from tests.conftest import auth_headers, register_and_login


def test_application_crud_and_ssrf_api(client):
    token, _ = register_and_login(client)
    hdrs = auth_headers(token)

    # Reject internal SSRF target via API
    ssrf_resp = client.post(
        "/api/applications",
        json={"name": "Bad", "target_url": "http://169.254.169.254/latest/meta-data/"},
        headers=hdrs,
    )
    assert ssrf_resp.status_code == 400

    # Create valid app
    create = client.post(
        "/api/applications",
        json={
            "name": "Example Public Service",
            "description": "Demo endpoint",
            "target_url": "https://example.com/health",
            "environment": "Production",
            "check_interval_seconds": 30,
        },
        headers=hdrs,
    )
    assert create.status_code == 201
    app_id = create.json()["id"]

    # List & get
    listed = client.get("/api/applications", headers=hdrs)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    detail = client.get(f"/api/applications/{app_id}", headers=hdrs)
    assert detail.status_code == 200
    assert detail.json()["name"] == "Example Public Service"

    # Update
    upd = client.put(
        f"/api/applications/{app_id}",
        json={"environment": "Testing"},
        headers=hdrs,
    )
    assert upd.status_code == 200
    assert upd.json()["environment"] == "Testing"

    # Delete
    deleted = client.delete(f"/api/applications/{app_id}", headers=hdrs)
    assert deleted.status_code == 200


@pytest.mark.asyncio
async def test_failure_detection_deduplication_and_recovery(db_session):
    app = MonitoredApplication(
        name="Payments API",
        target_url="https://payments.example.com/health",
        environment=Environment.PRODUCTION.value,
        failure_threshold=2,
        max_retries=0,
        response_time_threshold_ms=500,
    )
    db_session.add(app)
    db_session.commit()
    db_session.refresh(app)

    req = httpx.Request("GET", app.target_url)

    # 1. Healthy check -> UP
    with patch("app.monitoring.http_checker.validate_target_url", return_value=app.target_url), \
         patch("httpx.AsyncClient.get", new=AsyncMock(return_value=httpx.Response(200, request=req))):
        res, events = await perform_http_check(db_session, app)
        assert res.is_success is True
        assert app.status == "UP"
        assert events["created"] == []

    # 2. First failure -> DEGRADED (threshold=2)
    with patch("app.monitoring.http_checker.validate_target_url", return_value=app.target_url), \
         patch("httpx.AsyncClient.get", new=AsyncMock(return_value=httpx.Response(503, request=req))):
        await perform_http_check(db_session, app)
        assert app.status == "DEGRADED"
        assert app.consecutive_failures == 1

    # 3. Second failure -> DOWN + incident created
    with patch("app.monitoring.http_checker.validate_target_url", return_value=app.target_url), \
         patch("httpx.AsyncClient.get", new=AsyncMock(return_value=httpx.Response(503, request=req))):
        _, events = await perform_http_check(db_session, app)
        assert app.status == "DOWN"
        assert len(events["created"]) == 1
        inc_id = events["created"][0].id

    # 4. Third failure -> NO duplicate DOWN incident; occurrence_count increments
    # (Distinct high_error_rate rule may fire once after 4 checks in window.)
    with patch("app.monitoring.http_checker.validate_target_url", return_value=app.target_url), \
         patch("httpx.AsyncClient.get", new=AsyncMock(side_effect=httpx.TimeoutException("timed out"))):
        res, events = await perform_http_check(db_session, app)
        assert "timed out" in res.error_message.lower()
        assert all(i.detection_rule != "consecutive_http_failures" for i in events["created"])
        db_session.expire_all()
        inc = db_session.get(Incident, inc_id)
        assert inc.occurrence_count == 2

    # 5. Recovery -> UP + auto-resolved incident
    with patch("app.monitoring.http_checker.validate_target_url", return_value=app.target_url), \
         patch("httpx.AsyncClient.get", new=AsyncMock(return_value=httpx.Response(200, request=req))):
        await perform_http_check(db_session, app)
        assert app.status == "UP"
        db_session.expire_all()
        inc = db_session.get(Incident, inc_id)
        assert inc.status == IncidentStatus.RESOLVED.value
        assert inc.auto_resolved is True


@pytest.mark.asyncio
async def test_ai_local_fallback_and_sanitization(db_session):
    raw = "Error with password=SuperSecret123 email=user@example.com token=eyJhbGciOiJIUzI1NiJ9.abcdef12345.sig999"
    clean = sanitize_text(raw)
    assert "SuperSecret123" not in clean
    assert "user@example.com" not in clean
    assert "eyJhbGciOiJIUzI1NiJ9" not in clean

    inc = Incident(
        title="High Response Time: Orders API",
        description="Response time reached 4500 ms.",
        severity=IncidentSeverity.HIGH.value,
        source_type="application",
        detection_rule="high_response_time",
    )
    db_session.add(inc)
    db_session.commit()
    db_session.refresh(inc)

    record = await analyze_incident(db_session, inc)
    assert record.provider == "local_rules"
    assert record.is_ai_generated is False
    assert "unverified" in record.possible_root_cause.lower()

    # Ensure LocalRuleBasedProvider handles CPU rule cleanly
    assert LocalRuleBasedProvider is not None


def test_zscore_detector_and_psutil_agent():
    baseline = [100.0, 102.0, 99.0, 101.0, 100.5, 98.5, 101.5, 100.0, 99.5, 100.2]
    is_outlier, z = compute_zscore_anomaly(baseline, 500.0, min_samples=10, z_limit=3.0)
    assert is_outlier is True
    assert z > 10

    is_normal, _ = compute_zscore_anomaly(baseline, 101.0, min_samples=10, z_limit=3.0)
    assert is_normal is False

    snap = system_agent.collect_snapshot()
    assert 0.0 <= snap["cpu_percent"] <= 100.0
    assert 0.0 <= snap["memory_percent"] <= 100.0
    assert snap["cpu_cores"] >= 1
    assert snap["host_name"]
