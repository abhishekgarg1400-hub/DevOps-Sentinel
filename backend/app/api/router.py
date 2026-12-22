"""Aggregate API router."""

from fastapi import APIRouter

from app.api import (
    ai,
    analytics,
    applications,
    audit,
    auth,
    incidents,
    logs,
    monitoring,
    notifications,
    settings,
    users,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(applications.router)
api_router.include_router(monitoring.router)
api_router.include_router(incidents.router)
api_router.include_router(logs.router)
api_router.include_router(analytics.router)
api_router.include_router(notifications.router)
api_router.include_router(settings.router)
api_router.include_router(ai.router)
api_router.include_router(audit.router)
