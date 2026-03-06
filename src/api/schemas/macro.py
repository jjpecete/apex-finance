"""Macro, calendar, news, COT, and sentiment response schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from src.api.schemas.common import PaginatedResponse


class MacroContextResponse(BaseModel):
    """Consolidated macro-economic data."""

    fed_funds_rate: str | None = None
    ecb_deposit_rate: str | None = None
    rate_differential: str | None = None
    us_cpi_yoy: str | None = None
    eu_cpi_yoy: str | None = None
    us_gdp_qoq: str | None = None
    eu_gdp_qoq: str | None = None
    updated_at: datetime | None = None


class CalendarEventResponse(BaseModel):
    """Single economic calendar event."""

    event_time: datetime
    country: str
    event_name: str
    impact: str
    actual: str | None = None
    forecast: str | None = None
    previous: str | None = None


class CalendarListResponse(BaseModel):
    """Economic calendar response."""

    date: str
    events: list[CalendarEventResponse]


class NewsArticleResponse(BaseModel):
    """Single news article."""

    published_at: datetime
    headline: str
    summary: str | None = None
    source: str | None = None
    sentiment_score: str | None = None


class NewsListResponse(PaginatedResponse[NewsArticleResponse]):
    """Paginated news list response."""

    pass


class COTResponse(BaseModel):
    """COT positioning data."""

    instrument: str
    report_date: str
    net_speculative: int | None = None
    net_spec_pct_52w: str | None = None
    long_positions: int | None = None
    short_positions: int | None = None


class SentimentResponse(BaseModel):
    """Combined sentiment data (retail + news)."""

    pair: str
    long_pct: str | None = None
    short_pct: str | None = None
    total_positions: int | None = None
    news_sentiment: str | None = None
    news_sentiment_label: str | None = None
    cot_net_speculative: int | None = None
    cot_pct_52w: str | None = None
    updated_at: datetime | None = None
