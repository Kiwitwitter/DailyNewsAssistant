"""Health check API endpoints."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Request
from pydantic import BaseModel

from daily_news_assistant import __version__
from daily_news_assistant.models.schemas import HealthResponse

router = APIRouter(tags=["Health"])


class SchedulerStatus(BaseModel):
    """Scheduler status response."""

    running: bool
    cron_expression: str
    timezone: str
    next_run_time: Optional[str]


@router.get("/health", response_model=HealthResponse)
async def health_check(request: Request) -> HealthResponse:
    """
    Health check endpoint.

    Returns the current status of the service including version and component status.
    """
    scheduler = getattr(request.app.state, "scheduler", None)
    scheduler_status = "running" if scheduler and scheduler.is_running() else "stopped"

    return HealthResponse(
        status="healthy",
        version=__version__,
        database="connected",
        scheduler=scheduler_status,
        timestamp=datetime.utcnow(),
    )


@router.get("/scheduler", response_model=SchedulerStatus)
async def scheduler_status(request: Request) -> SchedulerStatus:
    """
    Get scheduler status and configuration.

    Returns the current cron expression, timezone, and next scheduled run time.
    """
    scheduler = getattr(request.app.state, "scheduler", None)

    if scheduler is None:
        return SchedulerStatus(
            running=False,
            cron_expression="",
            timezone="",
            next_run_time=None,
        )

    return SchedulerStatus(
        running=scheduler.is_running(),
        cron_expression=scheduler.get_cron_expression(),
        timezone=scheduler.settings.scheduler_timezone,
        next_run_time=scheduler.get_next_run_time(),
    )


@router.get("/")
async def root():
    """Root endpoint - redirects to health check."""
    return {
        "service": "Daily News Assistant",
        "version": __version__,
        "docs": "/docs",
        "health": "/health",
        "scheduler": "/scheduler",
    }
