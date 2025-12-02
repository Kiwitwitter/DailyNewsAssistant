"""Pytest configuration and fixtures."""

import asyncio
from datetime import datetime, timezone
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from daily_news_assistant.models.database import Base


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create an in-memory database session for testing."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
def sample_raw_news_items():
    """Sample raw news items for testing."""
    from daily_news_assistant.services.bing_client import RawNewsItem

    return [
        RawNewsItem(
            title="OpenAI releases GPT-5",
            description="OpenAI has announced the release of GPT-5 with improved capabilities.",
            url="https://example.com/gpt5",
            provider="TechCrunch",
            published_at=datetime.now(timezone.utc),
            topic_id="tech_ai",
        ),
        RawNewsItem(
            title="Fed raises interest rates",
            description="The Federal Reserve has raised interest rates by 0.25%.",
            url="https://example.com/fed",
            provider="Bloomberg",
            published_at=datetime.now(timezone.utc),
            topic_id="finance_macro",
        ),
        RawNewsItem(
            title="Best Deals on Black Friday",
            description="Check out these amazing deals.",
            url="https://example.com/deals",
            provider="PRNewswire",
            published_at=datetime.now(timezone.utc),
            topic_id="tech_dev",
        ),
    ]


@pytest.fixture
def sample_cleaned_news_items():
    """Sample cleaned news items for testing."""
    from daily_news_assistant.services.preprocessor import CleanedNewsItem

    return [
        CleanedNewsItem(
            title="OpenAI releases GPT-5",
            description="OpenAI has announced the release of GPT-5 with improved capabilities.",
            url="https://example.com/gpt5",
            provider="TechCrunch",
            published_at=datetime.now(timezone.utc),
            topic_id="tech_ai",
        ),
        CleanedNewsItem(
            title="Fed raises interest rates",
            description="The Federal Reserve has raised interest rates by 0.25%.",
            url="https://example.com/fed",
            provider="Bloomberg",
            published_at=datetime.now(timezone.utc),
            topic_id="finance_macro",
        ),
    ]
