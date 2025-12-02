"""Report generator for creating markdown and JSON reports."""

from datetime import date, datetime
from typing import Optional

from daily_news_assistant.services.llm_engine import LLMProcessingResult, ProcessedNewsItem
from daily_news_assistant.utils.logger import get_logger

logger = get_logger(__name__)


# Section display configuration
SECTION_CONFIG = {
    "global_macro": {
        "title": "🌍 全球 / 宏观 (Global & Macro)",
        "order": 1,
    },
    "tech_ai": {
        "title": "🤖 硬核科技 (Tech & AI)",
        "order": 2,
    },
    "markets": {
        "title": "💰 市场动态 (Markets)",
        "order": 3,
    },
    "crypto": {
        "title": "🪙 加密货币 (Crypto)",
        "order": 4,
    },
}


class ReportGenerator:
    """Generator for creating news reports in various formats."""

    def __init__(self):
        pass

    def _format_news_item_markdown(self, item: ProcessedNewsItem) -> str:
        """Format a single news item as markdown."""
        # Priority indicator
        priority_indicator = ""
        if item.priority == "P0":
            priority_indicator = "🔴 "
        elif item.priority == "P1":
            priority_indicator = ""

        # Format sources
        sources_md = ", ".join(
            f"[{s['name']}]({s['url']})" for s in item.sources
        )

        return f"- {priority_indicator}**{item.title}**: {item.summary} ({sources_md})"

    def generate_markdown(
        self,
        result: LLMProcessingResult,
        report_date: Optional[date] = None,
    ) -> str:
        """Generate markdown report from LLM processing result."""
        if report_date is None:
            report_date = date.today()

        lines = [
            f"# 📰 每日情报简报",
            f"**日期**: {report_date.strftime('%Y-%m-%d')}",
            "",
            "---",
            "",
            "## 💡 TL;DR",
            "",
            f"> {result.tldr}",
            "",
        ]

        # Sort sections by configured order
        sorted_sections = sorted(
            result.sections.items(),
            key=lambda x: SECTION_CONFIG.get(x[0], {}).get("order", 99),
        )

        for section_id, items in sorted_sections:
            if not items:
                continue

            config = SECTION_CONFIG.get(section_id, {})
            title = config.get("title", section_id)

            lines.append("---")
            lines.append("")
            lines.append(f"## {title}")
            lines.append("")

            # Sort items by priority
            priority_order = {"P0": 0, "P1": 1, "P2": 2}
            sorted_items = sorted(
                items, key=lambda x: priority_order.get(x.priority, 99)
            )

            for item in sorted_items:
                lines.append(self._format_news_item_markdown(item))
            lines.append("")

        # Footer
        lines.extend([
            "---",
            "",
            f"*Generated at {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC*",
            "",
            "*Powered by Daily News Assistant*",
        ])

        return "\n".join(lines)

    def generate_json(
        self,
        result: LLMProcessingResult,
        report_date: Optional[date] = None,
    ) -> dict:
        """Generate JSON report for API consumption."""
        if report_date is None:
            report_date = date.today()

        sections = []

        # Sort sections by configured order
        sorted_sections = sorted(
            result.sections.items(),
            key=lambda x: SECTION_CONFIG.get(x[0], {}).get("order", 99),
        )

        for section_id, items in sorted_sections:
            if not items:
                continue

            config = SECTION_CONFIG.get(section_id, {})

            # Sort items by priority
            priority_order = {"P0": 0, "P1": 1, "P2": 2}
            sorted_items = sorted(
                items, key=lambda x: priority_order.get(x.priority, 99)
            )

            section_items = []
            for item in sorted_items:
                section_items.append({
                    "title": item.title,
                    "summary": item.summary,
                    "sources": item.sources,
                    "priority": item.priority,
                })

            sections.append({
                "id": section_id,
                "title": config.get("title", section_id),
                "items": section_items,
            })

        return {
            "report_date": report_date.isoformat(),
            "tldr": result.tldr,
            "sections": sections,
            "news_count": sum(len(items) for items in result.sections.values()),
            "generated_at": datetime.utcnow().isoformat(),
        }

    def count_news_items(self, result: LLMProcessingResult) -> int:
        """Count total news items in result."""
        return sum(len(items) for items in result.sections.values())
