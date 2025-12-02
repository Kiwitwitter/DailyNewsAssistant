"""Reports API endpoints."""

from datetime import date, datetime
from typing import Annotated, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from daily_news_assistant.models.database import Device, Report, get_db_session
from daily_news_assistant.models.schemas import (
    FeedInfo,
    FeedsConfigResponse,
    ReportDetail,
    ReportListResponse,
    ReportResponse,
    ReportSummary,
    Section,
    NewsItemResponse,
    SourceInfo,
)
from daily_news_assistant.config import get_feed_config
from daily_news_assistant.services.bing_client import BingNewsClient
from daily_news_assistant.services.preprocessor import NewsPreprocessor
from daily_news_assistant.services.llm_engine import LLMEngine
from daily_news_assistant.services.report_generator import ReportGenerator
from daily_news_assistant.services.push_service import PushService
from daily_news_assistant.utils.logger import get_logger

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])
logger = get_logger(__name__)


async def generate_report_task(report_id: str) -> None:
    """Background task to generate a report."""
    from daily_news_assistant.models.database import get_session_factory

    session_factory = await get_session_factory()
    async with session_factory() as session:
        # Get report
        result = await session.execute(
            select(Report).where(Report.id == report_id)
        )
        report = result.scalar_one_or_none()
        if not report:
            logger.error(f"Report not found: {report_id}")
            return

        try:
            report.status = "processing"
            await session.commit()

            # Initialize services
            bing_client = BingNewsClient()
            preprocessor = NewsPreprocessor()
            llm_engine = LLMEngine()
            report_generator = ReportGenerator()
            push_service = PushService()

            try:
                # Step 1: Fetch news
                logger.info("Fetching news from Bing API...")
                raw_items = await bing_client.fetch_all_feeds()

                # Step 2: Preprocess
                logger.info("Preprocessing news items...")
                cleaned_items = preprocessor.process_batch(raw_items)

                # Step 3: LLM processing
                logger.info("Processing with LLM...")
                llm_result = await llm_engine.process_news(cleaned_items)

                # Step 4: Generate reports
                logger.info("Generating reports...")
                markdown = report_generator.generate_markdown(
                    llm_result, report.report_date
                )
                json_content = report_generator.generate_json(
                    llm_result, report.report_date
                )

                # Update report
                report.content_markdown = markdown
                report.content_json = json_content
                report.tldr = llm_result.tldr
                report.news_count = report_generator.count_news_items(llm_result)
                report.status = "completed"
                report.completed_at = datetime.utcnow()
                await session.commit()

                # Step 5: Send push notifications
                devices_result = await session.execute(
                    select(Device.fcm_token).where(Device.is_active == True)
                )
                fcm_tokens = [row[0] for row in devices_result.fetchall()]

                if fcm_tokens:
                    logger.info(f"Sending push notifications to {len(fcm_tokens)} devices...")
                    await push_service.send_daily_report_notification(
                        fcm_tokens,
                        report.report_date.isoformat(),
                        llm_result.tldr,
                    )

                logger.info(f"Report generation completed: {report_id}")

            finally:
                await bing_client.close()
                await llm_engine.close()

        except Exception as e:
            logger.error(f"Report generation failed: {e}")
            report.status = "failed"
            report.error_message = str(e)
            await session.commit()


@router.get("", response_model=ReportListResponse)
async def list_reports(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
) -> ReportListResponse:
    """
    List all reports with pagination.

    Reports are sorted by date in descending order (newest first).
    """
    # Count total
    count_result = await session.execute(select(func.count(Report.id)))
    total = count_result.scalar() or 0

    # Fetch page
    offset = (page - 1) * page_size
    result = await session.execute(
        select(Report)
        .order_by(desc(Report.report_date))
        .offset(offset)
        .limit(page_size)
    )
    reports = result.scalars().all()

    return ReportListResponse(
        reports=[ReportSummary.model_validate(r) for r in reports],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/latest", response_model=ReportDetail)
async def get_latest_report(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ReportDetail:
    """Get the most recent completed report."""
    result = await session.execute(
        select(Report)
        .where(Report.status == "completed")
        .order_by(desc(Report.report_date))
        .limit(1)
    )
    report = result.scalar_one_or_none()

    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No completed reports found",
        )

    return _build_report_detail(report)


@router.get("/date/{report_date}", response_model=ReportDetail)
async def get_report_by_date(
    report_date: date,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ReportDetail:
    """Get report for a specific date."""
    result = await session.execute(
        select(Report).where(Report.report_date == report_date)
    )
    report = result.scalar_one_or_none()

    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report not found for date: {report_date}",
        )

    return _build_report_detail(report)


@router.get("/{report_id}", response_model=ReportDetail)
async def get_report(
    report_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ReportDetail:
    """Get report by ID."""
    result = await session.execute(
        select(Report).where(Report.id == report_id)
    )
    report = result.scalar_one_or_none()

    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found",
        )

    return _build_report_detail(report)


@router.post("/generate", response_model=ReportResponse)
async def trigger_report_generation(
    background_tasks: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    target_date: Optional[date] = Query(default=None),
) -> ReportResponse:
    """
    Manually trigger report generation.

    If target_date is not specified, generates report for today.
    Report generation runs in the background.
    """
    report_date = target_date or date.today()

    # Check if report already exists for this date
    result = await session.execute(
        select(Report).where(Report.report_date == report_date)
    )
    existing = result.scalar_one_or_none()

    if existing:
        if existing.status == "processing":
            return ReportResponse(
                id=existing.id,
                report_date=existing.report_date,
                status=existing.status,
                message="Report is already being generated",
            )
        elif existing.status == "completed":
            # Allow regeneration
            existing.status = "pending"
            existing.content_markdown = None
            existing.content_json = None
            existing.tldr = None
            existing.news_count = 0
            existing.error_message = None
            existing.completed_at = None
            await session.commit()

            background_tasks.add_task(generate_report_task, existing.id)

            return ReportResponse(
                id=existing.id,
                report_date=existing.report_date,
                status="pending",
                message="Report regeneration started",
            )

    # Create new report
    report = Report(report_date=report_date, status="pending")
    session.add(report)
    await session.commit()
    await session.refresh(report)

    # Start background generation
    background_tasks.add_task(generate_report_task, report.id)

    return ReportResponse(
        id=report.id,
        report_date=report.report_date,
        status=report.status,
        message="Report generation started",
    )


@router.get("/config/feeds", response_model=FeedsConfigResponse)
async def get_feeds_config() -> FeedsConfigResponse:
    """Get current feeds configuration."""
    feed_config = get_feed_config()

    feeds = []
    for feed in feed_config.feeds:
        feeds.append(
            FeedInfo(
                id=feed["id"],
                title=feed["title"],
                description=feed.get("description"),
                market=feed.get("market", "en-US"),
                priority=feed.get("priority", "medium"),
            )
        )

    return FeedsConfigResponse(feeds=feeds)


def _build_report_detail(report: Report) -> ReportDetail:
    """Build ReportDetail from Report model."""
    sections = []

    if report.content_json:
        for section_data in report.content_json.get("sections", []):
            items = []
            for item_data in section_data.get("items", []):
                items.append(
                    NewsItemResponse(
                        title=item_data.get("title", ""),
                        summary=item_data.get("summary", ""),
                        sources=[
                            SourceInfo(name=s["name"], url=s["url"])
                            for s in item_data.get("sources", [])
                        ],
                        priority=item_data.get("priority", "P1"),
                    )
                )
            sections.append(
                Section(
                    id=section_data.get("id", ""),
                    title=section_data.get("title", ""),
                    items=items,
                )
            )

    return ReportDetail(
        id=report.id,
        report_date=report.report_date,
        status=report.status,
        tldr=report.tldr,
        sections=sections,
        content_markdown=report.content_markdown,
        news_count=report.news_count,
        created_at=report.created_at,
        completed_at=report.completed_at,
    )
