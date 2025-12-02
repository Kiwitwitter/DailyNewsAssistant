"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import Optional

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Bing API
    bing_api_key: str = Field(..., description="Bing News Search API key")
    bing_api_endpoint: str = Field(
        default="https://api.bing.microsoft.com/v7.0/news/search",
        description="Bing News Search API endpoint",
    )

    # Gemini API
    gemini_api_key: str = Field(..., description="Google Gemini API key")
    gemini_model: str = Field(
        default="gemini-1.5-flash",
        description="Gemini model to use",
    )

    # Firebase
    firebase_credentials_path: Optional[str] = Field(
        default=None,
        description="Path to Firebase credentials JSON file",
    )

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./data/news.db",
        description="Database connection URL",
    )

    # Server
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, description="Server port")
    debug: bool = Field(default=False, description="Debug mode")

    # Scheduler - Unix cron format: "minute hour day month day_of_week"
    # Examples:
    #   "0 8 * * *"     - Every day at 8:00 AM
    #   "0 8,20 * * *"  - Every day at 8:00 AM and 8:00 PM
    #   "*/30 * * * *"  - Every 30 minutes
    #   "0 9 * * 1-5"   - Weekdays at 9:00 AM
    scheduler_cron: str = Field(
        default="0 8 * * *",
        description="Cron expression (minute hour day month day_of_week)",
    )
    scheduler_timezone: str = Field(
        default="Asia/Shanghai",
        description="Scheduler timezone",
    )

    # Feeds config path
    feeds_config_path: str = Field(
        default="./config/feeds.yaml",
        description="Path to feeds configuration file",
    )


class FeedConfig:
    """Feed configuration loaded from YAML file."""

    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self._config: dict = {}
        self._load_config()

    def _load_config(self) -> None:
        """Load configuration from YAML file."""
        if self.config_path.exists():
            with open(self.config_path, "r", encoding="utf-8") as f:
                self._config = yaml.safe_load(f) or {}
        else:
            self._config = {"system": {}, "blacklist": {}, "feeds": []}

    def reload(self) -> None:
        """Reload configuration from file."""
        self._load_config()

    @property
    def system(self) -> dict:
        """Get system configuration."""
        return self._config.get("system", {})

    @property
    def blacklist(self) -> dict:
        """Get blacklist configuration."""
        return self._config.get("blacklist", {})

    @property
    def blacklist_providers(self) -> list[str]:
        """Get blacklisted providers."""
        return self.blacklist.get("providers", [])

    @property
    def blacklist_keywords(self) -> list[str]:
        """Get blacklisted keywords."""
        return self.blacklist.get("keywords", [])

    @property
    def feeds(self) -> list[dict]:
        """Get feed configurations."""
        return self._config.get("feeds", [])

    @property
    def deduplication_threshold(self) -> float:
        """Get deduplication threshold."""
        return self.system.get("deduplication_threshold", 0.8)

    @property
    def max_news_age_hours(self) -> int:
        """Get maximum news age in hours."""
        return self.system.get("max_news_age_hours", 24)


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


def get_feed_config(settings: Optional[Settings] = None) -> FeedConfig:
    """Get feed configuration instance."""
    if settings is None:
        settings = get_settings()
    return FeedConfig(settings.feeds_config_path)
