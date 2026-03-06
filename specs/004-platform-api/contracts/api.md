# API Contract: APEX Platform API

**Feature**: 004-platform-api | **Date**: 2026-03-05
**Base URL**: `/api`
**Content-Type**: `application/json` (responses)
**Decimal fields**: Serialized as strings (e.g., `"1.10523"`)

---

## Common Patterns

### Pagination

All list endpoints accept:
- `offset` (int, default 0): Number of items to skip
- `limit` (int, default 20, max 100): Number of items to return

All list responses include:
```json
{
  "data": [...],
  "pagination": {
    "offset": 0,
    "limit": 20,
    "total": 142
  }
}
```

### Error Response

All errors return:
```json
{
  "error": {
    "code": "SIGNAL_NOT_FOUND",
    "message": "Signal with ID abc-123 not found"
  }
}
```

Standard HTTP status codes: 200, 201, 400, 404, 409, 422, 500, 503.

---

## 1. Portfolio

### GET /api/portfolio/status

Returns current portfolio state.

**Response 200**:
```json
{
  "balance": "100000.00",
  "nav": "100250.50",
  "unrealized_pl": "250.50",
  "drawdown_pct": "0.00",
  "max_drawdown_pct": "0.00",
  "open_trade_count": 1,
  "cppi_multiplier": "1.00",
  "aggregate_risk_pct": "0.75",
  "updated_at": "2026-03-05T14:30:00Z"
}
```

---

## 2. Signals

### GET /api/signals

List signals with optional filters.

**Query params**: `status` (str, optional), `offset`, `limit`

**Response 200**:
```json
{
  "data": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "created_at": "2026-03-05T12:00:00Z",
      "pair": "EUR_USD",
      "direction": "LONG",
      "entry_price": "1.08523",
      "stop_loss": "1.08123",
      "take_profit": "1.09323",
      "confidence": "0.72",
      "regime": "trending",
      "status": "generated",
      "strategy_id": "trend_following_a"
    }
  ],
  "pagination": { "offset": 0, "limit": 20, "total": 5 }
}
```

### GET /api/signals/{signal_id}

Full signal detail with component scores and agent reasoning.

**Response 200**:
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "created_at": "2026-03-05T12:00:00Z",
  "pair": "EUR_USD",
  "direction": "LONG",
  "entry_price": "1.08523",
  "stop_loss": "1.08123",
  "take_profit": "1.09323",
  "position_size": "10000",
  "confidence": "0.72",
  "final_confidence": "0.68",
  "regime": "trending",
  "status": "generated",
  "strategy_id": "trend_following_a",
  "timeframe": "H4",
  "risk_reward_ratio": "2.00",
  "expected_value": "1.44",
  "expiry": "2026-03-06T12:00:00Z",
  "component_scores": {
    "technical": "0.80",
    "macro": "0.65",
    "cross_asset": "0.55",
    "sentiment": "0.70",
    "meta_label": "0.62",
    "llm_modulation": "0.95"
  },
  "reasoning": [
    {
      "agent_name": "signal_agent",
      "role": "Signal generation",
      "input_summary": "H4 Donchian breakout above 1.0850",
      "output": "LONG signal with 0.80 technical confidence",
      "model_used": null,
      "tokens_used": 0,
      "cost_usd": "0.00"
    }
  ]
}
```

**Response 404**: Signal not found.

### POST /api/signals/{signal_id}/approve

Approve a signal for execution.

**Response 200**:
```json
{
  "id": "550e8400-...",
  "status": "approved",
  "updated_at": "2026-03-05T14:35:00Z"
}
```

**Response 409**: Invalid state transition (e.g., already approved).

### POST /api/signals/{signal_id}/reject

Reject a signal.

**Request body**:
```json
{
  "reason": "Macro outlook changed"
}
```

**Response 200**: Same shape as approve.

### POST /api/signals/{signal_id}/modify

Modify signal SL/TP.

**Request body**:
```json
{
  "stop_loss": "1.08200",
  "take_profit": "1.09500"
}
```

**Response 200**: Updated signal with new SL/TP values and `status: "modified"`.

---

## 3. Trades

### GET /api/trades

List trades.

**Query params**: `status` (str: "open"|"closed", optional), `offset`, `limit`

**Response 200**:
```json
{
  "data": [
    {
      "id": "...",
      "signal_id": "...",
      "pair": "EUR_USD",
      "direction": "LONG",
      "entry_price": "1.08523",
      "exit_price": null,
      "stop_loss": "1.08123",
      "take_profit": "1.09323",
      "position_size": 10000,
      "pnl_pips": null,
      "pnl_usd": null,
      "status": "open",
      "entry_time": "2026-03-05T12:05:00Z",
      "exit_time": null,
      "exit_reason": null
    }
  ],
  "pagination": { "offset": 0, "limit": 20, "total": 2 }
}
```

### GET /api/trades/{trade_id}

Trade detail including reflection (if closed).

**Response 200**:
```json
{
  "id": "...",
  "signal_id": "...",
  "pair": "EUR_USD",
  "direction": "LONG",
  "entry_price": "1.08523",
  "exit_price": "1.09100",
  "position_size": 10000,
  "pnl_pips": "57.7",
  "pnl_usd": "57.70",
  "status": "closed",
  "entry_time": "2026-03-05T12:05:00Z",
  "exit_time": "2026-03-05T18:30:00Z",
  "exit_reason": "take_profit",
  "reflection": {
    "reflection_text": "Signal correctly identified trend continuation...",
    "most_predictive": "technical",
    "least_predictive": "sentiment",
    "weights_before": { "technical": 0.25, "macro": 0.35, "cross_asset": 0.20, "sentiment": 0.20 },
    "weights_after": { "technical": 0.275, "macro": 0.35, "cross_asset": 0.20, "sentiment": 0.175 },
    "lesson_summary": "Technical signals more reliable in trending regimes"
  }
}
```

---

## 4. Market Data

### GET /api/market/candles

OHLCV candle data.

**Query params**: `pair` (str, default "EUR_USD"), `timeframe` (str: "H1"|"H4"|"D1", default "H4"), `count` (int, default 100, max 500)

**Response 200**:
```json
{
  "pair": "EUR_USD",
  "timeframe": "H4",
  "data": [
    {
      "timestamp": "2026-03-05T12:00:00Z",
      "open": "1.08450",
      "high": "1.08620",
      "low": "1.08400",
      "close": "1.08523",
      "volume": 45000
    }
  ]
}
```

### GET /api/market/indicators

Current technical indicator values.

**Query params**: `pair` (str, default "EUR_USD"), `timeframe` (str, default "H4")

**Response 200**:
```json
{
  "pair": "EUR_USD",
  "timeframe": "H4",
  "timestamp": "2026-03-05T12:00:00Z",
  "indicators": {
    "rsi_14": "58.3",
    "macd_line": "0.00045",
    "macd_signal": "0.00032",
    "macd_histogram": "0.00013",
    "ema_50": "1.08200",
    "ema_200": "1.07850",
    "bb_upper": "1.08800",
    "bb_middle": "1.08400",
    "bb_lower": "1.08000",
    "bb_width": "0.00800",
    "atr_14": "0.00200",
    "adx_14": "32.5",
    "di_plus": "28.4",
    "di_minus": "18.2",
    "donchian_high": "1.08900",
    "donchian_low": "1.07900",
    "stoch_k": "72.5",
    "stoch_d": "68.3"
  }
}
```

### GET /api/market/regime

Current regime classification.

**Response 200**:
```json
{
  "pair": "EUR_USD",
  "regime": "trending",
  "confidence": "0.78",
  "adx_value": "32.5",
  "hmm_state": 1,
  "detectors_agree": true,
  "updated_at": "2026-03-05T12:00:00Z"
}
```

---

## 5. Macro & Sentiment

### GET /api/macro/context

Consolidated macro-economic data.

**Response 200**:
```json
{
  "fed_funds_rate": "5.25",
  "ecb_deposit_rate": "3.75",
  "rate_differential": "1.50",
  "us_cpi_yoy": "3.2",
  "eu_cpi_yoy": "2.8",
  "us_gdp_qoq": "2.1",
  "eu_gdp_qoq": "0.3",
  "updated_at": "2026-03-05T00:00:00Z"
}
```

### GET /api/macro/calendar

Today's economic events.

**Query params**: `date` (str YYYY-MM-DD, default today), `impact` (str: "high"|"medium"|"low", optional)

**Response 200**:
```json
{
  "date": "2026-03-05",
  "events": [
    {
      "event_time": "2026-03-05T13:30:00Z",
      "country": "US",
      "event_name": "Non-Farm Payrolls",
      "impact": "high",
      "actual": "250",
      "forecast": "200",
      "previous": "180",
      "surprise_sd": "1.25",
      "tier": 1
    }
  ]
}
```

### GET /api/macro/news

Recent news headlines with sentiment.

**Query params**: `offset`, `limit`

**Response 200**:
```json
{
  "data": [
    {
      "published_at": "2026-03-05T10:15:00Z",
      "headline": "ECB holds rates steady as inflation eases",
      "summary": "...",
      "source": "Reuters",
      "sentiment_score": "-0.15"
    }
  ],
  "pagination": { "offset": 0, "limit": 20, "total": 15 }
}
```

### GET /api/macro/cot

COT positioning data.

**Response 200**:
```json
{
  "instrument": "EURO_FX",
  "report_date": "2026-03-04",
  "net_speculative": -25000,
  "net_spec_pct_52w": "0.35",
  "long_positions": 120000,
  "short_positions": 145000
}
```

### GET /api/macro/sentiment

Retail sentiment data.

**Response 200**:
```json
{
  "pair": "EUR_USD",
  "long_pct": "42.5",
  "short_pct": "57.5",
  "total_positions": 85000,
  "updated_at": "2026-03-05T12:00:00Z"
}
```

---

## 6. Cross-Asset

### GET /api/cross-asset

Cross-asset context data.

**Response 200**:
```json
{
  "dxy": "104.25",
  "us10y": "4.35",
  "de10y": "2.45",
  "xau_usd": "2050.30",
  "sp500_return_mtd": "1.2",
  "stoxx600_return_mtd": "0.8",
  "vrp_zscore": "-0.45",
  "em_stress": {
    "composite_zscore": "0.85",
    "stress_flag": false
  },
  "month_end_flow": {
    "flow_signal": "neutral",
    "sp500_return_mtd": "1.2",
    "stoxx600_return_mtd": "0.8"
  },
  "updated_at": "2026-03-05T00:00:00Z"
}
```

---

## 7. Backtest

### POST /api/backtest/run

Trigger a walk-forward analysis.

**Request body**:
```json
{
  "strategies": ["A"],
  "from_date": "2020-01-01",
  "to_date": "2025-12-31"
}
```

**Response 200**:
```json
{
  "results": [
    {
      "strategy_id": "A",
      "total_return": "45.2",
      "sharpe_ratio": "1.35",
      "max_drawdown": "-12.5",
      "win_rate": "0.58",
      "profit_factor": "1.85",
      "num_trades": 156,
      "windows": [
        {
          "window_id": 1,
          "train_start": "2020-01-01",
          "train_end": "2022-12-31",
          "test_start": "2023-01-01",
          "test_end": "2023-06-30",
          "sharpe_ratio": "1.42",
          "max_drawdown": "-8.3",
          "num_trades": 28
        }
      ]
    }
  ]
}
```

**Response 409**: `{"error": {"code": "BACKTEST_RUNNING", "message": "A backtest is already in progress"}}`

---

## 8. Configuration

### GET /api/config/strategies

Strategy configurations and parameters.

**Response 200**:
```json
{
  "strategies": [
    {
      "id": "A",
      "name": "Trend Following",
      "type": "trend_following",
      "parameters": {
        "donchian_period": 20,
        "adx_threshold": 25,
        "sl_atr_multiplier": 2.0,
        "tp_atr_multiplier": 4.0,
        "vol_target": 0.04,
        "min_rr": 2.0
      },
      "regime_filter": ["trending"]
    },
    {
      "id": "B",
      "name": "Mean Reversion",
      "type": "mean_reversion",
      "parameters": {
        "bb_period": 20,
        "bb_std": 2.0,
        "rsi_oversold": 30,
        "rsi_overbought": 70,
        "vol_target": 0.03,
        "min_rr": 1.5
      },
      "regime_filter": ["ranging"]
    },
    {
      "id": "C",
      "name": "Event Driven",
      "type": "event_driven",
      "parameters": {
        "tier1_threshold_sd": 0.75,
        "tier2_threshold_sd": 1.0,
        "window_max_hours": 3,
        "vol_target": 0.03,
        "min_rr": 2.0
      },
      "regime_filter": ["trending", "volatile"]
    }
  ]
}
```

### GET /api/config/trust-weights

Current trust weight distribution.

**Response 200**:
```json
{
  "weights": {
    "technical": "0.25",
    "macro": "0.35",
    "cross_asset": "0.20",
    "sentiment": "0.20"
  },
  "adjustment_step": "0.10",
  "last_updated": "2026-03-05T18:30:00Z",
  "source": "reflection_engine"
}
```

---

## 9. Pipeline Control

### POST /api/pipeline/trigger

Trigger an on-demand analysis cycle.

**Response 200**:
```json
{
  "status": "completed",
  "signals_generated": 2,
  "signals": [
    {
      "id": "...",
      "direction": "LONG",
      "confidence": "0.72",
      "status": "generated"
    }
  ],
  "regime": "trending",
  "portfolio": {
    "balance": "100000.00",
    "nav": "100250.50"
  },
  "duration_seconds": 12.5
}
```

**Response 409**: `{"error": {"code": "CYCLE_IN_PROGRESS", "message": "An analysis cycle is already running"}}`

---

## 10. Real-Time Stream (SSE)

### GET /api/stream

Server-Sent Events stream for real-time updates.

**Query params**: `last_event_id` (str, optional — resume from this event ID)

**Response**: `text/event-stream`

**Event format**:
```
event: signal.new
id: evt_550e8400-e29b-41d4-a716-446655440000
data: {"id":"550e8400-...","direction":"LONG","confidence":"0.72","pair":"EUR_USD"}

event: price.updated
id: evt_660f9500-...
data: {"pair":"EUR/USD","price":"1.08523","ohlc":{"open":"1.08450","high":"1.08620","low":"1.08400","close":"1.08523"},"timestamp":"2026-03-05T12:01:00Z"}

event: regime.changed
id: evt_770a0600-...
data: {"pair":"EUR_USD","regime":"trending","confidence":"0.78","detectors_agree":true}

event: cycle.completed
id: evt_880b1700-...
data: {"signals_generated":2,"duration_seconds":12.5}

event: portfolio.updated
id: evt_990c2800-...
data: {"balance":"100250.50","nav":"100250.50","drawdown_pct":"0.00"}
```

**Keep-alive**: `:ping` comment every 15 seconds.

**Reconnection**: Client sends `Last-Event-ID` header. Server replays missed events from in-memory buffer (last 1000 events, ~30 min window).

---

## 11. Health

### GET /api/health

Health check for load balancers / monitoring.

**Response 200**:
```json
{
  "status": "healthy",
  "version": "0.4.0",
  "database": "connected",
  "scheduler": "running",
  "uptime_seconds": 3600
}
```
