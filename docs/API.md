# DevOps Sentinel — API Reference

Interactive OpenAPI / Swagger UI is served live at `GET /docs` and ReDoc at `GET /redoc`.

## Authentication (`/api/auth`)
- `POST /api/auth/register` — Register account (first user becomes `admin`, others default to `developer`). Returns JWT access token + opaque refresh token.
- `POST /api/auth/login` — Authenticate with email/password.
- `POST /api/auth/refresh` — Rotate a valid refresh token for a new token pair.
- `POST /api/auth/logout` — Revoke refresh token(s).
- `GET /api/auth/me` — Fetch current authenticated profile.
- `PUT /api/auth/me` — Update display name or change password (revokes active refresh tokens on password change).

## Users & Audit (`/api/users`, `/api/audit`)
- `GET /api/users` — List users (used for incident assignment).
- `PUT /api/users/{user_id}` — Admin only: update user role or activation status.
- `GET /api/audit` — Admin only: inspect immutable security/operational audit trail.

## Applications (`/api/applications`)
- `GET /api/applications` — List monitored apps (filters: `environment`, `status`, `search`).
- `POST /api/applications` — Admin/Developer: register HTTP target (SSRF-validated).
- `GET /api/applications/{id}` — Retrieve application details and incident counts.
- `PUT /api/applications/{id}` — Admin/Developer: update monitoring config.
- `DELETE /api/applications/{id}` — Admin/Developer: remove application and cascading history.
- `POST /api/applications/{id}/check` — Admin/Developer: run an immediate real HTTP probe.

## Monitoring (`/api/monitoring`)
- `GET /api/monitoring/overview` — Live dashboard summary KPIs.
- `GET /api/monitoring/system` — Real-time `psutil` host snapshot (with explicit scope note).
- `GET /api/monitoring/history?hours=6&limit=120` — Historical host metrics.
- `GET /api/monitoring/applications/{id}?hours=24&limit=120` — Historical HTTP check results.

## Incidents (`/api/incidents`)
- `GET /api/incidents` — Search/filter incidents (`severity`, `status`, `application_id`, `search`).
- `POST /api/incidents` — Admin/Developer: create manual incident for testing/tracking.
- `GET /api/incidents/{id}` — Full detail including timeline, assignments, and AI analyses.
- `PUT /api/incidents/{id}` — Admin/Developer: update fields.
- `POST /api/incidents/{id}/acknowledge` — Acknowledge incident (starts MTTA measurement).
- `POST /api/incidents/{id}/resolve` — Manually resolve incident (records MTTR).
- `POST /api/incidents/{id}/assign` — Assign a responder.

## AI Root Cause Analysis (`/api/ai`)
- `POST /api/ai/analyze-incident` — Run sanitized analysis (Gemini when configured, otherwise local rule-based fallback; pass `force_local: true` to run local engine explicitly).
- `GET /api/ai/history?incident_id=` — Retrieve analysis history.

## Logs (`/api/logs`)
- `GET /api/logs` — Paginated search (`level`, `application_id`, `source`, `search`, `start_time`, `end_time`, `page`, `page_size`).
- `POST /api/logs/ingest` — Ingest single log (requires `X-API-Key` matching `LOG_INGEST_API_KEY` or operator Bearer token).
- `POST /api/logs/ingest/batch` — Ingest batch of up to 200 log entries.

## Analytics & Exports (`/api/analytics`)
- `GET /api/analytics/overview?range=24h|7d|30d|custom` — Uptime %, latency avg/P95, incident totals, MTTA, MTTR.
- `GET /api/analytics/uptime` — Bucketed availability & latency time series.
- `GET /api/analytics/performance` — Bucketed performance series.
- `GET /api/analytics/incidents` — Counts grouped by severity & status.
- `GET /api/analytics/export/incidents.csv` — Downloadable CSV report.
- `GET /api/analytics/export/monitoring.csv` — Downloadable CSV report.

## Notifications & Settings
- `GET /api/notifications` (`unread_only=true|false`)
- `GET /api/notifications/unread-count`
- `PUT /api/notifications/{id}/read`
- `POST /api/notifications/mark-all-read`
- `GET /api/settings`, `PUT /api/settings`

## Health, Prometheus & WebSocket
- `GET /health` — Service health probe.
- `GET /metrics` — Prometheus exposition metrics (when `PROMETHEUS_ENABLED=true`).
- `WS /ws/dashboard?token=<JWT>` — Authenticated real-time event stream emitting `system_metrics`, `monitoring_result`, `incident_created`, `incident_updated`, and `incident_resolved`.
