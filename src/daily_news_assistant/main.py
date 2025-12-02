"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from daily_news_assistant import __version__
from daily_news_assistant.api import devices_router, health_router, reports_router
from daily_news_assistant.config import get_settings
from daily_news_assistant.models.database import init_db
from daily_news_assistant.tasks.scheduler import NewsScheduler
from daily_news_assistant.utils.logger import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    settings = get_settings()

    # Startup
    logger.info(f"Starting Daily News Assistant v{__version__}")

    # Initialize database
    logger.info("Initializing database...")
    await init_db()

    # Start scheduler
    scheduler = NewsScheduler(settings)
    scheduler.start()
    app.state.scheduler = scheduler

    logger.info("Application started successfully")

    yield

    # Shutdown
    logger.info("Shutting down...")
    scheduler.stop()
    logger.info("Application shutdown complete")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="Daily News Assistant",
        description="Personal Daily Intelligence Bot - Automated news aggregation and briefing service",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    app.include_router(health_router)
    app.include_router(reports_router)
    app.include_router(devices_router)

    return app


# Create app instance
app = create_app()


def main() -> None:
    """Entry point for the application."""
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "daily_news_assistant.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )


if __name__ == "__main__":
    main()
