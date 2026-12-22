"""ApplicationLog ORM model."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, _utcnow

if TYPE_CHECKING:
    from app.models.application import MonitoredApplication


class LogLevel(str, enum.Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class ApplicationLog(Base):
    __tablename__ = "application_logs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    application_id: Mapped[int | None] = mapped_column(
        ForeignKey("monitored_applications.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source: Mapped[str] = mapped_column(String(120), nullable=False, default="sentinel-backend", index=True)
    level: Mapped[str] = mapped_column(String(16), nullable=False, default=LogLevel.INFO.value, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )

    application: Mapped[MonitoredApplication | None] = relationship(back_populates="logs")

    __table_args__ = (
        Index("ix_application_logs_level_ts", "level", "timestamp"),
        Index("ix_application_logs_app_ts", "application_id", "timestamp"),
    )
