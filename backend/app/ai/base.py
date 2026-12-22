"""Provider-independent AI incident analysis interface and data sanitization."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

SECRET_PATTERNS = [
    re.compile(r"(?i)(password|passwd|secret|api[_-]?key|token|authorization|bearer)\s*[:=]\s*['\"]?[^\s,;'\"]+", re.I),
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}"),  # JWTs
    re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"),  # email addresses
]


def sanitize_text(value: str) -> str:
    """Strip credentials, JWT tokens, and email addresses before sending to external AI providers."""
    cleaned = value or ""
    cleaned = SECRET_PATTERNS[0].sub(r"\1=[REDACTED]", cleaned)
    cleaned = SECRET_PATTERNS[1].sub("[REDACTED_JWT]", cleaned)
    cleaned = SECRET_PATTERNS[2].sub("[REDACTED_EMAIL]", cleaned)
    return cleaned


@dataclass
class AnalysisContext:
    incident_id: int
    title: str
    description: str
    severity: str
    source_type: str
    detection_rule: str
    application_name: str | None = None
    application_url: str | None = None
    latest_http_status: int | None = None
    latest_response_time_ms: float | None = None
    cpu_percent: float | None = None
    memory_percent: float | None = None
    disk_percent: float | None = None
    recent_error_logs: list[str] = field(default_factory=list)
    past_incident_summaries: list[str] = field(default_factory=list)

    def sanitized_dict(self) -> dict:
        return {
            "incident_id": self.incident_id,
            "title": sanitize_text(self.title),
            "description": sanitize_text(self.description),
            "severity": self.severity,
            "source_type": self.source_type,
            "detection_rule": self.detection_rule,
            "application_name": sanitize_text(self.application_name or "Host System"),
            "latest_http_status": self.latest_http_status,
            "latest_response_time_ms": self.latest_response_time_ms,
            "cpu_percent": self.cpu_percent,
            "memory_percent": self.memory_percent,
            "disk_percent": self.disk_percent,
            "recent_error_logs": [sanitize_text(line)[:300] for line in self.recent_error_logs[:10]],
            "past_incident_summaries": [sanitize_text(s)[:200] for s in self.past_incident_summaries[:5]],
        }


@dataclass
class AnalysisResult:
    provider: str
    model_name: str
    is_ai_generated: bool
    summary: str
    possible_root_cause: str
    severity_assessment: str
    availability_impact: str
    troubleshooting_steps: str
    preventive_suggestions: str
    raw_error: str | None = None


class AIProvider(ABC):
    """Abstract provider interface so AI vendors can be swapped cleanly."""

    @abstractmethod
    async def analyze(self, context: AnalysisContext) -> AnalysisResult:
        """Analyze an incident context and return structured suggestions."""
