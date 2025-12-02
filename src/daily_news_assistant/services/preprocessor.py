"""News preprocessing and cleaning service."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from daily_news_assistant.config import FeedConfig, get_feed_config
from daily_news_assistant.services.bing_client import RawNewsItem
from daily_news_assistant.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class CleanedNewsItem:
    """Cleaned and validated news item."""

    title: str
    description: str
    url: str
    provider: str
    published_at: datetime
    topic_id: str
    image_url: Optional[str] = None


class NewsPreprocessor:
    """Preprocessor for cleaning and filtering raw news items."""

    def __init__(self, feed_config: Optional[FeedConfig] = None):
        self.feed_config = feed_config or get_feed_config()
        self._seen_urls: set[str] = set()

    def _is_blacklisted_provider(self, provider: str) -> bool:
        """Check if provider is blacklisted."""
        blacklist = self.feed_config.blacklist_providers
        provider_lower = provider.lower()
        return any(bp.lower() in provider_lower for bp in blacklist)

    def _contains_blacklisted_keyword(self, title: str) -> bool:
        """Check if title contains blacklisted keywords."""
        blacklist = self.feed_config.blacklist_keywords
        title_lower = title.lower()
        return any(kw.lower() in title_lower for kw in blacklist)

    def _is_too_old(self, published_at: datetime) -> bool:
        """Check if news is older than configured threshold."""
        max_age_hours = self.feed_config.max_news_age_hours
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)

        # Ensure published_at is timezone-aware
        if published_at.tzinfo is None:
            published_at = published_at.replace(tzinfo=timezone.utc)

        return published_at < cutoff

    def _is_duplicate_url(self, url: str) -> bool:
        """Check if URL has already been seen."""
        normalized_url = url.rstrip("/").lower()
        if normalized_url in self._seen_urls:
            return True
        self._seen_urls.add(normalized_url)
        return False

    def _clean_text(self, text: str) -> str:
        """Clean and normalize text."""
        if not text:
            return ""
        # Remove extra whitespace
        text = " ".join(text.split())
        # Trim to reasonable length
        return text.strip()

    def process_item(self, item: RawNewsItem) -> Optional[CleanedNewsItem]:
        """Process a single news item through all filters."""
        # Check blacklisted provider
        if self._is_blacklisted_provider(item.provider):
            logger.debug(f"Filtered (provider blacklist): {item.provider}")
            return None

        # Check blacklisted keywords in title
        if self._contains_blacklisted_keyword(item.title):
            logger.debug(f"Filtered (keyword blacklist): {item.title[:50]}...")
            return None

        # Check if too old
        if self._is_too_old(item.published_at):
            logger.debug(f"Filtered (too old): {item.title[:50]}...")
            return None

        # Check duplicate URL
        if self._is_duplicate_url(item.url):
            logger.debug(f"Filtered (duplicate URL): {item.url[:50]}...")
            return None

        # Validate required fields
        if not item.title or not item.url:
            logger.debug("Filtered (missing required fields)")
            return None

        return CleanedNewsItem(
            title=self._clean_text(item.title),
            description=self._clean_text(item.description),
            url=item.url,
            provider=item.provider,
            published_at=item.published_at,
            topic_id=item.topic_id,
            image_url=item.image_url,
        )

    def process_batch(self, items: list[RawNewsItem]) -> list[CleanedNewsItem]:
        """Process a batch of news items."""
        # Reset seen URLs for new batch
        self._seen_urls.clear()

        cleaned_items = []
        filtered_counts = {
            "provider": 0,
            "keyword": 0,
            "age": 0,
            "duplicate": 0,
            "invalid": 0,
        }

        for item in items:
            result = self.process_item(item)
            if result is not None:
                cleaned_items.append(result)

        total_filtered = len(items) - len(cleaned_items)
        logger.info(
            f"Preprocessing complete: {len(cleaned_items)} items kept, "
            f"{total_filtered} items filtered"
        )

        return cleaned_items

    def group_by_topic(
        self, items: list[CleanedNewsItem]
    ) -> dict[str, list[CleanedNewsItem]]:
        """Group cleaned items by their topic ID."""
        grouped: dict[str, list[CleanedNewsItem]] = {}

        for item in items:
            if item.topic_id not in grouped:
                grouped[item.topic_id] = []
            grouped[item.topic_id].append(item)

        return grouped
