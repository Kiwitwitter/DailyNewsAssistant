"""API routes."""

from daily_news_assistant.api.reports import router as reports_router
from daily_news_assistant.api.devices import router as devices_router
from daily_news_assistant.api.health import router as health_router

__all__ = [
    "reports_router",
    "devices_router",
    "health_router",
]
