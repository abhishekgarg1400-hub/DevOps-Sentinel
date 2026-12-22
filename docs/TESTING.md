# Testing & Quality Assurance Guide

## Automated Test Suites

### Backend (`pytest`)
Located in `backend/tests/`:
- `test_auth.py` — Registration, first-user admin role, duplicate email rejection, login/invalid password, JWT protection, refresh token rotation & reuse blocking, logout revocation, RBAC enforcement, weak password rejection.
- `test_ssrf.py` — Blocks loopback, RFC1918 private networks, cloud metadata endpoints, non-HTTP schemes, and embedded credentials; verifies explicit allowlist behavior while keeping metadata IPs unconditionally blocked.
- `test_core_flows.py` — Application CRUD + SSRF API enforcement, HTTP health check state transitions (`UP -> DEGRADED -> DOWN -> UP`), timeout handling, incident deduplication (`occurrence_count` increments without duplicating `down` incidents), auto-recovery, AI secret/PII sanitization, local rule-based fallback, Z-score outlier detection, and real `psutil` collection.
- `test_operations.py` — Honest empty-state analytics (`uptime_pct=None`), API-key-protected log ingestion & search, manual incident lifecycle, notifications read/unread flow, MTTA/MTTR math, CSV report export, AI analysis endpoint, `/health`, and Prometheus `/metrics`.

Run:
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### Frontend (`vitest` + React Testing Library)
Located in `frontend/src/test/app.test.jsx`:
- Status, severity, and incident badge rendering
- Metric cards and retryable error states
- Login form API error handling

Run:
```powershell
cd frontend
npm test
npm run build
```

## Controlled Manual End-to-End Integration Check
1. Set `MONITORING_ALLOWED_HOSTS=127.0.0.1` in `.env`.
2. Start backend (`uvicorn app.main:app --port 8000`) and frontend (`npm run dev`).
3. Start controlled test app: `python scripts/demo_target_app.py` (port `9001`).
4. Register `http://127.0.0.1:9001/health` with `failure_threshold=2`, `check_interval_seconds=10`.
5. Confirm status shows `UP` and live latency chart populates.
6. Call `POST http://127.0.0.1:9001/mode/fail` and wait two check intervals.
7. Confirm app turns `DOWN`, a single deduplicated incident is created, and an unread notification appears.
8. Open Incident Details -> click **Run AI / RCA Analysis** -> verify structured suggestions appear.
9. Call `POST http://127.0.0.1:9001/mode/healthy` -> verify app returns to `UP`, incident auto-resolves, and recovery notification is generated.
