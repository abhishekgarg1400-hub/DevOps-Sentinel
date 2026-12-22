"""Incident, timeline, assignment, and AI analysis schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.incident import IncidentSeverity, IncidentStatus


class IncidentCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5, max_length=5000)
    application_id: int | None = None
    severity: IncidentSeverity = IncidentSeverity.MEDIUM
    root_cause: str = Field(default="", max_length=3000)
    recommended_resolution: str = Field(default="", max_length=3000)


class IncidentUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=255)
    description: str | None = Field(default=None, min_length=5, max_length=5000)
    severity: IncidentSeverity | None = None
    status: IncidentStatus | None = None
    root_cause: str | None = Field(default=None, max_length=3000)
    recommended_resolution: str | None = Field(default=None, max_length=3000)
    resolution_notes: str | None = Field(default=None, max_length=3000)


class IncidentActionRequest(BaseModel):
    notes: str = Field(default="", max_length=2000)


class IncidentAssignRequest(BaseModel):
    user_id: int


class IncidentTimelineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    user_id: int | None
    user_email: str | None = None
    event_type: str
    message: str
    created_at: datetime


class IncidentAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    user_id: int
    user_email: str | None = None
    user_name: str | None = None
    assigned_by_id: int | None
    assigned_at: datetime


class AIAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    requested_by_id: int | None
    provider: str
    model_name: str
    is_ai_generated: bool
    summary: str
    possible_root_cause: str
    severity_assessment: str
    availability_impact: str
    troubleshooting_steps: str
    preventive_suggestions: str
    raw_error: str | None
    created_at: datetime


class AIAnalyzeRequest(BaseModel):
    incident_id: int
    force_local: bool = False


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    application_id: int | None
    application_name: str | None = None
    source_type: str
    detection_rule: str
    severity: str
    status: str
    occurrence_count: int
    root_cause: str
    recommended_resolution: str
    resolution_notes: str
    auto_resolved: bool
    detected_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    last_seen_at: datetime
    updated_at: datetime
    assignments: list[IncidentAssignmentResponse] = []


class IncidentDetailResponse(IncidentResponse):
    timeline: list[IncidentTimelineResponse] = []
    ai_analyses: list[AIAnalysisResponse] = []
