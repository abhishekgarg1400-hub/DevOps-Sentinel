"""MonitoredApplication ORM model."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.incident import Incident
    from app.models.log import ApplicationLog
    from app.models.metrics import MonitoringResult


class Environment(str, enum.Enum):
    DEVELOPMENT = "Development"
    TESTING = "Testing"
    PRODUCTION = "Production"


class ApplicationStatus(str, enum.Enum):
    UP = "UP"
    DOWN = "DOWN"
    DEGRADED = "DEGRADED"
    UNKNOWN = "UNKNOWN"


class MonitoredApplication(Base, TimestampMixin):
    __tablename__ = "monitored_applications"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    target_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    environment: Mapped[str] = mapped_column(String(32), default=Environment.PRODUCTION.value, nullable=False, index=True)
    check_interval_seconds: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    failure_threshold: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    expected_status_codes: Mapped[str] = mapped_column(String(100), default="200,201,204,301,302", nullable=False)
    response_time_threshold_ms: Mapped[int] = mapped_column(Integer, default=2000, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default=ApplicationStatus.UNKNOWN.value, nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consecutive_successes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_response_time_ms: Mapped[float | None] = mapped_column(nullable=True)
    last_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    results: Mapped[list[MonitoringResult]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )
    incidents: Mapped[list[Incident]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )
    logs: Mapped[list[ApplicationLog]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_monitored_apps_env_status", "environment", "status"),
    )
