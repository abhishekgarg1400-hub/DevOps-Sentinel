"""Schemas for logs, notifications, settings, audit logs, and analytics."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.log import LogLevel


class LogIngestRequest(BaseModel):
    application_id: int | None = None
    source: str = Field(default="external-app", min_length=1, max_length=120)
    level: LogLevel = LogLevel.INFO
    message: str = Field(min_length=1, max_length=10000)
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime | None = None


class LogBatchIngestRequest(BaseModel):
    logs: list[LogIngestRequest] = Field(min_length=1, max_length=200)


class LogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int | None
    application_name: str | None = None
    source: str
    level: str
    message: str
    metadata_json: str
    timestamp: datetime


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    incident_id: int | None
    notification_type: str
    severity: str
    title: str
    message: str
    is_read: bool
    email_sent: bool
    email_error: str | None
    created_at: datetime


class UserSettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    cpu_threshold: float
    memory_threshold: float
    disk_threshold: float
    response_time_threshold_ms: float
    error_rate_threshold_pct: float
    system_collection_interval_seconds: int
    metric_retention_days: int
    anomaly_zscore_enabled: bool
    in_app_notifications_enabled: bool
    email_notifications_enabled: bool
    notify_severities: str
    smtp_configured: bool = False
    ai_provider_mode: str = "auto"
    gemini_configured: bool = False


class UserSettingsUpdateRequest(BaseModel):
    cpu_threshold: float | None = Field(default=None, ge=10, le=100)
    memory_threshold: float | None = Field(default=None, ge=10, le=100)
    disk_threshold: float | None = Field(default=None, ge=10, le=100)
    response_time_threshold_ms: float | None = Field(default=None, ge=100, le=60000)
    error_rate_threshold_pct: float | None = Field(default=None, ge=1, le=100)
    system_collection_interval_seconds: int | None = Field(default=None, ge=5, le=300)
    metric_retention_days: int | None = Field(default=None, ge=1, le=365)
    anomaly_zscore_enabled: bool | None = None
    in_app_notifications_enabled: bool | None = None
    email_notifications_enabled: bool | None = None
    notify_severities: str | None = Field(default=None, max_length=120)


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    user_email: str
    action: str
    resource_type: str
    resource_id: str
    details: str
    created_at: datetime


class AnalyticsOverviewResponse(BaseModel):
    range_label: str
    start_time: datetime
    end_time: datetime
    uptime_pct: float | None
    total_checks: int
    successful_checks: int
    failed_checks: int
    avg_response_time_ms: float | None
    p95_response_time_ms: float | None
    total_incidents: int
    open_incidents: int
    critical_incidents: int
    mtta_seconds: float | None
    mttr_seconds: float | None
    availability_methodology: str
    insufficient_data: bool
