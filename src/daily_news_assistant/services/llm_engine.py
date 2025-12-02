"""LLM engine for news processing using Google Gemini."""

import json
from dataclasses import dataclass, field
from typing import Optional

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from daily_news_assistant.config import Settings, get_settings
from daily_news_assistant.services.preprocessor import CleanedNewsItem
from daily_news_assistant.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class ProcessedNewsItem:
    """News item after LLM processing."""

    title: str
    summary: str
    sources: list[dict]  # [{"name": "...", "url": "..."}]
    priority: str  # P0, P1, P2
    category: str  # Section category
    published_at: Optional[str] = None


@dataclass
class LLMProcessingResult:
    """Result from LLM processing."""

    tldr: str
    sections: dict[str, list[ProcessedNewsItem]] = field(default_factory=dict)
    raw_response: Optional[str] = None


SYSTEM_PROMPT = """You are an expert news editor for a tech-savvy investor audience. Your job is to process raw news data and produce a high-quality daily intelligence brief.

## Your Tasks:
1. **Event Clustering**: Identify news articles about the same event from different sources and merge them into single entries.
2. **Priority Scoring**: Assign each item a priority:
   - P0 (Critical): Major global events, key tech company announcements (OpenAI, Google, Apple, Microsoft, NVIDIA), Fed decisions, major market crashes/rallies
   - P1 (Important): Industry trends, significant stock movements, notable tech developments
   - P2 (Low): Minor news, routine updates (filter these out unless very relevant)
3. **Summarization**: Write concise summaries (max 100 characters) focusing on the "what" and "why"
4. **Categorization**: Assign each item to ONE section

## Section Categories:
- "global_macro": Geopolitics, Fed/central bank news, global market trends
- "tech_ai": AI/ML developments, major tech company news (keep English technical terms like LLM, Agent, Transformer)
- "markets": Stock movements, earnings, individual company financial news
- "crypto": Cryptocurrency and blockchain news

## Output Rules:
- Keep English technical terms intact (LLM, GPT, API, etc.)
- For financial news: focus on numbers and direct causation
- Each summary must be ≤100 characters
- Filter out P2 items unless the day is very slow
- If information is insufficient, just list the title and source - DO NOT make up details

## Output Format:
Return ONLY valid JSON in this exact structure:
{
  "tldr": "One sentence summary of the most important event today",
  "sections": {
    "global_macro": [
      {
        "title": "Concise title",
        "summary": "Brief summary under 100 chars",
        "sources": [{"name": "Source Name", "url": "https://..."}],
        "priority": "P0"
      }
    ],
    "tech_ai": [...],
    "markets": [...],
    "crypto": [...]
  }
}

If there's no significant news, return:
{
  "tldr": "今日无重大关注事件",
  "sections": {}
}
"""


class LLMEngine:
    """LLM engine using Google Gemini for news processing."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(120.0),  # LLM calls can be slow
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _prepare_news_context(
        self, items: list[CleanedNewsItem]
    ) -> str:
        """Prepare news items as context for LLM."""
        context_items = []
        for i, item in enumerate(items, 1):
            context_items.append(
                f"[{i}] Topic: {item.topic_id}\n"
                f"Title: {item.title}\n"
                f"Description: {item.description}\n"
                f"Source: {item.provider}\n"
                f"URL: {item.url}\n"
                f"Published: {item.published_at.isoformat()}\n"
            )
        return "\n---\n".join(context_items)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
    )
    async def _call_gemini(self, prompt: str) -> str:
        """Call Gemini API."""
        client = await self._get_client()

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.settings.gemini_model}:generateContent"

        payload = {
            "contents": [
                {
                    "parts": [{"text": prompt}]
                }
            ],
            "generationConfig": {
                "temperature": 0.3,
                "topP": 0.8,
                "maxOutputTokens": 8192,
            },
        }

        try:
            response = await client.post(
                url,
                params={"key": self.settings.gemini_api_key},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

            # Extract text from response
            candidates = data.get("candidates", [])
            if not candidates:
                raise ValueError("No candidates in Gemini response")

            content = candidates[0].get("content", {})
            parts = content.get("parts", [])
            if not parts:
                raise ValueError("No parts in Gemini response")

            return parts[0].get("text", "")

        except httpx.HTTPStatusError as e:
            logger.error(f"Gemini API error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Failed to call Gemini: {e}")
            raise

    def _parse_llm_response(self, response: str) -> LLMProcessingResult:
        """Parse LLM response into structured result."""
        # Try to extract JSON from response
        try:
            # Handle markdown code blocks
            if "```json" in response:
                start = response.find("```json") + 7
                end = response.find("```", start)
                response = response[start:end].strip()
            elif "```" in response:
                start = response.find("```") + 3
                end = response.find("```", start)
                response = response[start:end].strip()

            data = json.loads(response)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            logger.debug(f"Raw response: {response[:500]}")
            return LLMProcessingResult(
                tldr="处理失败，请查看原始新闻",
                sections={},
                raw_response=response,
            )

        tldr = data.get("tldr", "今日无重大关注事件")
        sections: dict[str, list[ProcessedNewsItem]] = {}

        for section_id, items in data.get("sections", {}).items():
            if not items:
                continue

            processed_items = []
            for item in items:
                processed_items.append(
                    ProcessedNewsItem(
                        title=item.get("title", ""),
                        summary=item.get("summary", ""),
                        sources=item.get("sources", []),
                        priority=item.get("priority", "P1"),
                        category=section_id,
                    )
                )
            sections[section_id] = processed_items

        return LLMProcessingResult(
            tldr=tldr,
            sections=sections,
            raw_response=response,
        )

    async def process_news(
        self, items: list[CleanedNewsItem]
    ) -> LLMProcessingResult:
        """Process cleaned news items through LLM."""
        if not items:
            logger.info("No items to process")
            return LLMProcessingResult(
                tldr="今日无重大关注事件",
                sections={},
            )

        logger.info(f"Processing {len(items)} news items through LLM...")

        # Prepare context
        context = self._prepare_news_context(items)

        # Build prompt
        prompt = f"""{SYSTEM_PROMPT}

## News Items to Process:
{context}

Now process these news items and return the JSON output:"""

        # Call LLM
        response = await self._call_gemini(prompt)

        # Parse response
        result = self._parse_llm_response(response)

        # Log summary
        total_items = sum(len(items) for items in result.sections.values())
        logger.info(
            f"LLM processing complete: {total_items} items in "
            f"{len(result.sections)} sections"
        )

        return result
