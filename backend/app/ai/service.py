"""Orchestrator for AI-assisted incident analysis with automatic rule-based fallback."""

from __future__ import annotations

import logging

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.ai.base import AnalysisContext, AnalysisResult
from app.ai.gemini_provider import GeminiProvider
from app.ai.local_fallback import LocalRuleBasedProvider
from app.core.config import get_settings
from app.models.incident import Incident, IncidentTimeline
from app.models.log import ApplicationLog
from app.models.metrics import SystemMetric
from app.models.notification import AIAnalysisHistory
from app.models.user import User

logger = logging.getLogger(__name__)


def build_analysis_context(db: Session, incident: Incident) -> AnalysisContext:
    """Gather sanitized metrics, logs, and prior incident context for analysis."""
    latest_sys = db.scalar(select(SystemMetric).order_by(desc(SystemMetric.collected_at)).limit(1))

    log_query = select(ApplicationLog).where(ApplicationLog.level.in_(["WARNING", "ERROR", "CRITICAL"]))
    if incident.application_id is not None:
        log_query = log_query.where(ApplicationLog.application_id == incident.application_id)
    recent_logs = list(db.scalars(log_query.order_by(desc(ApplicationLog.timestamp)).limit(10)))

    past_query = select(Incident).where(Incident.id != incident.id)
    if incident.application_id is not None:
        past_query = past_query.where(Incident.application_id == incident.application_id)
    past_incidents = list(db.scalars(past_query.order_by(desc(Incident.detected_at)).limit(5)))

    app = incident.application
    return AnalysisContext(
        incident_id=incident.id,
        title=incident.title,
        description=incident.description,
        severity=incident.severity,
        source_type=incident.source_type,
        detection_rule=incident.detection_rule,
        application_name=app.name if app else None,
        application_url=app.target_url if app else None,
        latest_http_status=app.last_status_code if app else None,
        latest_response_time_ms=app.last_response_time_ms if app else None,
        cpu_percent=latest_sys.cpu_percent if latest_sys else None,
        memory_percent=latest_sys.memory_percent if latest_sys else None,
        disk_percent=latest_sys.disk_percent if latest_sys else None,
        recent_error_logs=[f"[{lg.level}] {lg.message}" for lg in recent_logs],
        past_incident_summaries=[f"{pi.severity}: {pi.title} ({pi.status})" for pi in past_incidents],
    )


async def analyze_incident(
    db: Session,
    incident: Incident,
    requested_by: User | None = None,
    force_local: bool = False,
) -> AIAnalysisHistory:
    """Run AI analysis (Gemini when configured) with seamless fallback to local rule engine."""
    settings = get_settings()
    context = build_analysis_context(db, incident)
    local_provider = LocalRuleBasedProvider()

    result: AnalysisResult
    raw_error: str | None = None

    use_gemini = (
        not force_local
        and settings.ai_provider in {"auto", "gemini"}
        and bool(settings.gemini_api_key)
    )

    if use_gemini:
        try:
            result = await GeminiProvider().analyze(context)
        except Exception as exc:
            raw_error = f"Gemini provider unavailable; fell back to local rule-based engine: {exc}"
            logger.warning(raw_error)
            result = await local_provider.analyze(context)
            result.raw_error = raw_error
    else:
        if settings.ai_provider == "gemini" and not settings.gemini_api_key and not force_local:
            raw_error = "AI_PROVIDER is set to 'gemini' but GEMINI_API_KEY is empty; used local rule-based engine."
        result = await local_provider.analyze(context)
        result.raw_error = raw_error

    record = AIAnalysisHistory(
        incident_id=incident.id,
        requested_by_id=requested_by.id if requested_by else None,
        provider=result.provider,
        model_name=result.model_name,
        is_ai_generated=result.is_ai_generated,
        summary=result.summary,
        possible_root_cause=result.possible_root_cause,
        severity_assessment=result.severity_assessment,
        availability_impact=result.availability_impact,
        troubleshooting_steps=result.troubleshooting_steps,
        preventive_suggestions=result.preventive_suggestions,
        raw_error=result.raw_error,
    )
    db.add(record)

    # Also store timeline entry referencing the analysis type transparently
    label = "AI-generated suggestion (Gemini)" if result.is_ai_generated else "Rule-based analysis suggestion"
    db.add(
        IncidentTimeline(
            incident_id=incident.id,
            user_id=requested_by.id if requested_by else None,
            event_type="ANALYSIS_ADDED",
            message=f"{label}: {result.summary}",
        )
    )
    db.commit()
    db.refresh(record)
    return record
