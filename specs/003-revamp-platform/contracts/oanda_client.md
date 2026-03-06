# Contract: OANDA Integration

> Defines the interface between the APEX Execution Agent and the OANDA v20 REST API for EUR/USD paper trading.

## Parties

| Producer | Consumer |
|----------|----------|
| OANDA v20 API (practice environment) | `ExecutionAgent` via `oandapyV20` client library |

## Authentication

| Parameter | Source | Description |
|-----------|--------|-------------|
| `OANDA_API_KEY` | Environment variable | Bearer token passed in `Authorization` header |
| `OANDA_ACCOUNT_ID` | Environment variable | Practice account identifier (format: `XXX-XXX-XXXXXXX-XXX`) |

The client MUST read both values at startup and fail fast with a clear error if either is missing.

## Base URL

| Environment | URL |
|-------------|-----|
| Practice | `https://api-fxpractice.oanda.com/v3` |

All paths below are relative to this base.

## Endpoints

### 1. Fetch OHLCV Candles

```
GET /accounts/{accountId}/instruments/EUR_USD/candles
```

**Query Parameters**:

| Parameter | Type | Required | Values |
|-----------|------|----------|--------|
| `granularity` | string | yes | `H1`, `H4`, `D` |
| `count` | integer | no | 1-5000 (default: 500) |
| `from` | RFC3339 datetime | no | Start time |
| `to` | RFC3339 datetime | no | End time |
| `price` | string | no | `MBA` (mid, bid, ask) |

**Response shape** (relevant fields):

```json
{
  "instrument": "EUR_USD",
  "granularity": "H4",
  "candles": [
    {
      "complete": true,
      "volume": 12345,
      "time": "2026-03-04T00:00:00.000000000Z",
      "mid": {
        "o": "1.08123",
        "h": "1.08456",
        "l": "1.08001",
        "c": "1.08234"
      }
    }
  ]
}
```

**Usage**: The Data Agent fetches H1, H4, and D candles to build the `DataSnapshot`. Only candles with `"complete": true` are used for signal generation.

### 2. Place Order

```
POST /accounts/{accountId}/orders
```

**Request body** (market order with atomic SL/TP):

```json
{
  "order": {
    "type": "MARKET",
    "instrument": "EUR_USD",
    "units": "10000",
    "timeInForce": "FOK",
    "stopLossOnFill": {
      "price": "1.07900"
    },
    "takeProfitOnFill": {
      "price": "1.08900"
    }
  }
}
```

**Field rules**:

| Field | Format | Notes |
|-------|--------|-------|
| `units` | Signed integer as string | Positive = long, negative = short |
| `price` (SL/TP) | String, 5 decimal places | e.g., `"1.08123"` |
| `timeInForce` | String | `FOK` for market orders, `GTC` for limit orders |

**Response**: Returns `orderFillTransaction` on success containing the fill price, trade ID, and realized P&L.

### 3. List Open Trades

```
GET /accounts/{accountId}/trades
```

**Query Parameters**:

| Parameter | Type | Required | Values |
|-----------|------|----------|--------|
| `instrument` | string | no | `EUR_USD` to filter |
| `state` | string | no | `OPEN`, `CLOSED`, `ALL` |

**Response**: Array of trade objects with `id`, `instrument`, `currentUnits`, `price`, `unrealizedPL`, `stopLossOrder`, `takeProfitOrder`.

### 4. Close Trade

```
PUT /accounts/{accountId}/trades/{tradeId}/close
```

**Request body** (optional, for partial close):

```json
{
  "units": "5000"
}
```

Omit `units` to close the entire position.

**Response**: Returns `orderFillTransaction` with the closing price and realized P&L.

### 5. Account Summary

```
GET /accounts/{accountId}/summary
```

**Response** (relevant fields):

```json
{
  "account": {
    "balance": "100000.0000",
    "nav": "100250.0000",
    "unrealizedPL": "250.0000",
    "pl": "1500.0000",
    "openTradeCount": 1,
    "marginUsed": "3500.0000",
    "marginAvailable": "96500.0000"
  }
}
```

**Usage**: Polled by the Risk Manager to compute drawdown, margin utilization, and CPPI cushion.

## Rate Limiting

| Limit | Value |
|-------|-------|
| OANDA practice account limit | 120 requests/second |
| Client-side throttle | 100 requests/second |

The client MUST implement a token-bucket or leaky-bucket rate limiter capped at 100 req/s to stay safely below the server limit.

## Error Handling

| Scenario | Behavior |
|----------|----------|
| HTTP 4xx (client error) | Log error, do NOT retry (except 429) |
| HTTP 429 (rate limited) | Back off for 1 second, then retry |
| HTTP 5xx (server error) | Retry with 60-second intervals |
| Network timeout | Retry with 60-second intervals |
| Max retries exceeded (5) | Alert user via CLI, mark associated signal as `EXPIRED` |

Retry policy:

```
attempt 1: immediate
attempt 2: wait 60s
attempt 3: wait 60s
attempt 4: wait 60s
attempt 5: wait 60s
→ on failure: raise OandaMaxRetriesError, set signal.status = EXPIRED
```

## Data Format Invariants

- All prices MUST be represented as **strings** with exactly **5 decimal places** (e.g., `"1.08123"`).
- Units MUST be represented as **integers** (signed: positive for long, negative for short).
- Timestamps MUST be in **RFC 3339** format with nanosecond precision as returned by OANDA.
- The client MUST NOT perform floating-point arithmetic on price strings. Convert to `Decimal` for all calculations.

## Mapping to Internal Types

| OANDA Concept | Internal Type | Notes |
|---------------|---------------|-------|
| Candle | `OHLCVBar` | Stored in PostgreSQL via SQLAlchemy |
| Order fill | `ExecutionResult` | Includes fill price, slippage, trade ID |
| Trade | `TradeRecord` | Tracks open/closed state and P&L |
| Account summary | `PortfolioSnapshot` | Used by risk manager |

## Dependencies

- `oandapyV20` library for HTTP client
- `decimal.Decimal` for price arithmetic
- `src/interfaces/execution.py` — `ExecutionPort` protocol
