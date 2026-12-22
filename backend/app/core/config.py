"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings backed by environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "DevOps Sentinel"
    app_env: Literal["development", "testing", "staging", "production"] = "development"
    debug: bool = False
    api_prefix: str = "/api"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Security & JWT
    jwt_secret_key: str = "dev-insecure-change-me-use-a-32-plus-char-env-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Log ingestion API key (for authorized external services)
    log_ingest_api_key: str = ""

    # Database (PostgreSQL primary; SQLite dev fallback)
    database_url: str = "sqlite:///./devops_sentinel.db"

    # Monitoring engine
    monitoring_enabled: bool = True
    system_collection_interval_seconds: int = 15
    monitoring_tick_seconds: int = 10
    http_default_timeout_seconds: int = 10
    http_default_retries: int = 2
    metric_retention_days: int = 30
    log_retention_days: int = 30

    # SSRF protection
    monitoring_allow_private_targets: bool = False
    monitoring_allowed_hosts: str = ""

    # Default detection thresholds
    default_cpu_threshold: float = 85.0
    default_memory_threshold: float = 90.0
    default_disk_threshold: float = 90.0
    default_response_time_threshold_ms: float = 2000.0
    default_error_rate_threshold_pct: float = 25.0
    anomaly_zscore_enabled: bool = True

    # AI analysis (optional)
    ai_provider: Literal["auto", "gemini", "local"] = "auto"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    ai_timeout_seconds: int = 20

    # Email notifications (optional SMTP)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "noreply@devops-sentinel.local"
    smtp_use_tls: bool = True

    # Prometheus
    prometheus_enabled: bool = True

    # Optional initial admin seed
    seed_admin_email: str = ""
    seed_admin_password: str = ""
    seed_admin_name: str = "System Administrator"

    @field_validator("cors_origins", "monitoring_allowed_hosts", mode="before")
    @classmethod
    def _strip_whitespace(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_host_set(self) -> set[str]:
        return {h.strip().lower() for h in self.monitoring_allowed_hosts.split(",") if h.strip()}

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from_email)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
