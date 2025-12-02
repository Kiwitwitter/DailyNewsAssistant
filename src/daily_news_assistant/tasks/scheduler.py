"""Scheduler for automated report generation."""

from datetime import date
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from daily_news_assistant.config import Settings, get_settings
from daily_news_assistant.utils.logger import get_logger

logger = get_logger(__name__)

_scheduler: Optional["NewsScheduler"] = None


def parse_cron_expression(cron_expr: str) -> dict:
    """
    Parse Unix-style cron expression into APScheduler CronTrigger kwargs.

    Format: "minute hour day month day_of_week"

    Examples:
        "0 8 * * *"     -> Every day at 8:00 AM
        "0 8,20 * * *"  -> Every day at 8:00 AM and 8:00 PM
        "*/30 * * * *"  -> Every 30 minutes
        "0 9 * * 1-5"   -> Weekdays at 9:00 AM
        "0 */2 * * *"   -> Every 2 hours at minute 0
        "30 4 1,15 * *" -> 4:30 AM on 1st and 15th of every month
    """
    parts = cron_expr.strip().split()

    if len(parts) != 5:
        raise ValueError(
            f"Invalid cron expression: '{cron_expr}'. "
            "Expected format: 'minute hour day month day_of_week'"
        )

    minute, hour, day, month, day_of_week = parts

    return {
        "minute": minute,
        "hour": hour,
        "day": day,
        "month": month,
        "day_of_week": day_of_week,
    }


async def daily_report_job() -> None:
    """Job function to generate daily report."""
    from daily_news_assistant.models.database import Report, get_session_factory

    logger.info("Starting scheduled report generation...")

    try:
        session_factory = await get_session_factory()
        async with session_factory() as session:
            from sqlalchemy import select

            today = date.today()
            result = await session.execute(
                select(Report).where(Report.report_date == today)
            )
            existing = result.scalar_one_or_none()

            if existing and existing.status == "completed":
                logger.info(f"Report for {today} already exists and completed")
                return

            # Create or update report
            if existing:
                report = existing
                report.status = "pending"
            else:
                report = Report(report_date=today, status="pending")
                session.add(report)

            await session.commit()
            await session.refresh(report)

            # Run generation
            from daily_news_assistant.api.reports import generate_report_task

            await generate_report_task(report.id)

    except Exception as e:
        logger.error(f"Scheduled report generation failed: {e}")


class NewsScheduler:
    """Scheduler for news-related background tasks with Unix cron support."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self._scheduler: Optional[AsyncIOScheduler] = None

    def _create_cron_trigger(self) -> CronTrigger:
        """Create CronTrigger from cron expression."""
        cron_kwargs = parse_cron_expression(self.settings.scheduler_cron)
        return CronTrigger(
            **cron_kwargs,
            timezone=self.settings.scheduler_timezone,
        )

    def start(self) -> None:
        """Start the scheduler."""
        if self._scheduler is not None:
            logger.warning("Scheduler already running")
            return

        self._scheduler = AsyncIOScheduler()

        try:
            trigger = self._create_cron_trigger()

            self._scheduler.add_job(
                daily_report_job,
                trigger=trigger,
                id="daily_report",
                name="News Report Generation",
                replace_existing=True,
            )

            self._scheduler.start()
            logger.info(
                f"Scheduler started with cron: '{self.settings.scheduler_cron}' "
                f"(timezone: {self.settings.scheduler_timezone})"
            )

            # Log next run time
            job = self._scheduler.get_job("daily_report")
            if job and job.next_run_time:
                logger.info(f"Next scheduled run: {job.next_run_time}")

        except Exception as e:
            logger.error(f"Failed to start scheduler: {e}")
            raise

    def stop(self) -> None:
        """Stop the scheduler."""
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=False)
            self._scheduler = None
            logger.info("Scheduler stopped")

    def is_running(self) -> bool:
        """Check if scheduler is running."""
        return self._scheduler is not None and self._scheduler.running

    def get_next_run_time(self) -> Optional[str]:
        """Get the next scheduled run time."""
        if self._scheduler is None:
            return None
        job = self._scheduler.get_job("daily_report")
        if job and job.next_run_time:
            return job.next_run_time.isoformat()
        return None

    def get_cron_expression(self) -> str:
        """Get the current cron expression."""
        return self.settings.scheduler_cron

    async def trigger_now(self) -> None:
        """Manually trigger the report job."""
        logger.info("Manually triggering report job...")
        await daily_report_job()


def get_scheduler() -> NewsScheduler:
    """Get or create the global scheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = NewsScheduler()
    return _scheduler
