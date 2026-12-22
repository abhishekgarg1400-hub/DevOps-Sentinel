"""FastAPI application entrypoint for DevOps Sentinel."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy import select

import app.models  # noqa: F401
from app import __version__
from app.api.router import api_router
from app.api.ws import router as ws_router
from app.core.config import get_settings
from app.core.logging_config import configure_logging
from app.core.security import hash_password
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models.log import ApplicationLog, LogLevel
from app.models.user import User, UserRole
from app.monitoring.prometheus_metrics import export_prometheus_metrics
from app.monitoring.scheduler import monitoring_scheduler
from app.notifications.service import get_or_create_user_settings

logger = logging.getLogger(__name__)


def _seed_initial_admin() -> None:
    """Optionally create an initial admin account if SEED_ADMIN_EMAIL & PASSWORD are set."""
    settings = get_settings()
    if not settings.seed_admin_email or not settings.seed_admin_password:
        return
    db = SessionLocal()
    try:
        email = settings.seed_admin_email.lower().strip()
        existing = db.scalar(select(User).where(User.email == email))
        if existing:
            return
        admin = User(
            email=email,
            full_name=settings.seed_admin_name,
            password_hash=hash_password(settings.seed_admin_password),
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        get_or_create_user_settings(db, admin)
        logger.info("Seeded initial administrator account: %s", email)
    finally:
        db.close()


def _log_startup() -> None:
    db = SessionLocal()
    try:
        db.add(
            ApplicationLog(
                source="sentinel-backend",
                level=LogLevel.INFO.value,
                message=f"DevOps Sentinel backend v{__version__} started.",
            )
        )
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.debug)
    # Create tables if migrations have not been run yet (safe no-op when schema exists)
    Base.metadata.create_all(bind=engine)
    _seed_initial_admin()
    _log_startup()

    if settings.monitoring_enabled:
        monitoring_scheduler.start()
    try:
        yield
    finally:
        await monitoring_scheduler.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "AI-Powered Application Monitoring, Failure Detection & Incident Management Platform. "
            "Collects real HTTP availability and local host system metrics via psutil."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected internal server error occurred."},
        )

    @application.get("/health", tags=["Health"])
    def health_check() -> dict:
        return {
            "status": "ok",
            "service": settings.app_name,
            "version": __version__,
            "monitoring_enabled": settings.monitoring_enabled,
        }

    if settings.prometheus_enabled:
        @application.get("/metrics", tags=["Prometheus"])
        def prometheus_metrics() -> PlainTextResponse:
            return PlainTextResponse(
                content=export_prometheus_metrics().decode("utf-8"),
                media_type="text/plain; version=0.0.4; charset=utf-8",
            )

    application.include_router(api_router, prefix=settings.api_prefix)
    application.include_router(ws_router)
    return application


app = create_app()
