"""Prometheus metrics registry for optional external scraping at /metrics."""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram, generate_latest

APP_AVAILABILITY = Gauge(
    "sentinel_app_up",
    "Application availability status (1=UP, 0.5=DEGRADED, 0=DOWN)",
    ["application_id", "application_name", "environment"],
)
APP_RESPONSE_TIME_MS = Gauge(
    "sentinel_app_response_time_ms",
    "Latest HTTP response duration in milliseconds",
    ["application_id", "application_name", "environment"],
)
APP_RESPONSE_HISTOGRAM = Histogram(
    "sentinel_http_check_duration_seconds",
    "Distribution of HTTP monitoring probe durations",
    ["application_name"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0),
)
MONITORING_CHECKS_TOTAL = Counter(
    "sentinel_monitoring_checks_total",
    "Total HTTP monitoring checks executed",
    ["application_name", "result"],
)
APP_ERRORS_TOTAL = Counter(
    "sentinel_app_errors_total",
    "Total failed monitoring checks",
    ["application_name", "environment"],
)
INCIDENTS_OPEN_GAUGE = Gauge(
    "sentinel_incidents_open",
    "Currently open/active incidents by severity",
    ["severity"],
)
SYSTEM_CPU_PERCENT = Gauge("sentinel_host_cpu_percent", "Monitoring host CPU utilization %")
SYSTEM_MEMORY_PERCENT = Gauge("sentinel_host_memory_percent", "Monitoring host memory utilization %")
SYSTEM_DISK_PERCENT = Gauge("sentinel_host_disk_percent", "Monitoring host disk utilization %")
SYSTEM_NET_SENT_RATE_KBPS = Gauge("sentinel_host_net_send_kbps", "Host network send rate KB/s")
SYSTEM_NET_RECV_RATE_KBPS = Gauge("sentinel_host_net_recv_kbps", "Host network receive rate KB/s")


def record_http_check_metric(
    *,
    app_id: int,
    app_name: str,
    environment: str,
    status: str,
    response_time_ms: float | None,
    is_success: bool,
) -> None:
    """Update Prometheus gauges and counters after an HTTP health check."""
    status_val = 1.0 if status == "UP" else (0.5 if status == "DEGRADED" else 0.0)
    APP_AVAILABILITY.labels(str(app_id), app_name, environment).set(status_val)
    if response_time_ms is not None:
        APP_RESPONSE_TIME_MS.labels(str(app_id), app_name, environment).set(response_time_ms)
        APP_RESPONSE_HISTOGRAM.labels(app_name).observe(response_time_ms / 1000.0)
    MONITORING_CHECKS_TOTAL.labels(app_name, "success" if is_success else "failure").inc()
    if not is_success:
        APP_ERRORS_TOTAL.labels(app_name, environment).inc()


def record_system_metric(
    *,
    cpu_percent: float,
    memory_percent: float,
    disk_percent: float,
    net_send_rate_kbps: float,
    net_recv_rate_kbps: float,
) -> None:
    """Update Prometheus gauges for host system metrics."""
    SYSTEM_CPU_PERCENT.set(cpu_percent)
    SYSTEM_MEMORY_PERCENT.set(memory_percent)
    SYSTEM_DISK_PERCENT.set(disk_percent)
    SYSTEM_NET_SENT_RATE_KBPS.set(net_send_rate_kbps)
    SYSTEM_NET_RECV_RATE_KBPS.set(net_recv_rate_kbps)


def export_prometheus_metrics() -> bytes:
    """Serialize all registered Prometheus metrics in exposition format."""
    return generate_latest()
