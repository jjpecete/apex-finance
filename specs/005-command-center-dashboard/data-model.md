# Data Model: APEX Command Center Dashboard

## Overview

The dashboard is a read-only frontend that consumes the existing APEX API. No new database tables are needed. Two new in-memory data structures are added to the backend orchestrator to expose LLM pipeline results and pipeline stage reports.

## Existing API Response Types (consumed by frontend)

### PortfolioSnapshot

| Field | Type | Source Endpoint |
|-------|------|----------------|
| balance | string (decimal) | GET /api/portfolio/status |
| nav | string (decimal) | |
| unrealized_pl | string (decimal) | |
| drawdown_pct | string (decimal) | |
| max_drawdown_pct | string (decimal) | |
| open_trade_count | integer | |
| cppi_multiplier | string (decimal) | |
| aggregate_risk_pct | string (decimal) | |
| updated_at | datetime | |

### Signal

| Field | Type | Source Endpoint |
|-------|------|----------------|
| id | UUID string | GET /api/signals |
| timestamp | datetime | |
| direction | "LONG" \| "SHORT" | |
| entry_price | string (decimal) | |
| stop_loss | string (decimal) | |
| take_profit | string (decimal) | |
| confidence | string (decimal) | |
| regime | string | |
| status | "generated" \| "approved" \| "rejected" | |
| strategy_id | string | |
| timeframe | string | |
| risk_reward_ratio | string (decimal) | |
| expected_value | string (decimal) | |
| component_scores | ComponentScores object | |

### ComponentScores

| Field | Type |
|-------|------|
| technical | string (decimal) |
| macro | string (decimal) |
| sentiment | string (decimal) |
| cross_asset | string (decimal) |
| meta_label | string (decimal) |
| llm_modulation | string (decimal) |

### MarketRegime

| Field | Type | Source Endpoint |
|-------|------|----------------|
| pair | string | GET /api/market/regime |
| regime | "trending" \| "ranging" \| "volatile" \| "uncertain" | |
| confidence | string (decimal) | |
| adx_value | string (decimal) | |
| hmm_state | integer \| null | |
| detectors_agree | boolean | |
| updated_at | datetime | |

### Candle (OHLCV)

| Field | Type | Source Endpoint |
|-------|------|----------------|
| timestamp | datetime | GET /api/market/candles?timeframe=H1\|H4\|D |
| open | number | |
| high | number | |
| low | number | |
| close | number | |
| volume | number \| null | |

### TechnicalIndicators

| Field | Type | Source Endpoint |
|-------|------|----------------|
| rsi_14 | string (decimal) | GET /api/market/indicators |
| macd_line | string (decimal) | |
| macd_signal | string (decimal) | |
| macd_histogram | string (decimal) | |
| ema_50 | string (decimal) | |
| ema_200 | string (decimal) | |
| bb_upper | string (decimal) | |
| bb_middle | string (decimal) | |
| bb_lower | string (decimal) | |
| bb_width | string (decimal) | |
| atr_14 | string (decimal) | |
| adx_14 | string (decimal) | |
| stoch_k | string (decimal) | |
| stoch_d | string (decimal) | |
| donchian_high | string (decimal) \| null | |
| donchian_low | string (decimal) \| null | |

### MacroContext

| Field | Type | Source Endpoint |
|-------|------|----------------|
| fed_funds_rate | string \| null | GET /api/macro/context |
| ecb_deposit_rate | string \| null | |
| rate_differential | string \| null | |
| us_cpi_yoy | string \| null | |
| eu_cpi_yoy | string \| null | |
| us_gdp_qoq | string \| null | |
| eu_gdp_qoq | string \| null | |
| updated_at | datetime \| null | |

### CalendarEvent

| Field | Type | Source Endpoint |
|-------|------|----------------|
| event_time | datetime | GET /api/macro/calendar |
| country | string | |
| event_name | string | |
| impact | "High" \| "Medium" \| "Low" | |
| actual | string \| null | |
| forecast | string \| null | |
| previous | string \| null | |

### LiveCalendarEvent

| Field | Type | Source Endpoint |
|-------|------|----------------|
| title | string | GET /api/macro/calendar/live |
| country | string | |
| date | string (ISO 8601) | |
| impact | string | |
| forecast | string | |
| previous | string | |

### NewsArticle

| Field | Type | Source Endpoint |
|-------|------|----------------|
| published_at | datetime | GET /api/macro/news |
| headline | string | |
| summary | string \| null | |
| source | string \| null | |
| sentiment_score | string \| null | |

### SentimentSummary

| Field | Type | Source Endpoint |
|-------|------|----------------|
| pair | string | GET /api/macro/sentiment |
| long_pct | string \| null | |
| short_pct | string \| null | |
| total_positions | integer \| null | |
| news_sentiment | string \| null | |
| news_sentiment_label | string \| null | |
| cot_net_speculative | integer \| null | |
| cot_pct_52w | string \| null | |
| updated_at | datetime \| null | |

### COTReport

| Field | Type | Source Endpoint |
|-------|------|----------------|
| instrument | string | GET /api/macro/cot |
| report_date | string | |
| net_speculative | integer \| null | |
| net_spec_pct_52w | string \| null | |
| long_positions | integer \| null | |
| short_positions | integer \| null | |

### CrossAssetData

| Field | Type | Source Endpoint |
|-------|------|----------------|
| dxy | string \| null | GET /api/cross-asset |
| us10y | string \| null | |
| de10y | string \| null | |
| xau_usd | string \| null | |
| sp500_return_mtd | string \| null | |
| stoxx600_return_mtd | string \| null | |
| vrp_zscore | string \| null | |
| updated_at | datetime | |

### StrategyConfig

| Field | Type | Source Endpoint |
|-------|------|----------------|
| id | string | GET /api/config/strategies |
| name | string | |
| regime_filter | string[] | |
| min_rr | number | |
| active | boolean | |

### TrustWeights

| Field | Type | Source Endpoint |
|-------|------|----------------|
| technical | number | GET /api/config/trust-weights |
| macro | number | |
| cross_asset | number | |
| sentiment | number | |

## New Backend Data Structures (in-memory)

### LLMPipelineStatus (NEW — stored on orchestrator)

| Field | Type | Description |
|-------|------|-------------|
| cb_classification | CBResult \| null | Last CB classifier output |
| sentiment_details | SentimentDetail[] | Per-headline FinBERT results |
| sentiment_aggregate | number | Average sentiment score |
| self_consistency | ConsistencyResult \| null | Self-consistency check |
| confidence_modulation | ModulationResult \| null | Last modulation applied |
| timestamp | datetime | When this cycle ran |
| models_loaded | string[] | Which models initialized successfully |

### CBResult

| Field | Type |
|-------|------|
| label | "hawkish" \| "dovish" \| "neutral" |
| score | number (-1 to +1) |
| confidence | number |
| sentences | {sentence: string, label: string, confidence: number}[] |

### SentimentDetail

| Field | Type |
|-------|------|
| headline | string |
| score | number (-1 to +1) |
| label | "positive" \| "negative" \| "neutral" |

### ConsistencyResult

| Field | Type |
|-------|------|
| label | string |
| score | number |
| confidence | number |
| agreement | number (0-1) |
| n_runs | integer |
| passed | boolean |

### ModulationResult

| Field | Type |
|-------|------|
| base_confidence | number |
| adjustment | number |
| final_confidence | number |
| cb_contribution | number |
| sentiment_contribution | number |
| consistency_contribution | number |
| skipped | boolean |
| skip_reason | string \| null |

### PipelineCycleReport (NEW — stored on orchestrator)

| Field | Type | Description |
|-------|------|-------------|
| timestamp | datetime | Cycle start time |
| duration_seconds | number | Total cycle duration |
| stages | PipelineStage[] | Ordered list of stages |
| signals_generated | integer | Number of signals produced |

### PipelineStage

| Field | Type |
|-------|------|
| name | string (e.g., "data_ingestion", "regime_detection", etc.) |
| status | "completed" \| "filtered" \| "skipped" \| "error" |
| duration_ms | number |
| outputs | dict (stage-specific key outputs) |
| filter_reason | string \| null |

## Relationships

```
Dashboard
├── PortfolioSnapshot (1:1, polled)
├── Signal[] (1:N, polled)
│   └── ComponentScores (1:1, embedded)
├── MarketRegime (1:1, polled)
├── Candle[] (1:N, per timeframe)
├── TechnicalIndicators (1:1, latest)
├── MacroContext (1:1)
├── CalendarEvent[] (1:N, filtered by date/impact)
├── NewsArticle[] (1:N, paginated)
├── SentimentSummary (1:1)
├── COTReport (1:1)
├── CrossAssetData (1:1)
├── StrategyConfig[] (1:N)
├── TrustWeights (1:1)
├── LLMPipelineStatus (1:1, on-demand)
└── PipelineCycleReport (1:1, on-demand)
```
