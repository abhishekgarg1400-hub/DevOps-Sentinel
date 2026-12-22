"""Aggregate model imports so Alembic and SQLAlchemy metadata see every table."""

from app.models.application import ApplicationStatus, Environment, MonitoredApplication
from app.models.incident import (
    Incident,
    IncidentAssignment,
    IncidentSeverity,
    IncidentStatus,
    IncidentTimeline,
)
from app.models.log import ApplicationLog, LogLevel
from app.models.metrics import MonitoringResult, SystemMetric
from app.models.notification import AIAnalysisHistory, AuditLog, Notification, UserSettings
from app.models.user import RefreshToken, User, UserRole

__all__ = [
    "AIAnalysisHistory",
    "ApplicationLog",
    "ApplicationStatus",
    "AuditLog",
    "Environment",
    "Incident",
    "IncidentAssignment",
    "IncidentSeverity",
    "IncidentStatus",
    "IncidentTimeline",
    "LogLevel",
    "MonitoredApplication",
    "MonitoringResult",
    "Notification",
    "RefreshToken",
    "SystemMetric",
    "User",
    "UserRole",
    "UserSettings",
]
