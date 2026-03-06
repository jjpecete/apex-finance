# Data Model: APEX Platform API

**Feature**: 004-platform-api | **Date**: 2026-03-05

## Overview

The API layer exposes existing database entities and ephemeral pipeline state via Pydantic v2 response schemas. No new database tables are required — all persistence uses the existing 17 ORM models. The API adds Pydantic schemas for serialization and two new transient entities (EventBus events and Twelve Data price cache).

## Existing Entities (read via API)

### Signal (DB: `signals` table)

| Field | Type | Source | Notes |
|-------|------|--------|-------|
| id | UUID | `Signal.id` | Primary key |
| created_at | datetime | `Signal.created_at` | Signal generation timestamp |
| pair | str | `Signal.pair` | Always "EUR_USD" for now |
| direction | str | `Signal.direction` | "LONG" or "SHORT" |
| strength | Decimal→str | `Signal.strength` | Raw confidence 0-1 |
| regime | str | `Signal.regime` | "trending", "ranging", etc. |
| entry_price | Decimal→str | `Signal.entry_price` | |
| stop_loss | Decimal→str | `Signal.stop_loss` | |
| take_profit | Decimal→str | `Signal.take_profit` | |
| position_size | Decimal→str | `Signal.position_size` | Units |
| technical_score | Decimal→str | `Signal.technical_score` | Component score |
| macro_score | Decimal→str | `Signal.macro_score` | Component score |
| cross_asset_score | Decimal→str | `Signal.cross_asset_score` | Component score |
| sentiment_score | Decimal→str | `Signal.sentiment_score` | Component score |
| llm_conviction | Decimal→str | `Signal.llm_conviction` | LLM modulation factor |
| final_confidence | Decimal→str | `Signal.final_confidence` | After all layers |
| status | str | `Signal.status` | Lifecycle: generated→approved→executed etc. |

**State transitions**: generated → presented → approved/rejected/modified → executed → (reflected)

### Trade (DB: `trades` table)

| Field | Type | Source | Notes |
|-------|------|--------|-------|
| id | UUID | `Trade.id` | Primary key |
| signal_id | UUID | `Trade.signal_id` | FK to Signal |
| pair | str | `Trade.pair` | |
| direction | str | `Trade.direction` | |
| entry_price | Decimal→str | `Trade.entry_price` | |
| exit_price | Decimal→str | `Trade.exit_price` | Null if open |
| stop_loss | Decimal→str | `Trade.stop_loss` | |
| take_profit | Decimal→str | `Trade.take_profit` | |
| position_size | int | `Trade.position_size` | Units |
| pnl_pips | Decimal→str | `Trade.pnl_pips` | Null if open |
| pnl_usd | Decimal→str | `Trade.pnl_usd` | Null if open |
| status | str | `Trade.status` | "open" or "closed" |
| entry_time | datetime | `Trade.entry_time` | |
| exit_time | datetime | `Trade.exit_time` | Null if open |
| exit_reason | str | `Trade.exit_reason` | Null if open |

### Reflection (DB: `reflections` table)

| Field | Type | Source | Notes |
|-------|------|--------|-------|
| id | UUID | `Reflection.id` | Primary key |
| trade_id | UUID | `Reflection.trade_id` | FK to Trade |
| signal_id | UUID | `Reflection.signal_id` | FK to Signal |
| reflection_text | str | `Reflection.reflection_text` | LLM-generated analysis |
| most_predictive | str | `Reflection.most_predictive` | Best component |
| least_predictive | str | `Reflection.least_predictive` | Worst component |
| weights_before | dict | `Reflection.weights_before` | JSON: trust weights pre-reflection |
| weights_after | dict | `Reflection.weights_after` | JSON: trust weights post-reflection |
| lesson_summary | str | `Reflection.lesson_summary` | One-line lesson |

### AgentReasoning (DB: `agent_reasoning` table)

| Field | Type | Source | Notes |
|-------|------|--------|-------|
| id | int | `AgentReasoning.id` | Auto-increment |
| signal_id | UUID | `AgentReasoning.signal_id` | FK to Signal |
| agent_name | str | `AgentReasoning.agent_name` | Which agent produced this |
| role | str | `AgentReasoning.role` | Agent role description |
| input_summary | str | `AgentReasoning.input_summary` | What the agent received |
| output | str | `AgentReasoning.output` | What the agent produced |
| model_used | str | `AgentReasoning.model_used` | LLM model name if applicable |
| tokens_used | int | `AgentReasoning.tokens_used` | Token count |
| cost_usd | Decimal→str | `AgentReasoning.cost_usd` | LLM cost |

### Market Data Entities (DB)

| Entity | Table | Key Fields |
|--------|-------|------------|
| OHLCV | `ohlcv` | timestamp, pair, timeframe, open/high/low/close/volume, source |
| TechnicalIndicator | `technical_indicators` | timestamp, pair, timeframe, 18 indicator fields |
| MacroIndicator | `macro_indicators` | date, indicator_name, value, country, source |
| EconomicEvent | `economic_events` | event_time, country, event_name, impact, actual/forecast/previous |
| COTReport | `cot_reports` | report_date, instrument, long/short/spread, net_speculative |
| RetailSentiment | `retail_sentiment` | timestamp, pair, long_pct/short_pct |
| NewsArticle | `news_articles` | published_at, headline, summary, source, sentiment_score |
| CrossAssetPrice | `cross_asset_prices` | date, asset, value, source |
| RegimeState | `regime_states` | timestamp, pair, regime, adx_value, detectors_agree |
| VarianceRiskPremium | `variance_risk_premium` | date, pair, implied_vol, realized_vol, vrp_zscore |
| MonthEndFlow | `month_end_flows` | date, sp500_return_mtd, stoxx600_return_mtd, flow_signal |
| EMFXStress | `em_fx_stress` | timestamp, composite_zscore, stress_flag |

## New Transient Entities (not persisted)

### SSEEvent (in-process, event bus)

| Field | Type | Notes |
|-------|------|-------|
| event_type | str | One of: signal.new, signal.updated, trade.updated, regime.changed, cycle.started, cycle.completed, event.detected, price.updated, portfolio.updated |
| event_id | str (UUID) | Unique event identifier for Last-Event-ID resumption |
| timestamp | datetime | When the event was created |
| payload | dict | Event-specific data (signal dict, price dict, etc.) |

### TwelveDataPriceCache (in-memory)

| Field | Type | Notes |
|-------|------|-------|
| symbol | str | "EUR/USD" |
| last_price | Decimal | Most recent mid price |
| last_ohlc | dict | {open, high, low, close, volume} for current candle |
| last_fetched | datetime | Timestamp of last API call |
| credits_used_today | int | Daily credit counter (resets at midnight UTC) |

### PortfolioSnapshot (computed, ephemeral)

Already defined in `src/interfaces/risk.py`. API reads via `orchestrator.get_status()`.

| Field | Type |
|-------|------|
| balance | Decimal→str |
| nav | Decimal→str |
| unrealized_pl | Decimal→str |
| drawdown_pct | Decimal→str |
| max_drawdown_pct | Decimal→str |
| open_trade_count | int |
| cppi_multiplier | Decimal→str |
| aggregate_risk_pct | Decimal→str |

### DataSnapshot (computed, ephemeral)

Already defined in `src/interfaces/data.py`. API reads via `data_pipeline.build_snapshot()` or exposes individual components from DB.

## Relationships

```text
Signal 1──N AgentReasoning   (signal_id FK)
Signal 1──N Trade            (signal_id FK)
Trade  1──N Reflection       (trade_id FK)
Signal 1──N Reflection       (signal_id FK)
```

## Validation Rules

- All `Decimal` fields serialized as **strings** in JSON (preserve precision)
- `direction` must be one of: `"LONG"`, `"SHORT"`
- `status` (Signal) must be one of: `"generated"`, `"presented"`, `"approved"`, `"rejected"`, `"modified"`, `"executed"`, `"expired"`
- `status` (Trade) must be one of: `"open"`, `"closed"`
- `timeframe` must be one of: `"H1"`, `"H4"`, `"D1"`
- `regime` must be one of: `"trending"`, `"ranging"`, `"volatile"`, `"uncertain"`
- Pagination: `offset` >= 0, `limit` 1-100 (default 20)
- Signal state transitions enforced: generated→presented→approved|rejected|modified, approved→executed, any→expired

## Schema Organization

```text
src/api/schemas/
├── common.py          # PaginatedResponse[T], ErrorResponse, PaginationParams
├── portfolio.py       # PortfolioStatusResponse
├── signals.py         # SignalResponse, SignalListResponse, SignalActionRequest
├── trades.py          # TradeResponse, TradeDetailResponse (includes reflection)
├── market.py          # CandleResponse, IndicatorSetResponse, RegimeResponse
├── macro.py           # MacroContextResponse, CalendarEventResponse, NewsResponse, COTResponse, SentimentResponse
├── cross_asset.py     # CrossAssetResponse (DXY, yields, gold, equities, VRP, EM stress)
├── backtest.py        # BacktestRequest, BacktestResultResponse, WFAWindowResponse
├── config.py          # StrategyConfigResponse, TrustWeightsResponse
└── stream.py          # SSEEventPayload (union type for all event types)
```
