# DevOps Sentinel

**AI-Powered Application Monitoring, Failure Detection & Incident Management Platform**

DevOps Sentinel is a full-stack, real-time monitoring and incident management platform designed for engineering teams to observe application availability, host resource telemetry, detect failures/anomalies, manage incidents with deduplication and recovery detection, inspect logs, analyze root causes with optional Gemini AI (plus deterministic local rule fallback), and export operational reports.

> **Honest Telemetry Guarantee:** DevOps Sentinel never uses hardcoded dashboard numbers. Host metrics come from real `psutil` readings strictly on the machine running the monitoring agent (clearly labeled by hostname). Application metrics come from real HTTP probes. Uptime returns `null` / "Insufficient Data" when no checks exist in the requested window.

---

## Features

- **Authentication & RBAC Security**: Argon2id password hashing, JWT access tokens, database-backed refresh token rotation & revocation, role-based access control (`admin`, `developer`, `viewer`), and immutable audit logs.
- **Application HTTP Monitoring**: Register HTTP/HTTPS endpoints with configurable intervals, timeouts, retry counts, expected status codes, latency thresholds, and **SSRF protection** (blocks loopback, private RFC1918, and cloud metadata IPs by default).
- **Host System Resource Monitoring (`psutil`)**: Real-time CPU (overall + per-core), RAM, Disk, Network throughput (KB/s deltas), OS info, boot time, uptime, and process count.
- **Real-Time Dashboard (WebSockets + Recharts)**: Dark SaaS UI with 8 live KPI cards, 6 interactive time-series charts, live WebSocket stream status with exponential-backoff reconnection, loading/empty/error states, and responsive mobile/tablet/desktop layouts.
- **Anomaly & Failure Detection Engine**: Configurable thresholds for CPU, Memory, Disk, Latency, and rolling 15-minute Error Rate; consecutive failure-streak detection; plus an optional rolling **Z-score statistical outlier detector** (transparently labeled as statistical control, not ML).
- **Incident Management**: Automatic incident creation with `dedup_key` deduplication (increments occurrence count instead of spamming duplicates), severity escalation, acknowledgement, assignment, resolution notes, manual incident creation, full timeline, and automatic recovery detection.
- **AI-Assisted Root Cause Analysis**: Provider-independent interface supporting optional **Google Gemini API** (`GEMINI_API_KEY`) with prompt secret/PII sanitization and automatic fallback to a deterministic **local rule-based engine**. Outputs are clearly labeled as AI-generated or rule-based hypotheses.
- **Notifications**: Deduplicated in-app notifications with unread badge + optional configurable SMTP email delivery.
- **Log Management**: Paginated, searchable log viewer with API-key / JWT ingestion endpoint (`POST /api/logs/ingest` & `/batch`) for authorized external services.
- **Analytics & CSV Export**: Uptime %, average & P95 latency, MTTA, MTTR, severity/status breakdowns across 24h / 7d / 30d windows, and downloadable CSV reports.
- **Prometheus & Grafana (Optional)**: Built-in `/metrics` exposition endpoint, `prometheus.yml`, and provisioned Grafana dashboard under Docker Compose `--profile observability`.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, Vite 6, JavaScript, Tailwind CSS 3, Recharts, React Router 7, Axios, Lucide React |
| Backend | Python 3.12, FastAPI 0.115, Pydantic v2, SQLAlchemy 2.0, Uvicorn, WebSockets, HTTPX |
| Database | PostgreSQL 16 (primary / Docker) & SQLite (zero-config dev fallback), Alembic 1.15 migrations |
| Monitoring | `psutil`, Prometheus client (`prometheus-client`), Grafana (optional) |
| Security | Argon2id (`pwdlib[argon2]`), JWT (`python-jose`), SSRF guard |
| Testing & CI | Pytest + pytest-asyncio, Ruff, Vitest + React Testing Library, GitHub Actions |
| Containers | Docker, Docker Compose, Nginx |

---

## Architecture & Design Docs

- [System Architecture, ER Diagram, Sequence & Use-Case Diagrams](docs/ARCHITECTURE.md)
- [REST & WebSocket API Reference](docs/API.md)
- [Testing & Verification Guide](docs/TESTING.md)

---

## Quick Start (Local Development)

### 1. Configure Environment
```powershell
Copy-Item .env.example .env
```
Review `.env` and set a strong `JWT_SECRET_KEY`.  
Optional: set `GEMINI_API_KEY` for live Gemini AI root cause analysis, or leave it blank to use the built-in local rule engine.

### 2. Start Backend (FastAPI + Python 3.12)
```powershell
cd backend
uv venv --python 3.12 .venv
uv pip install --link-mode=copy --python .venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```
- Interactive Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`
- Prometheus metrics: `http://127.0.0.1:8000/metrics`

### 3. Start Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` and create your first account (**automatically assigned Administrator**).

### 4. Demo Live Failure & Recovery (Optional Controlled Target)
To safely test outage detection, incident deduplication, and automatic recovery locally:
1. Set `MONITORING_ALLOWED_HOSTS=127.0.0.1` in `.env` and restart the backend.
2. Run the controlled demo service:
   ```powershell
   backend\.venv\Scripts\python.exe scripts\demo_target_app.py
   ```
3. Register `http://127.0.0.1:9001/health` in DevOps Sentinel (`failure_threshold=2`).
4. Trigger failure & recovery:
   - Outage: `Invoke-RestMethod -Method Post http://127.0.0.1:9001/mode/fail`
   - Slow (DEGRADED): `Invoke-RestMethod -Method Post http://127.0.0.1:9001/mode/slow`
   - Recover: `Invoke-RestMethod -Method Post http://127.0.0.1:9001/mode/healthy`

---

## Quick Start (Docker Compose)

Core stack (PostgreSQL + FastAPI Backend + React/Nginx Frontend):
```bash
cp .env.example .env
docker compose up --build -d
```
- Dashboard: `http://localhost:3000`
- Backend API & Docs: `http://localhost:8000/docs`

Include optional Prometheus + Grafana observability stack:
```bash
docker compose --profile observability up -d
```
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3001` (credentials from `GRAFANA_ADMIN_USER` / `GRAFANA_ADMIN_PASSWORD`)

---

## Running Tests & Linting

```powershell
# Backend lint & tests
cd backend
.\.venv\Scripts\ruff.exe check app
.\.venv\Scripts\pytest.exe -v

# Frontend tests & production build
cd ..\frontend
npm test
npm run build
```

---

## Project Structure

```text
DevOps Sentinel/
├── backend/
│   ├── alembic/              # Database migration scripts
│   ├── app/
│   │   ├── api/              # FastAPI REST & WebSocket routers
│   │   ├── ai/               # Provider interface, Gemini client, local fallback
│   │   ├── core/             # Config, Argon2/JWT security, SSRF guard, RBAC deps
│   │   ├── database/         # SQLAlchemy 2.0 base & session management
│   │   ├── detection/        # Threshold, streak, and Z-score anomaly engine
│   │   ├── incidents/        # Lifecycle, deduplication, auto-recovery
│   │   ├── models/           # 13 normalized ORM tables
│   │   ├── monitoring/       # HTTP checker, psutil agent, scheduler, Prometheus
│   │   ├── notifications/    # In-app & optional SMTP email dispatcher
│   │   ├── schemas/          # Pydantic v2 request/response models
│   │   ├── services/         # Analytics, CSV exports, audit trail
│   │   ├── websocket/        # Real-time WebSocket hub
│   │   └── main.py           # FastAPI application entrypoint
│   ├── tests/                # Pytest test suite
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── charts/           # Recharts visualizations
│   │   ├── components/       # Badges, metric cards, loading/empty/error states
│   │   ├── context/          # AuthContext with JWT refresh
│   │   ├── hooks/            # useWebSocket reconnect hook
│   │   ├── layouts/          # Responsive dark SaaS sidebar shell
│   │   ├── pages/            # All 12 application views
│   │   ├── services/         # Axios client & CSV download helper
│   │   ├── test/             # Vitest & React Testing Library specs
│   │   └── utils/            # Duration, latency, and timestamp formatters
│   ├── Dockerfile
│   └── package.json
├── monitoring/               # Prometheus config & Grafana dashboard provisioning
├── docker/nginx.conf         # Production SPA + API/WS reverse proxy
├── docs/                     # Architecture, API, and Testing docs
├── scripts/demo_target_app.py
├── .github/workflows/ci.yml  # GitHub Actions CI pipeline
└── docker-compose.yml
```

---

## Future Improvements

- Multi-node remote monitoring agent with mutual TLS enrollment.
- Alert webhook integrations (Slack, Discord, PagerDuty, Teams).
- Metric downsampling / rollup tables for multi-year analytics retention.
- Distributed tracing (OpenTelemetry) correlation with incidents.
