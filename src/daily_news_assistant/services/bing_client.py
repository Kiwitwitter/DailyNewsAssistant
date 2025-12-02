"""Bing News Search API client."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from daily_news_assistant.config import FeedConfig, Settings, get_feed_config, get_settings
from daily_news_assistant.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class RawNewsItem:
    """Raw news item from Bing API."""

    title: str
    description: str
    url: str
    provider: str
    published_at: datetime
    topic_id: str
    image_url: Optional[str] = None


class BingNewsClient:
    """Client for Bing News Search API."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        feed_config: Optional[FeedConfig] = None,
    ):
        self.settings = settings or get_settings()
        self.feed_config = feed_config or get_feed_config(self.settings)
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0),
                headers={
                    "Ocp-Apim-Subscription-Key": self.settings.bing_api_key,
                },
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    async def _fetch_feed(self, feed: dict) -> list[RawNewsItem]:
        """Fetch news for a single feed configuration."""
        client = await self._get_client()

        params = {
            "q": feed["bing_query"],
            "mkt": feed.get("market", "en-US"),
            "freshness": feed.get("freshness", "Day"),
            "count": feed.get("count", 20),
            "sortBy": "Date",
        }

        try:
            response = await client.get(
                self.settings.bing_api_endpoint,
                params=params,
            )
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPStatusError as e:
            logger.error(
                f"Bing API error for feed {feed['id']}: {e.response.status_code}"
            )
            raise
        except Exception as e:
            logger.error(f"Failed to fetch feed {feed['id']}: {e}")
            raise

        items = []
        for article in data.get("value", []):
            try:
                # Parse published date
                date_str = article.get("datePublished", "")
                if date_str:
                    published_at = datetime.fromisoformat(
                        date_str.replace("Z", "+00:00")
                    )
                else:
                    published_at = datetime.utcnow()

                # Extract provider name
                providers = article.get("provider", [])
                provider_name = providers[0].get("name", "Unknown") if providers else "Unknown"

                # Extract image URL if available
                image = article.get("image", {})
                thumbnail = image.get("thumbnail", {})
                image_url = thumbnail.get("contentUrl")

                items.append(
                    RawNewsItem(
                        title=article.get("name", ""),
                        description=article.get("description", ""),
                        url=article.get("url", ""),
                        provider=provider_name,
                        published_at=published_at,
                        topic_id=feed["id"],
                        image_url=image_url,
                    )
                )
            except Exception as e:
                logger.warning(f"Failed to parse article: {e}")
                continue

        logger.info(f"Fetched {len(items)} items for feed '{feed['id']}'")
        return items

    async def fetch_all_feeds(self) -> list[RawNewsItem]:
        """Fetch news from all configured feeds in parallel."""
        feeds = self.feed_config.feeds

        if not feeds:
            logger.warning("No feeds configured")
            return []

        logger.info(f"Fetching {len(feeds)} feeds in parallel...")

        # Create tasks for parallel execution
        tasks = [self._fetch_feed(feed) for feed in feeds]

        # Gather results, allowing some feeds to fail
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_items = []
        for feed, result in zip(feeds, results):
            if isinstance(result, Exception):
                logger.error(f"Feed '{feed['id']}' failed: {result}")
                continue
            all_items.extend(result)

        logger.info(f"Total raw items fetched: {len(all_items)}")
        return all_items

    async def fetch_single_feed(self, feed_id: str) -> list[RawNewsItem]:
        """Fetch news for a specific feed by ID."""
        feeds = self.feed_config.feeds
        feed = next((f for f in feeds if f["id"] == feed_id), None)

        if feed is None:
            raise ValueError(f"Feed not found: {feed_id}")

        return await self._fetch_feed(feed)
