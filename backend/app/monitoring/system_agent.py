"""Modular host system monitoring agent powered by psutil.

Clearly monitors ONLY the machine running this agent (identified by hostname).
Can be deployed independently on additional authorized hosts later.
"""

from __future__ import annotations

import os
import platform
import socket
import time
from datetime import UTC, datetime
from typing import Any

import psutil
from sqlalchemy.orm import Session

from app.models.metrics import SystemMetric
from app.monitoring.prometheus_metrics import record_system_metric


class SystemMonitoringAgent:
    """Collects real CPU, memory, disk, network, and OS metrics from the local host."""

    def __init__(self) -> None:
        self._last_net_sent: int | None = None
        self._last_net_recv: int | None = None
        self._last_net_ts: float | None = None
        # Prime psutil CPU delta counter so subsequent calls return meaningful percentages
        psutil.cpu_percent(interval=None)

    def _disk_root(self) -> str:
        if os.name == "nt":
            return os.environ.get("SystemDrive", "C:") + "\\"
        return "/"

    def collect_snapshot(self) -> dict[str, Any]:
        """Collect a real-time snapshot dictionary from the local host."""
        now = datetime.now(UTC)
        mono_now = time.monotonic()

        cpu_percent = round(float(psutil.cpu_percent(interval=None)), 2)
        cpu_per_core = [round(float(v), 2) for v in psutil.cpu_percent(interval=None, percpu=True)]
        cpu_cores = psutil.cpu_count(logical=True) or 1
        cpu_physical_cores = psutil.cpu_count(logical=False) or cpu_cores

        vm = psutil.virtual_memory()
        disk = psutil.disk_usage(self._disk_root())
        net = psutil.net_io_counters()

        send_rate_kbps = 0.0
        recv_rate_kbps = 0.0
        if self._last_net_ts is not None and self._last_net_sent is not None and self._last_net_recv is not None:
            elapsed = max(mono_now - self._last_net_ts, 0.001)
            sent_delta = max(net.bytes_sent - self._last_net_sent, 0)
            recv_delta = max(net.bytes_recv - self._last_net_recv, 0)
            send_rate_kbps = round((sent_delta / 1024.0) / elapsed, 2)
            recv_rate_kbps = round((recv_delta / 1024.0) / elapsed, 2)

        self._last_net_sent = int(net.bytes_sent)
        self._last_net_recv = int(net.bytes_recv)
        self._last_net_ts = mono_now

        boot_ts = psutil.boot_time()
        boot_time = datetime.fromtimestamp(boot_ts, tz=UTC)
        uptime_seconds = round(max(time.time() - boot_ts, 0.0), 1)
        process_count = len(psutil.pids())

        return {
            "scope_note": (
                "These metrics reflect the host machine running the DevOps Sentinel monitoring agent, "
                "not remote monitored applications."
            ),
            "host_name": socket.gethostname(),
            "os_info": f"{platform.system()} {platform.release()} ({platform.machine()})",
            "cpu_percent": cpu_percent,
            "cpu_per_core": cpu_per_core,
            "cpu_cores": cpu_cores,
            "cpu_physical_cores": cpu_physical_cores,
            "memory_total_mb": round(vm.total / (1024 * 1024), 2),
            "memory_used_mb": round(vm.used / (1024 * 1024), 2),
            "memory_available_mb": round(vm.available / (1024 * 1024), 2),
            "memory_percent": round(float(vm.percent), 2),
            "disk_total_gb": round(disk.total / (1024 * 1024 * 1024), 2),
            "disk_used_gb": round(disk.used / (1024 * 1024 * 1024), 2),
            "disk_available_gb": round(disk.free / (1024 * 1024 * 1024), 2),
            "disk_percent": round(float(disk.percent), 2),
            "net_bytes_sent": int(net.bytes_sent),
            "net_bytes_recv": int(net.bytes_recv),
            "net_send_rate_kbps": send_rate_kbps,
            "net_recv_rate_kbps": recv_rate_kbps,
            "process_count": process_count,
            "uptime_seconds": uptime_seconds,
            "boot_time": boot_time,
            "collected_at": now,
        }

    def collect_and_persist(self, db: Session) -> tuple[SystemMetric, dict[str, Any]]:
        """Collect host metrics, persist a SystemMetric row, and update Prometheus gauges."""
        snap = self.collect_snapshot()
        metric = SystemMetric(
            host_name=snap["host_name"],
            os_info=snap["os_info"],
            cpu_percent=snap["cpu_percent"],
            cpu_cores=snap["cpu_cores"],
            cpu_physical_cores=snap["cpu_physical_cores"],
            memory_total_mb=snap["memory_total_mb"],
            memory_used_mb=snap["memory_used_mb"],
            memory_available_mb=snap["memory_available_mb"],
            memory_percent=snap["memory_percent"],
            disk_total_gb=snap["disk_total_gb"],
            disk_used_gb=snap["disk_used_gb"],
            disk_available_gb=snap["disk_available_gb"],
            disk_percent=snap["disk_percent"],
            net_bytes_sent=snap["net_bytes_sent"],
            net_bytes_recv=snap["net_bytes_recv"],
            net_send_rate_kbps=snap["net_send_rate_kbps"],
            net_recv_rate_kbps=snap["net_recv_rate_kbps"],
            process_count=snap["process_count"],
            uptime_seconds=snap["uptime_seconds"],
            boot_time=snap["boot_time"],
            collected_at=snap["collected_at"],
        )
        db.add(metric)
        db.commit()
        db.refresh(metric)

        record_system_metric(
            cpu_percent=metric.cpu_percent,
            memory_percent=metric.memory_percent,
            disk_percent=metric.disk_percent,
            net_send_rate_kbps=metric.net_send_rate_kbps,
            net_recv_rate_kbps=metric.net_recv_rate_kbps,
        )
        return metric, snap


system_agent = SystemMonitoringAgent()
