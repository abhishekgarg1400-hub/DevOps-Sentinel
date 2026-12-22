"""MonitoringResult and SystemMetric ORM models."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, _utcnow

if TYPE_CHECKING:
    from app.models.application import MonitoredApplication


class MonitoringResult(Base):
    __tablename__ = "monitoring_results"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("monitored_applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    http_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_success: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )

    application: Mapped[MonitoredApplication] = relationship(back_populates="results")

    __table_args__ = (
        Index("ix_monitoring_results_app_checked", "application_id", "checked_at"),
    )


class SystemMetric(Base):
    """Host-level metrics collected strictly from the machine running the monitoring agent."""

    __tablename__ = "system_metrics"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    host_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    os_info: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    cpu_percent: Mapped[float] = mapped_column(Float, nullable=False)
    cpu_cores: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    cpu_physical_cores: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    memory_total_mb: Mapped[float] = mapped_column(Float, nullable=False)
    memory_used_mb: Mapped[float] = mapped_column(Float, nullable=False)
    memory_available_mb: Mapped[float] = mapped_column(Float, nullable=False)
    memory_percent: Mapped[float] = mapped_column(Float, nullable=False)
    disk_total_gb: Mapped[float] = mapped_column(Float, nullable=False)
    disk_used_gb: Mapped[float] = mapped_column(Float, nullable=False)
    disk_available_gb: Mapped[float] = mapped_column(Float, nullable=False)
    disk_percent: Mapped[float] = mapped_column(Float, nullable=False)
    net_bytes_sent: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    net_bytes_recv: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    net_send_rate_kbps: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    net_recv_rate_kbps: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    process_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    uptime_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    boot_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )

    __table_args__ = (
        Index("ix_system_metrics_host_collected", "host_name", "collected_at"),
    )
