# DevOps Sentinel — System Architecture & Design

## 1. High-Level System Architecture

```mermaid
flowchart TD
    subgraph Targets["Monitored Layer"]
        Apps["Monitored HTTP Applications"]
        Host["Local Host System Resources (psutil)"]
        Remote["Authorized External Log Sources"]
    end

    subgraph Core["Backend Core (FastAPI + Python 3.12)"]
        MonEngine["Monitoring Scheduler & Engine\n(HTTP Health Checker + System Agent)"]
        Prom["Prometheus Metrics Exporter\n(/metrics)"]
        Detect["Anomaly & Failure Detection Engine\n(Configurable Thresholds + Z-Score Option)"]
        IncMgr["Incident Management Service\n(Deduplication + Lifecycle + Recovery)"]
        Notif["Notification Dispatcher\n(In-App + Optional SMTP Email)"]
        AISvc["AI Incident Analysis Service\n(Gemini Provider + Local Rule Fallback)"]
        LogSvc["Log Management & Retention Service"]
        Analytics["Analytics & CSV Export Service"]
        API["REST API (/api/*)"]
        WS["Authenticated WebSocket Hub (/ws/dashboard)"]
    end

    subgraph Data["Persistence Layer"]
        DB[("PostgreSQL (Primary)\nSQLite (Dev Fallback)")]
    end

    subgraph UI["Presentation Layer"]
        React["React + Vite + Tailwind + Recharts\nReal-Time Dashboard"]
        Grafana["Grafana + Prometheus\n(Optional External Stack)"]
    end

    Apps -->|HTTP/HTTPS Probes| MonEngine
    Host -->|CPU / RAM / Disk / Net| MonEngine
    Remote -->|POST /api/logs/ingest\n(API Key / Auth)| LogSvc

    MonEngine --> DB
    MonEngine --> Prom
    MonEngine --> Detect
    MonEngine --> WS

    Detect --> IncMgr
    IncMgr --> DB
    IncMgr --> Notif
    IncMgr --> WS
    IncMgr -.->|On-demand or Auto| AISvc
    AISvc --> DB
    Notif --> DB

    API --> DB
    API --> IncMgr
    API --> AISvc
    API --> Analytics
    API --> LogSvc

    React -->|REST + JWT| API
    React <-->|Real-Time Events| WS
    Prom -.-> Grafana
```

## 2. Database Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ MONITORED_APPLICATIONS : creates
    USERS ||--o{ INCIDENT_ASSIGNMENTS : assigned_to
    USERS ||--o{ INCIDENT_TIMELINE : records
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ USER_SETTINGS : configures
    USERS ||--o{ AUDIT_LOGS : performs
    USERS ||--o{ AI_ANALYSIS_HISTORY : requests
    USERS ||--o{ REFRESH_TOKENS : owns

    MONITORED_APPLICATIONS ||--o{ MONITORING_RESULTS : produces
    MONITORED_APPLICATIONS ||--o{ INCIDENTS : triggers
    MONITORED_APPLICATIONS ||--o{ APPLICATION_LOGS : emits

    INCIDENTS ||--o{ INCIDENT_ASSIGNMENTS : has
    INCIDENTS ||--o{ INCIDENT_TIMELINE : tracks
    INCIDENTS ||--o{ AI_ANALYSIS_HISTORY : analyzed_by
    INCIDENTS ||--o{ NOTIFICATIONS : generates

    USERS {
        int id PK
        string email UK
        string full_name
        string password_hash
        string role
        bool is_active
        datetime created_at
    }
    REFRESH_TOKENS {
        int id PK
        int user_id FK
        string token_hash UK
        datetime expires_at
        bool revoked
    }
    MONITORED_APPLICATIONS {
        int id PK
        string name
        text description
        string target_url
        string environment
        int check_interval_seconds
        int timeout_seconds
        int failure_threshold
        string status
        bool is_active
        datetime last_checked_at
        int created_by_id FK
    }
    MONITORING_RESULTS {
        int id PK
        int application_id FK
        string status
        int http_status_code
        float response_time_ms
        bool is_success
        text error_message
        datetime checked_at
    }
    SYSTEM_METRICS {
        int id PK
        string host_name
        float cpu_percent
        int cpu_cores
        float memory_total_mb
        float memory_used_mb
        float memory_available_mb
        float memory_percent
        float disk_total_gb
        float disk_used_gb
        float disk_available_gb
        float disk_percent
        bigint net_bytes_sent
        bigint net_bytes_recv
        float net_send_rate_kbps
        float net_recv_rate_kbps
        int process_count
        float uptime_seconds
        datetime collected_at
    }
    INCIDENTS {
        int id PK
        string title
        text description
        int application_id FK
        string source_type
        string dedup_key
        string severity
        string status
        text root_cause
        text recommended_resolution
        datetime detected_at
        datetime acknowledged_at
        datetime resolved_at
        datetime updated_at
    }
    INCIDENT_ASSIGNMENTS {
        int id PK
        int incident_id FK
        int user_id FK
        int assigned_by_id FK
        datetime assigned_at
    }
    INCIDENT_TIMELINE {
        int id PK
        int incident_id FK
        int user_id FK
        string event_type
        text message
        datetime created_at
    }
    APPLICATION_LOGS {
        int id PK
        int application_id FK
        string source
        string level
        text message
        text metadata_json
        datetime timestamp
    }
    NOTIFICATIONS {
        int id PK
        int user_id FK
        int incident_id FK
        string notification_type
        string title
        text message
        string dedup_key
        bool is_read
        bool email_sent
        datetime created_at
    }
    USER_SETTINGS {
        int id PK
        int user_id FK UK
        float cpu_threshold
        float memory_threshold
        float disk_threshold
        float response_time_threshold_ms
        float error_rate_threshold_pct
        int system_collection_interval_seconds
        int metric_retention_days
        bool email_notifications_enabled
        bool in_app_notifications_enabled
        bool anomaly_zscore_enabled
        string notify_severities
    }
    AUDIT_LOGS {
        int id PK
        int user_id FK
        string action
        string resource_type
        string resource_id
        text details
        datetime created_at
    }
    AI_ANALYSIS_HISTORY {
        int id PK
        int incident_id FK
        int requested_by_id FK
        string provider
        string model_name
        bool is_ai_generated
        text summary
        text possible_root_cause
        string severity_assessment
        text availability_impact
        text troubleshooting_steps
        text preventive_suggestions
        datetime created_at
    }
```

## 3. Incident Detection & Recovery Sequence Diagram

```mermaid
sequenceDiagram
    participant Sched as Monitoring Scheduler
    participant Checker as HTTP Health Checker
    participant DB as Database
    participant Detect as Detection Engine
    participant Inc as Incident Service
    participant Notif as Notification Service
    participant WS as WebSocket Hub
    participant UI as React Dashboard

    Sched->>Checker: Probe active application
    Checker->>Checker: Validate URL (SSRF guard) & send HTTP GET
    Checker-->>DB: Save monitoring_result & update app status
    Checker-->>WS: Broadcast monitoring_update
    WS-->>UI: Live chart & status update

    Checker->>Detect: Evaluate latest result & history
    alt Threshold breached or failure streak reached
        Detect->>Inc: Trigger/Update incident (dedup_key)
        Inc->>DB: Create incident or append timeline (no duplicate)
        Inc->>Notif: Dispatch in-app (+ optional SMTP) alert
        Inc-->>WS: Broadcast incident_created / updated
        WS-->>UI: Live incident badge & feed update
    else Condition returned to normal
        Detect->>Inc: Check active incident for dedup_key
        Inc->>DB: Mark RESOLVED & append recovery timeline
        Inc->>Notif: Dispatch recovery notification
        Inc-->>WS: Broadcast incident_resolved
    end
```

## 4. Use Case Overview

```mermaid
flowchart LR
    Admin([Administrator])
    Dev([Developer])
    Viewer([Viewer])

    UC1((Manage Users & RBAC))
    UC2((Register & Configure Apps))
    UC3((Inspect & Manage Incidents))
    UC4((Run AI Root Cause Analysis))
    UC5((View Dashboards & Analytics))
    UC6((Export CSV Reports))
    UC7((Configure Thresholds & Alerts))
    UC8((Search & Ingest Logs))

    Admin --> UC1
    Admin --> UC2
    Admin --> UC3
    Admin --> UC4
    Admin --> UC5
    Admin --> UC6
    Admin --> UC7
    Admin --> UC8

    Dev --> UC2
    Dev --> UC3
    Dev --> UC4
    Dev --> UC5
    Dev --> UC6
    Dev --> UC8

    Viewer --> UC5
    Viewer --> UC6
```

## 5. Key Engineering & Security Decisions

1. **SSRF Protection**: Every monitored URL passes through `app/core/ssrf.py`, enforcing `http`/`https` schemes, rejecting embedded credentials, blocking loopback/private/link-local/multicast/metadata IPs by default (`MONITORING_ALLOW_PRIVATE_TARGETS=false`), and resolving DNS before probing. Local development can explicitly opt in to allowlisted hosts (e.g., `127.0.0.1` for the bundled controlled demo target app).
2. **Host vs Remote Clarity**: `psutil` collects metrics strictly from the machine running the DevOps Sentinel backend/agent, labeled with its hostname. Remote applications are monitored via HTTP health probes and optional log ingestion API (`/api/logs/ingest`) — we never fabricate remote CPU/RAM numbers.
3. **Authentication & Tokens**: Argon2id password hashing (`pwdlib` with `argon2-cffi`), short-lived JWT access tokens, database-persisted opaque/hashed refresh tokens with rotation & revocation on logout, and strict RBAC (`admin`, `developer`, `viewer`).
4. **Honest Availability Analytics**: Uptime percentages are computed directly from `monitoring_results` rows within the requested time window, returning `null` / "Insufficient data" when no checks exist rather than claiming 100%.
5. **Anomaly Detection Transparency**: Clear distinction between configurable deterministic threshold checks, failure-streak rules, and an optional rolling Z-score statistical detector (`mean + k * std` over recent samples).
6. **AI Privacy & Fallback**: Provider-independent interface (`AIProvider`) supporting Gemini REST API via `GEMINI_API_KEY` and a deterministic local rule-based analyzer fallback. Prompts are sanitized to strip secrets/tokens/emails before leaving the system, and every analysis explicitly labels whether it is AI-generated or rule-based and frames causes as hypotheses.
7. **Database Strategy**: SQLAlchemy 2.0 + Alembic migrations supporting PostgreSQL in production/Docker and SQLite seamlessly for zero-config local development.
