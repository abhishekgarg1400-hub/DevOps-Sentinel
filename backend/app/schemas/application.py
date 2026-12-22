"""Monitored application schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.application import Environment


class ApplicationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str = Field(default="", max_length=2000)
    target_url: str = Field(min_length=8, max_length=2048)
    environment: Environment = Environment.PRODUCTION
    check_interval_seconds: int = Field(default=30, ge=10, le=3600)
    timeout_seconds: int = Field(default=10, ge=2, le=60)
    failure_threshold: int = Field(default=3, ge=1, le=20)
    max_retries: int = Field(default=2, ge=0, le=5)
    expected_status_codes: str = Field(default="200,201,204,301,302", max_length=100)
    response_time_threshold_ms: int = Field(default=2000, ge=100, le=60000)
    is_active: bool = True

    @field_validator("expected_status_codes")
    @classmethod
    def validate_codes(cls, value: str) -> str:
        parts = [p.strip() for p in value.split(",") if p.strip()]
        if not parts:
            raise ValueError("Provide at least one expected HTTP status code.")
        for p in parts:
            code = int(p)
            if code < 100 or code > 599:
                raise ValueError(f"Invalid HTTP status code: {code}")
        return ",".join(parts)


class ApplicationUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    target_url: str | None = Field(default=None, min_length=8, max_length=2048)
    environment: Environment | None = None
    check_interval_seconds: int | None = Field(default=None, ge=10, le=3600)
    timeout_seconds: int | None = Field(default=None, ge=2, le=60)
    failure_threshold: int | None = Field(default=None, ge=1, le=20)
    max_retries: int | None = Field(default=None, ge=0, le=5)
    expected_status_codes: str | None = Field(default=None, max_length=100)
    response_time_threshold_ms: int | None = Field(default=None, ge=100, le=60000)
    is_active: bool | None = None

    @field_validator("expected_status_codes")
    @classmethod
    def validate_codes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parts = [p.strip() for p in value.split(",") if p.strip()]
        if not parts:
            raise ValueError("Provide at least one expected HTTP status code.")
        for p in parts:
            code = int(p)
            if code < 100 or code > 599:
                raise ValueError(f"Invalid HTTP status code: {code}")
        return ",".join(parts)


class ApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    target_url: str
    environment: str
    check_interval_seconds: int
    timeout_seconds: int
    failure_threshold: int
    max_retries: int
    expected_status_codes: str
    response_time_threshold_ms: int
    status: str
    is_active: bool
    consecutive_failures: int
    consecutive_successes: int
    last_response_time_ms: float | None
    last_status_code: int | None
    last_error_message: str | None
    last_checked_at: datetime | None
    created_by_id: int | None
    created_at: datetime
    updated_at: datetime
    open_incident_count: int = 0
    total_incident_count: int = 0
