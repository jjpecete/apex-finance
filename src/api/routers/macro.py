"""Macro, calendar, news, COT, and sentiment endpoints."""

from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from src.api.deps import get_db_session
from src.api.schemas.common import PaginationMeta
from src.api.schemas.macro import (
    CalendarEventResponse,
    CalendarListResponse,
    COTResponse,
    MacroContextResponse,
    NewsArticleResponse,
    NewsListResponse,
    SentimentResponse,
)
from src.data.models import EconomicEvent, NewsArticle
from src.data.repository import get_latest_cot, get_latest_macro, get_latest_sentiment

router = APIRouter(prefix="/api/macro", tags=["macro"])


@router.get("/context", response_model=MacroContextResponse)
async def get_macro_context(
    session: Session = Depends(get_db_session),
) -> MacroContextResponse:
    """Return consolidated macro-economic data."""
    fed = get_latest_macro(session, "fed_funds_rate", "US")
    ecb = get_latest_macro(session, "ecb_deposit_rate", "EU")
    us_cpi = get_latest_macro(session, "us_cpi_yoy", "US")
    eu_cpi = get_latest_macro(session, "eu_cpi_yoy", "EU")
    us_gdp = get_latest_macro(session, "us_gdp_qoq", "US")
    eu_gdp = get_latest_macro(session, "eu_gdp_qoq", "EU")

    fed_val = float(fed.value) if fed else None
    ecb_val = float(ecb.value) if ecb else None
    rate_diff = str(round(fed_val - ecb_val, 2)) if fed_val and ecb_val else None

    latest_date = None
    for m in [fed, ecb, us_cpi, eu_cpi, us_gdp, eu_gdp]:
        if m and (latest_date is None or m.date > latest_date):
            latest_date = m.date

    return MacroContextResponse(
        fed_funds_rate=str(fed.value) if fed else None,
        ecb_deposit_rate=str(ecb.value) if ecb else None,
        rate_differential=rate_diff,
        us_cpi_yoy=str(us_cpi.value) if us_cpi else None,
        eu_cpi_yoy=str(eu_cpi.value) if eu_cpi else None,
        us_gdp_qoq=str(us_gdp.value) if us_gdp else None,
        eu_gdp_qoq=str(eu_gdp.value) if eu_gdp else None,
        updated_at=datetime.combine(latest_date, datetime.min.time()) if latest_date else None,
    )


@router.get("/calendar", response_model=CalendarListResponse)
async def get_economic_calendar(
    date_str: str | None = Query(default=None, alias="date"),
    impact: str | None = None,
    session: Session = Depends(get_db_session),
) -> CalendarListResponse:
    """Return economic events for a date."""
    target_date = date_str or date.today().isoformat()

    stmt = select(EconomicEvent).where(
        EconomicEvent.event_time >= f"{target_date}T00:00:00",
        EconomicEvent.event_time < f"{target_date}T23:59:59",
    )
    if impact:
        stmt = stmt.where(EconomicEvent.impact == impact)
    stmt = stmt.order_by(EconomicEvent.event_time)

    events = list(session.scalars(stmt).all())
    return CalendarListResponse(
        date=target_date,
        events=[
            CalendarEventResponse(
                event_time=e.event_time,
                country=e.country,
                event_name=e.event_name,
                impact=e.impact,
                actual=str(e.actual) if e.actual is not None else None,
                forecast=str(e.forecast) if e.forecast is not None else None,
                previous=str(e.previous) if e.previous is not None else None,
            )
            for e in events
        ],
    )


@router.get("/news", response_model=NewsListResponse)
async def get_news(
    offset: int = 0,
    limit: int = 20,
    session: Session = Depends(get_db_session),
) -> NewsListResponse:
    """Return recent news headlines with sentiment."""
    stmt = select(NewsArticle).order_by(desc(NewsArticle.published_at)).offset(offset).limit(limit)
    articles = list(session.scalars(stmt).all())

    count_stmt = select(NewsArticle)
    total = len(list(session.scalars(count_stmt).all()))

    return NewsListResponse(
        data=[
            NewsArticleResponse(
                published_at=a.published_at,
                headline=a.headline,
                summary=a.summary,
                source=a.source_name,
                sentiment_score=str(a.sentiment_score) if a.sentiment_score is not None else None,
            )
            for a in articles
        ],
        pagination=PaginationMeta(offset=offset, limit=limit, total=total),
    )


_calendar_client = None


def _get_calendar_client():
    global _calendar_client
    if _calendar_client is None:
        from src.clients.economic_calendar import EconomicCalendarClient
        _calendar_client = EconomicCalendarClient()
    return _calendar_client


@router.get("/calendar/live")
async def get_live_calendar(
    impact: str | None = None,
    country: str | None = None,
) -> dict:
    """Return this week's economic events directly from ForexFactory (live).

    No DB required — fetches in real-time from the free ForexFactory feed.
    Cached for 10 minutes to avoid rate limiting.
    """
    client = _get_calendar_client()
    events = client.fetch_calendar(impact=impact, country=country)
    return {
        "events": [
            {
                "title": e.get("title", ""),
                "country": e.get("country", ""),
                "date": e.get("date", ""),
                "impact": e.get("impact", ""),
                "forecast": e.get("forecast", ""),
                "previous": e.get("previous", ""),
            }
            for e in events
        ],
        "total": len(events),
        "source": "forexfactory",
    }


@router.get("/cot", response_model=COTResponse)
async def get_cot(
    session: Session = Depends(get_db_session),
) -> COTResponse:
    """Return latest COT positioning data."""
    cot = get_latest_cot(session)
    if cot is None:
        return COTResponse(instrument="EURO_FX", report_date="")

    return COTResponse(
        instrument=cot.instrument,
        report_date=str(cot.report_date),
        net_speculative=cot.net_speculative,
        net_spec_pct_52w=str(cot.net_spec_pct_52w) if cot.net_spec_pct_52w is not None else None,
        long_positions=cot.noncomm_long,
        short_positions=cot.noncomm_short,
    )


@router.get("/sentiment", response_model=SentimentResponse)
async def get_sentiment(
    pair: str = "EUR_USD",
    session: Session = Depends(get_db_session),
) -> SentimentResponse:
    """Return combined sentiment data (retail + news + COT)."""
    from sqlalchemy import func

    from src.data.models import NewsArticle

    sent = get_latest_sentiment(session, pair)
    cot = get_latest_cot(session)

    # Aggregate news sentiment from recent articles
    avg_news = session.scalar(
        select(func.avg(NewsArticle.sentiment_score))
        .where(NewsArticle.sentiment_score.isnot(None))
    )
    news_label = None
    if avg_news is not None:
        avg_f = float(avg_news)
        if avg_f > 0.2:
            news_label = "bullish"
        elif avg_f < -0.2:
            news_label = "bearish"
        else:
            news_label = "neutral"

    return SentimentResponse(
        pair=pair,
        long_pct=str(sent.long_pct) if sent and sent.long_pct is not None else None,
        short_pct=str(sent.short_pct) if sent and sent.short_pct is not None else None,
        total_positions=sent.total_positions if sent else None,
        news_sentiment=str(round(float(avg_news), 4)) if avg_news is not None else None,
        news_sentiment_label=news_label,
        cot_net_speculative=cot.net_speculative if cot else None,
        cot_pct_52w=str(cot.net_spec_pct_52w) if cot and cot.net_spec_pct_52w is not None else None,
        updated_at=sent.timestamp if sent else None,
    )
