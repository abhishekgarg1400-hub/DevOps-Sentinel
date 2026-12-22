"""Tests for log ingestion, analytics honesty, CSV exports, notifications, and Prometheus /metrics."""

from tests.conftest import auth_headers, register_and_login


def test_logs_analytics_notifications_and_csv(client):
    token, _ = register_and_login(client)
    hdrs = auth_headers(token)

    # Empty analytics must NOT fabricate 100% uptime
    empty_ov = client.get("/api/analytics/overview?range=24h", headers=hdrs)
    assert empty_ov.status_code == 200
    assert empty_ov.json()["uptime_pct"] is None
    assert empty_ov.json()["insufficient_data"] is True

    # Log ingestion via API key
    bad_ingest = client.post("/api/logs/ingest", json={"level": "ERROR", "message": "boom"})
    assert bad_ingest.status_code == 401

    ok_ingest = client.post(
        "/api/logs/ingest",
        json={"source": "orders-api", "level": "ERROR", "message": "Database timeout detected"},
        headers={"X-API-Key": "test-ingest-key-xyz"},
    )
    assert ok_ingest.status_code == 201

    logs = client.get("/api/logs?level=ERROR&search=timeout", headers=hdrs)
    assert logs.status_code == 200
    assert logs.json()["total"] == 1

    # Manual incident creates notification
    inc = client.post(
        "/api/incidents",
        json={"title": "Critical API Outage", "description": "Manual verification test", "severity": "CRITICAL"},
        headers=hdrs,
    )
    assert inc.status_code == 201
    inc_id = inc.json()["id"]

    notifs = client.get("/api/notifications", headers=hdrs)
    assert notifs.status_code == 200
    assert len(notifs.json()) >= 1
    nid = notifs.json()[0]["id"]
    assert notifs.json()[0]["is_read"] is False

    read_resp = client.put(f"/api/notifications/{nid}/read", headers=hdrs)
    assert read_resp.status_code == 200
    assert read_resp.json()["is_read"] is True

    # Acknowledge & resolve incident -> MTTA/MTTR calculated
    ack = client.post(f"/api/incidents/{inc_id}/acknowledge", json={"notes": "Investigating"}, headers=hdrs)
    assert ack.status_code == 200
    assert ack.json()["status"] == "ACKNOWLEDGED"

    res = client.post(f"/api/incidents/{inc_id}/resolve", json={"notes": "Fixed pool"}, headers=hdrs)
    assert res.status_code == 200
    assert res.json()["status"] == "RESOLVED"

    ov = client.get("/api/analytics/overview?range=24h", headers=hdrs)
    assert ov.status_code == 200
    assert ov.json()["total_incidents"] == 1
    assert ov.json()["mtta_seconds"] is not None
    assert ov.json()["mttr_seconds"] is not None

    # CSV exports
    inc_csv = client.get("/api/analytics/export/incidents.csv?range=30d", headers=hdrs)
    assert inc_csv.status_code == 200
    assert "Critical API Outage" in inc_csv.text

    # AI analyze via API
    ai_resp = client.post("/api/ai/analyze-incident", json={"incident_id": inc_id}, headers=hdrs)
    assert ai_resp.status_code == 200
    assert ai_resp.json()["provider"] == "local_rules"

    # Health & Prometheus endpoints
    assert client.get("/health").status_code == 200
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "sentinel_host_cpu_percent" in metrics.text
