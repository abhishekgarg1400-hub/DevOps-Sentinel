"""Monitoring metrics and overview schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MonitoringResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    status: str
    http_status_code: int | None
    response_time_ms: float | None
    is_success: bool
    error_message: str | None
    attempts: int
    checked_at: datetime


class SystemMetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    host_name: str
    os_info: str
    cpu_percent: float
    cpu_cores: int
    cpu_physical_cores: int
    memory_total_mb: float
    memory_used_mb: float
    memory_available_mb: float
    memory_percent: float
    disk_total_gb: float
    disk_used_gb: float
    disk_available_gb: float
    disk_percent: float
    net_bytes_sent: int
    net_bytes_recv: int
    net_send_rate_kbps: float
    net_recv_rate_kbps: float
    process_count: int
    uptime_seconds: float
    boot_time: datetime | None
    collected_at: datetime


class LiveSystemSnapshot(BaseModel):
    """Real-time snapshot of the local host running the monitoring agent."""

    scope_note: str = (
        "These metrics reflect the host machine running the DevOps Sentinel monitoring agent, "
        "not remote monitored applications."
    )
    host_name: str
    os_info: str
    cpu_percent: float
    cpu_per_core: list[float]
    cpu_cores: int
    cpu_physical_cores: int
    memory_total_mb: float
    memory_used_mb: float
    memory_available_mb: float
    memory_percent: float
    disk_total_gb: float
    disk_used_gb: float
    disk_available_gb: float
    disk_percent: float
    net_bytes_sent: int
    net_bytes_recv: int
    net_send_rate_kbps: float
    net_recv_rate_kbps: float
    process_count: int
    uptime_seconds: float
    boot_time: datetime
    collected_at: datetime


class DashboardSummary(BaseModel):
    total_applications: int
    apps_up: int
    apps_down: int
    apps_degraded: int
    apps_unknown: int
    active_incidents: int
    critical_incidents: int
    avg_response_time_ms: float | None
    error_rate_pct: float | None
    total_checks_24h: int
    host_cpu_percent: float | None
    host_memory_percent: float | None
    host_disk_percent: float | None
    host_uptime_seconds: float | None
    host_name: str | None


class AvailabilityPoint(BaseModel):
    timestamp: str
    total_checks: int
    successful_checks: int
    failed_checks: int
    uptime_pct: float | None
    avg_response_time_ms: float | None
    error_rate_pct: float | None
