"""Pytest fixtures providing an isolated SQLite database and FastAPI TestClient."""

from __future__ import annotations

import os
import sys
from collections.abc import Generator
from pathlib import Path

# Configure safe test environment BEFORE importing app modules
os.environ["APP_ENV"] = "testing"
os.environ["MONITORING_ENABLED"] = "false"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-automated-pytest-suite-only-123456"
os.environ["LOG_INGEST_API_KEY"] = "test-ingest-key-xyz"
os.environ["GEMINI_API_KEY"] = ""
os.environ["AI_PROVIDER"] = "local"
os.environ["MONITORING_ALLOW_PRIVATE_TARGETS"] = "false"

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.database.base import Base
from app.database.session import get_db
from app.main import app


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Isolated in-memory SQLite database per test function."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated test DB session."""
    get_settings.cache_clear()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def register_and_login(
    client: TestClient,
    *,
    email: str = "admin@sentinel-ops.org",
    full_name: str = "Test Admin",
    password: str = "StrongPass1!",
) -> tuple[str, dict]:
    """Helper to register a user and return (access_token, user_dict)."""
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data["access_token"], data


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
