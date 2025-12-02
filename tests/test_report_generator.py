"""Tests for the report generator service."""

from datetime import date

import pytest

from daily_news_assistant.services.llm_engine import LLMProcessingResult, ProcessedNewsItem
from daily_news_assistant.services.report_generator import ReportGenerator


class TestReportGenerator:
    """Test cases for ReportGenerator."""

    @pytest.fixture
    def sample_llm_result(self):
        """Sample LLM processing result."""
        return LLMProcessingResult(
            tldr="OpenAI released GPT-5 with significant improvements",
            sections={
                "tech_ai": [
                    ProcessedNewsItem(
                        title="GPT-5 Released",
                        summary="OpenAI's new model shows 50% improvement",
                        sources=[{"name": "TechCrunch", "url": "https://tc.com/1"}],
                        priority="P0",
                        category="tech_ai",
                    ),
                ],
                "global_macro": [
                    ProcessedNewsItem(
                        title="Fed Rate Decision",
                        summary="Interest rates raised by 25 basis points",
                        sources=[{"name": "Bloomberg", "url": "https://bb.com/1"}],
                        priority="P1",
                        category="global_macro",
                    ),
                ],
            },
        )

    def test_generate_markdown(self, sample_llm_result):
        """Test markdown generation."""
        generator = ReportGenerator()
        report_date = date(2024, 1, 15)

        markdown = generator.generate_markdown(sample_llm_result, report_date)

        assert "# 📰 每日情报简报" in markdown
        assert "2024-01-15" in markdown
        assert "TL;DR" in markdown
        assert "GPT-5" in markdown
        assert "OpenAI released GPT-5" in markdown

    def test_generate_json(self, sample_llm_result):
        """Test JSON generation."""
        generator = ReportGenerator()
        report_date = date(2024, 1, 15)

        json_output = generator.generate_json(sample_llm_result, report_date)

        assert json_output["report_date"] == "2024-01-15"
        assert json_output["tldr"] == "OpenAI released GPT-5 with significant improvements"
        assert len(json_output["sections"]) == 2
        assert json_output["news_count"] == 2

    def test_section_ordering(self, sample_llm_result):
        """Test that sections are ordered correctly."""
        generator = ReportGenerator()

        json_output = generator.generate_json(sample_llm_result)

        # global_macro should come before tech_ai based on order config
        section_ids = [s["id"] for s in json_output["sections"]]
        assert section_ids.index("global_macro") < section_ids.index("tech_ai")

    def test_priority_indicators_in_markdown(self, sample_llm_result):
        """Test that P0 items have priority indicator in markdown."""
        generator = ReportGenerator()

        markdown = generator.generate_markdown(sample_llm_result)

        # P0 items should have red indicator
        assert "🔴" in markdown

    def test_count_news_items(self, sample_llm_result):
        """Test counting news items."""
        generator = ReportGenerator()

        count = generator.count_news_items(sample_llm_result)
        assert count == 2

    def test_empty_result(self):
        """Test handling empty result."""
        generator = ReportGenerator()
        empty_result = LLMProcessingResult(
            tldr="今日无重大关注事件",
            sections={},
        )

        markdown = generator.generate_markdown(empty_result)
        json_output = generator.generate_json(empty_result)

        assert "今日无重大关注事件" in markdown
        assert json_output["news_count"] == 0
        assert len(json_output["sections"]) == 0
