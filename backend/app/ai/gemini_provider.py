"""Google Gemini API provider using async HTTPX (no heavy SDK dependency required)."""

from __future__ import annotations

import json

import httpx

from app.ai.base import AIProvider, AnalysisContext, AnalysisResult
from app.core.config import get_settings

GEMINI_ENDPOINT_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)


class GeminiProvider(AIProvider):
    """Calls Gemini REST API with sanitized incident telemetry and strict JSON output."""

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.gemini_api_key
        self.model = model or settings.gemini_model
        self.timeout = settings.ai_timeout_seconds

    async def analyze(self, context: AnalysisContext) -> AnalysisResult:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured.")

        safe_payload = json.dumps(context.sanitized_dict(), indent=2)
        prompt = (
            "You are a senior SRE helping diagnose a monitoring incident. "
            "IMPORTANT: Never claim an unverified hypothesis is a confirmed root cause; "
            "use careful language like 'possible cause' or 'likely contributor'.\n"
            "Return ONLY valid JSON with these exact string keys:\n"
            "summary, possible_root_cause, severity_assessment, availability_impact, "
            "troubleshooting_steps, preventive_suggestions.\n\n"
            f"Sanitized incident telemetry:\n{safe_payload}"
        )

        url = GEMINI_ENDPOINT_TEMPLATE.format(model=self.model)
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }

        async with httpx.AsyncClient(timeout=float(self.timeout)) as client:
            resp = await client.post(url, params={"key": self.api_key}, json=body)
            resp.raise_for_status()
            data = resp.json()

        text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)

        def _as_str(key: str, default: str) -> str:
            val = parsed.get(key, default)
            if isinstance(val, list):
                return "\n".join(f"- {item}" for item in val)
            return str(val)

        return AnalysisResult(
            provider="gemini",
            model_name=self.model,
            is_ai_generated=True,
            summary=_as_str("summary", "AI analysis completed."),
            possible_root_cause=_as_str("possible_root_cause", "Unable to determine possible cause."),
            severity_assessment=_as_str("severity_assessment", f"Severity reported as {context.severity}."),
            availability_impact=_as_str("availability_impact", "Assess impact against current health checks."),
            troubleshooting_steps=_as_str("troubleshooting_steps", "Inspect logs and metrics."),
            preventive_suggestions=_as_str("preventive_suggestions", "Add proactive monitoring."),
        )
