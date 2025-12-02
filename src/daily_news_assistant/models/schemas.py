"""Pydantic schemas for API request/response models."""

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field


# Device schemas
class DeviceCreate(BaseModel):
    """Request model for device registration."""

    platform: str = Field(
        ...,
        pattern="^(ios|android)$",
        description="Device platform: ios or android",
    )
    fcm_token: str = Field(
        ...,
        min_length=10,
        max_length=500,
        description="Firebase Cloud Messaging token",
    )
    device_name: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Optional device name",
    )


class DeviceUpdate(BaseModel):
    """Request model for device update."""

    fcm_token: Optional[str] = Field(
        default=None,
        min_length=10,
        max_length=500,
        description="New FCM token",
    )
    device_name: Optional[str] = Field(
        default=None,
        max_length=100,
        description="New device name",
    )
    is_active: Optional[bool] = Field(
        default=None,
        description="Whether device is active",
    )


class DeviceResponse(BaseModel):
    """Response model for device."""

    id: str
    platform: str
    device_name: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# News item schemas
class SourceInfo(BaseModel):
    """Information about a news source."""

    name: str = Field(..., description="Source/provider name")
    url: str = Field(..., description="Article URL")


class NewsItemResponse(BaseModel):
    """Response model for a processed news item."""

    title: str = Field(..., description="News title")
    summary: str = Field(..., description="Brief summary (≤100 chars)")
    sources: list[SourceInfo] = Field(
        default_factory=list,
        description="List of sources (for merged news)",
    )
    priority: str = Field(
        default="P1",
        pattern="^(P0|P1|P2)$",
        description="Priority level",
    )
    published_at: Optional[datetime] = Field(
        default=None,
        description="Publication time",
    )


class Section(BaseModel):
    """A section/category in the report."""

    id: str = Field(..., description="Section ID")
    title: str = Field(..., description="Section title with emoji")
    items: list[NewsItemResponse] = Field(
        default_factory=list,
        description="News items in this section",
    )


# Report schemas
class ReportSummary(BaseModel):
    """Summary model for report listing."""

    id: str
    report_date: date
    status: str
    tldr: Optional[str]
    news_count: int
    created_at: datetime
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class ReportDetail(BaseModel):
    """Detailed report response."""

    id: str
    report_date: date
    status: str
    tldr: Optional[str]
    sections: list[Section] = Field(
        default_factory=list,
        description="Report sections by category",
    )
    content_markdown: Optional[str] = Field(
        default=None,
        description="Full markdown content",
    )
    news_count: int
    created_at: datetime
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class ReportListResponse(BaseModel):
    """Response model for report listing."""

    reports: list[ReportSummary]
    total: int
    page: int
    page_size: int


class ReportResponse(BaseModel):
    """Generic report response."""

    id: str
    report_date: date
    status: str
    message: Optional[str] = None

    model_config = {"from_attributes": True}


# Feed config schemas
class FeedInfo(BaseModel):
    """Feed configuration info."""

    id: str
    title: str
    description: Optional[str]
    market: str
    priority: str


class FeedsConfigResponse(BaseModel):
    """Response model for feeds configuration."""

    feeds: list[FeedInfo]


# Health check schemas
class HealthResponse(BaseModel):
    """Response model for health check."""

    status: str = Field(default="healthy")
    version: str
    database: str = Field(default="connected")
    scheduler: str = Field(default="running")
    timestamp: datetime


# Error schemas
class ErrorResponse(BaseModel):
    """Standard error response."""

    error: str
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
