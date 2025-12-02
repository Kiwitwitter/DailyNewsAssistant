"""Tests for the preprocessor service."""

from datetime import datetime, timedelta, timezone

import pytest

from daily_news_assistant.services.preprocessor import NewsPreprocessor, CleanedNewsItem
from daily_news_assistant.services.bing_client import RawNewsItem


class TestNewsPreprocessor:
    """Test cases for NewsPreprocessor."""

    def test_blacklist_provider_filter(self, sample_raw_news_items):
        """Test that blacklisted providers are filtered."""
        preprocessor = NewsPreprocessor()

        # PRNewswire should be filtered
        result = preprocessor.process_batch(sample_raw_news_items)

        # PRNewswire item should be filtered out
        assert len(result) < len(sample_raw_news_items)
        assert not any(item.provider == "PRNewswire" for item in result)

    def test_blacklist_keyword_filter(self, sample_raw_news_items):
        """Test that blacklisted keywords in title are filtered."""
        preprocessor = NewsPreprocessor()

        result = preprocessor.process_batch(sample_raw_news_items)

        # "Best Deals" item should be filtered
        assert not any("Best Deals" in item.title for item in result)

    def test_old_news_filter(self):
        """Test that news older than threshold is filtered."""
        preprocessor = NewsPreprocessor()

        old_news = RawNewsItem(
            title="Old news",
            description="This is old.",
            url="https://example.com/old",
            provider="ValidSource",
            published_at=datetime.now(timezone.utc) - timedelta(hours=48),
            topic_id="test",
        )

        result = preprocessor.process_batch([old_news])
        assert len(result) == 0

    def test_duplicate_url_filter(self):
        """Test that duplicate URLs are filtered."""
        preprocessor = NewsPreprocessor()

        items = [
            RawNewsItem(
                title="News 1",
                description="Description 1",
                url="https://example.com/same",
                provider="Source1",
                published_at=datetime.now(timezone.utc),
                topic_id="test",
            ),
            RawNewsItem(
                title="News 2",
                description="Description 2",
                url="https://example.com/same",
                provider="Source2",
                published_at=datetime.now(timezone.utc),
                topic_id="test",
            ),
        ]

        result = preprocessor.process_batch(items)
        assert len(result) == 1

    def test_valid_item_passes(self):
        """Test that valid items pass through preprocessing."""
        preprocessor = NewsPreprocessor()

        valid_item = RawNewsItem(
            title="Valid news title",
            description="Valid description",
            url="https://example.com/valid",
            provider="ValidSource",
            published_at=datetime.now(timezone.utc),
            topic_id="test",
        )

        result = preprocessor.process_batch([valid_item])
        assert len(result) == 1
        assert result[0].title == "Valid news title"

    def test_group_by_topic(self, sample_cleaned_news_items):
        """Test grouping items by topic."""
        preprocessor = NewsPreprocessor()

        grouped = preprocessor.group_by_topic(sample_cleaned_news_items)

        assert "tech_ai" in grouped
        assert "finance_macro" in grouped
        assert len(grouped["tech_ai"]) == 1
        assert len(grouped["finance_macro"]) == 1

    def test_clean_text(self):
        """Test text cleaning."""
        preprocessor = NewsPreprocessor()

        # Test whitespace normalization
        cleaned = preprocessor._clean_text("  Multiple   spaces   here  ")
        assert cleaned == "Multiple spaces here"

    def test_empty_title_filtered(self):
        """Test that items with empty titles are filtered."""
        preprocessor = NewsPreprocessor()

        item = RawNewsItem(
            title="",
            description="Has description",
            url="https://example.com/notitle",
            provider="ValidSource",
            published_at=datetime.now(timezone.utc),
            topic_id="test",
        )

        result = preprocessor.process_batch([item])
        assert len(result) == 0
