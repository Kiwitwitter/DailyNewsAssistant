"""SQLAlchemy database models."""

import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    Index,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
from sqlalchemy.ext.asyncio import AsyncAttrs, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from daily_news_assistant.config import get_settings


class Base(AsyncAttrs, DeclarativeBase):
    """Base class for all database models."""

    pass


class Device(Base):
    """Mobile device registration for push notifications."""

    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    platform: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="Platform: ios or android",
    )
    fcm_token: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        unique=True,
        comment="Firebase Cloud Messaging token",
    )
    device_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Optional device name for identification",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether the device is active for notifications",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    __table_args__ = (Index("idx_device_fcm_token", "fcm_token"),)


class Report(Base):
    """Daily news report."""

    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    report_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        unique=True,
        comment="The date this report covers",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        nullable=False,
        comment="Report status: pending, processing, completed, failed",
    )
    content_markdown: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Markdown content of the report",
    )
    content_json: Mapped[Optional[dict]] = mapped_column(
        SQLiteJSON,
        nullable=True,
        comment="Structured JSON content for app consumption",
    )
    tldr: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="One-line executive summary",
    )
    news_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
        comment="Number of news items in this report",
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Error message if status is failed",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=func.now(),
        nullable=False,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
        comment="When the report generation completed",
    )

    __table_args__ = (
        Index("idx_report_date", "report_date"),
        Index("idx_report_status", "status"),
    )


class NewsItem(Base):
    """Raw news item for deduplication tracking."""

    __tablename__ = "news_items"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    url: Mapped[str] = mapped_column(
        String(2000),
        nullable=False,
        unique=True,
        comment="News article URL (unique constraint for dedup)",
    )
    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="News article title",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="News article description/summary",
    )
    source: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        comment="News provider/source name",
    )
    topic_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Feed topic ID this news belongs to",
    )
    published_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        comment="When the news was published",
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=func.now(),
        nullable=False,
        comment="When we fetched this news",
    )

    __table_args__ = (
        Index("idx_news_url", "url"),
        Index("idx_news_topic", "topic_id"),
        Index("idx_news_published", "published_at"),
    )


# Database engine and session factory
_engine = None
_session_factory = None


async def get_engine():
    """Get or create the database engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            echo=settings.debug,
        )
    return _engine


async def get_session_factory():
    """Get or create the session factory."""
    global _session_factory
    if _session_factory is None:
        engine = await get_engine()
        _session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return _session_factory


async def init_db():
    """Initialize the database and create all tables."""
    engine = await get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db_session():
    """Get a database session."""
    session_factory = await get_session_factory()
    async with session_factory() as session:
        yield session
