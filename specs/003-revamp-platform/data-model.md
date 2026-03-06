# APEX Data Model

**Version:** 3.0
**Database:** PostgreSQL 16+ with SQLAlchemy 2.x ORM
**Pair:** EUR/USD (single pair focus for v1)
**Branch:** 003-revamp-platform

---

## 1. Entity Relationship Summary

```
                            ┌──────────────────┐
                            │      ohlcv        │
                            │ (H4, H1, D price) │
                            └────────┬─────────┘
                                     │ timestamp, pair, timeframe
                                     v
                      ┌───────────────────────────────┐
                      │     technical_indicators       │
                      │  (cached per candle: RSI,      │
                      │   MACD, EMA, BB, ATR, ADX,     │
                      │   Stochastic)                  │
                      └───────────────────────────────┘

  ┌────────────────┐   ┌────────────────┐   ┌─────────────────┐
  │macro_indicators│   │economic_events │   │  cot_reports     │
  │ (FRED, ECB)    │   │ (Finnhub cal.) │   │  (CFTC weekly)   │
  └────────────────┘   └────────────────┘   └─────────────────┘

  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────────┐
  │retail_sentiment │  │ news_articles   │  │cross_asset_prices│
  │ (myfxbook)      │  │ (FinBERT scored)│  │ (DXY, yields,    │
  └─────────────────┘  └─────────────────┘  │  gold, etc.)     │
                                            └──────────────────┘

  ┌─────────────────┐  ┌─────────────────────┐
  │  cme_futures    │  │   regime_states      │
  │ (volume + OI)   │  │ (ADX primary + HMM)  │
  └─────────────────┘  └─────────────────────┘

  ┌──────────────────────┐  ┌──────────────────┐  ┌──────────────────┐
  │ variance_risk_premium│  │  month_end_flows  │  │   em_fx_stress   │
  │ (VRP = IV - RV)      │  │ (SP500 vs STOXX)  │  │ (MXN+ZAR+TRY)   │
  └──────────────────────┘  └──────────────────┘  └──────────────────┘

        All data feeds above flow into the Deterministic Signal Engine
                                     │
                                     v
                          ┌─────────────────────┐
                          │      signals         │
                          │ (trade recommendation│
                          │  + component scores  │
                          │  + LLM modulation)   │
                          └────────┬─────────────┘
                                   │
                    ┌──────────────┼──────────────┐
                    │              │              │
                    v              v              v
          ┌────────────────┐ ┌──────────┐ ┌─────────────┐
          │agent_reasoning │ │  trades  │ │ reflections │
          │ (LLM audit     │ │ (OANDA   │ │ (post-trade │
          │  trail per      │ │  exec.)  │ │  learning,  │
          │  signal)        │ │          │ │  BM25 mem.) │
          └────────────────┘ └────┬─────┘ └──────┬──────┘
                                  │              │
                                  │  FK: trade_id│
                                  └──────────────┘

  Foreign Key Summary:
    agent_reasoning.signal_id  → signals.id
    trades.signal_id           → signals.id
    reflections.trade_id       → trades.id
    reflections.signal_id      → signals.id
```

---

## 2. Entities

### 2.1 OHLCV

**Purpose:** Stores candlestick price data for EUR/USD (and cross-assets like XAU/USD) across multiple timeframes. Primary source is OANDA REST API.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| timestamp | TIMESTAMPTZ | NOT NULL | Candle open time (UTC) |
| pair | VARCHAR(10) | NOT NULL | Instrument code, e.g. `EUR_USD`, `XAU_USD` |
| timeframe | VARCHAR(5) | NOT NULL | Candle period: `H4`, `H1`, `D` |
| open | NUMERIC(10,5) | NOT NULL | Opening price (5 decimal places for FX) |
| high | NUMERIC(10,5) | NOT NULL | High price |
| low | NUMERIC(10,5) | NOT NULL | Low price |
| close | NUMERIC(10,5) | NOT NULL | Closing price |
| tick_volume | INTEGER | nullable | Tick count (OANDA does not provide real volume) |
| source | VARCHAR(20) | NOT NULL, DEFAULT 'oanda' | Data provider identifier |

**Unique Constraint:** `(timestamp, pair, timeframe, source)` -- prevents duplicate candles from the same source.

**Indexes:**
- `idx_ohlcv_pair_tf_time ON ohlcv (pair, timeframe, timestamp DESC)` -- optimized for "give me the last N candles for EUR_USD H4" queries, which is the most common access pattern.

**Relationships:** None (root entity). Referenced implicitly by `technical_indicators` via matching `(timestamp, pair, timeframe)`.

**Validation Rules:**
- `high >= open`, `high >= close`, `high >= low` (candle integrity)
- `low <= open`, `low <= close`
- `timeframe` must be one of: `H1`, `H4`, `D`
- `pair` follows OANDA naming convention: `XXX_YYY`

---

### 2.2 TechnicalIndicators

**Purpose:** Cached technical indicator calculations computed per candle. Avoids recalculating indicators on every signal cycle. Calculated with `pandas-ta` or `ta-lib` (deterministic, exact).

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| timestamp | TIMESTAMPTZ | NOT NULL | Matches the corresponding OHLCV candle |
| pair | VARCHAR(10) | NOT NULL | Instrument code |
| timeframe | VARCHAR(5) | NOT NULL | Candle period |
| rsi_14 | NUMERIC(8,4) | nullable | RSI(14) -- momentum filter (4H) + meta-labeling feature (1H) |
| macd_line | NUMERIC(12,6) | nullable | MACD(12,26,9) line -- meta-labeling feature in v3 |
| macd_signal | NUMERIC(12,6) | nullable | MACD signal line |
| macd_histogram | NUMERIC(12,6) | nullable | MACD histogram (line - signal) |
| ema_50 | NUMERIC(10,5) | nullable | EMA(50) -- trend direction (1D) |
| ema_200 | NUMERIC(10,5) | nullable | EMA(200) -- trend direction (1D); EMA50 > EMA200 = bullish |
| bb_upper | NUMERIC(10,5) | nullable | Bollinger Band(20,2) upper |
| bb_middle | NUMERIC(10,5) | nullable | Bollinger Band(20,2) middle (SMA20) |
| bb_lower | NUMERIC(10,5) | nullable | Bollinger Band(20,2) lower |
| bb_width | NUMERIC(10,6) | nullable | BB Width = (upper - lower) / middle; used in regime detection |
| atr_14 | NUMERIC(10,5) | nullable | ATR(14) -- stop-loss/take-profit sizing + volatility estimation |
| adx_14 | NUMERIC(8,4) | nullable | ADX(14) -- primary regime detector (>25 = trending) |
| stoch_k | NUMERIC(8,4) | nullable | Stochastic %K(14,3,3) -- overbought/oversold in RANGING |
| stoch_d | NUMERIC(8,4) | nullable | Stochastic %D(14,3,3) |

**Note:** Donchian Channel(20) and DI+/DI- values are computed at query time from `ohlcv` data and `regime_states` respectively, and are not stored in this table. The Donchian Channel is the primary entry signal (Strategy A), and DI+/DI- feed into the regime detector.

**Unique Constraint:** `(timestamp, pair, timeframe)` -- one indicator row per candle.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** Implicit link to `ohlcv` via `(timestamp, pair, timeframe)`. No explicit FK to avoid tight coupling (indicators can be recomputed independently).

**Validation Rules:**
- `rsi_14` in range [0, 100]
- `adx_14` in range [0, 100]
- `stoch_k` in range [0, 100]
- `stoch_d` in range [0, 100]
- `bb_upper >= bb_middle >= bb_lower` (when all are non-null)
- `atr_14 >= 0`
- `bb_width >= 0`

---

### 2.3 MacroIndicators

**Purpose:** Stores macroeconomic data points fetched from FRED (US) and ECB Statistical Data Warehouse (EU). Used to compute the rule-based macro score composite that feeds into Strategy A and B entry conditions.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| date | DATE | NOT NULL | Publication or effective date |
| indicator_name | VARCHAR(50) | NOT NULL | Standardized name, e.g. `fed_funds_rate`, `ecb_deposit_rate`, `us_cpi_yoy`, `eu_gdp_qoq` |
| value | NUMERIC(15,6) | NOT NULL | Indicator value |
| country | VARCHAR(5) | NOT NULL | `US` or `EU` |
| series_id | VARCHAR(100) | nullable | FRED series ID (e.g. `DFF`) or ECB series ID for traceability and re-fetch |
| source | VARCHAR(20) | NOT NULL | Data provider: `fred`, `ecb` |

**Unique Constraint:** `(date, indicator_name, source)` -- one value per indicator per day per source.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** None. Consumed by the macro score calculator in the signal engine.

**Validation Rules:**
- `country` must be `US` or `EU`
- `source` must be `fred` or `ecb`
- `indicator_name` should follow snake_case naming convention

---

### 2.4 EconomicEvents

**Purpose:** Calendar of scheduled economic releases with actual, forecast, and previous values. Used by Strategy C (event-driven) to calculate standardized surprise = `(actual - forecast) / historical_std_dev`. Source is Finnhub economic calendar.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| event_time | TIMESTAMPTZ | NOT NULL | Scheduled release time (UTC) |
| country | VARCHAR(5) | NOT NULL | `US`, `EU`, etc. |
| event_name | VARCHAR(200) | NOT NULL | e.g. `FOMC Rate Decision`, `Non-Farm Payrolls`, `ECB Deposit Rate` |
| impact | VARCHAR(10) | NOT NULL | Event impact level: `high`, `medium`, `low` |
| actual | NUMERIC(15,4) | nullable | Released value (null before release) |
| forecast | NUMERIC(15,4) | nullable | Consensus forecast |
| previous | NUMERIC(15,4) | nullable | Previous period value |
| unit | VARCHAR(20) | nullable | Value unit, e.g. `%`, `K`, `B` |
| source | VARCHAR(20) | NOT NULL, DEFAULT 'finnhub' | Data provider |

**Unique Constraint:** `(event_time, event_name, country)` -- prevents duplicate event entries.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** None. Consumed by the event-driven signal pipeline.

**Validation Rules:**
- `impact` must be one of: `high`, `medium`, `low`
- Strategy C only triggers on `high` impact events
- Tier 1 events (FOMC, NFP, ECB): surprise threshold = 0.75 SD
- Tier 2 events (CPI, PMI, Retail Sales): surprise threshold = 1.0 SD

---

### 2.5 COTReports

**Purpose:** CFTC Commitment of Traders data for EUR FX futures. Provides institutional positioning context. Published weekly (Friday for Tuesday data). Used as entry condition #4 in Strategy A: "COT not contrarian" (net_spec_pct NOT in top 10% short/long).

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| report_date | DATE | NOT NULL | CFTC publication date (typically Friday) |
| data_date | DATE | NOT NULL | Tuesday date the data covers |
| instrument | VARCHAR(20) | NOT NULL | CFTC instrument code, e.g. `EURO_FX` |
| noncomm_long | INTEGER | nullable | Non-commercial (speculative) long positions |
| noncomm_short | INTEGER | nullable | Non-commercial short positions |
| noncomm_spread | INTEGER | nullable | Non-commercial spread positions |
| comm_long | INTEGER | nullable | Commercial (hedger) long positions |
| comm_short | INTEGER | nullable | Commercial short positions |
| open_interest | INTEGER | nullable | Total open interest |
| lev_money_long | INTEGER | nullable | TFF: Leveraged money long |
| lev_money_short | INTEGER | nullable | TFF: Leveraged money short |
| asset_mgr_long | INTEGER | nullable | TFF: Asset manager long |
| asset_mgr_short | INTEGER | nullable | TFF: Asset manager short |
| net_speculative | INTEGER | nullable | Calculated: `noncomm_long - noncomm_short` |
| net_spec_pct_52w | NUMERIC(5,2) | nullable | Percentile of `net_speculative` within trailing 52-week range (0-100) |
| source | VARCHAR(20) | NOT NULL, DEFAULT 'cftc' | Data provider |

**Unique Constraint:** `(report_date, instrument)` -- one report per instrument per publication date.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** None. Consumed by the signal engine as entry condition #4.

**Validation Rules:**
- `net_speculative` should equal `noncomm_long - noncomm_short` (application-level check)
- `net_spec_pct_52w` in range [0, 100]
- `report_date` should be a Friday (typical CFTC publication day)
- `data_date` should be the Tuesday before `report_date`

---

### 2.6 RetailSentiment

**Purpose:** Retail trader positioning data (percentage long/short). Source is Myfxbook. Used as a contrarian indicator -- when retail is heavily positioned one way, the market tends to move against them.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| timestamp | TIMESTAMPTZ | NOT NULL | Snapshot time |
| pair | VARCHAR(10) | NOT NULL | Instrument code, e.g. `EUR_USD` |
| long_pct | NUMERIC(5,2) | nullable | Percentage of retail traders long (0-100) |
| short_pct | NUMERIC(5,2) | nullable | Percentage of retail traders short (0-100) |
| total_positions | INTEGER | nullable | Total number of open positions |
| source | VARCHAR(20) | NOT NULL | Data provider, e.g. `myfxbook` |

**Unique Constraint:** `(timestamp, pair, source)` -- one reading per pair per timestamp per source.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** None. Consumed by the sentiment score calculator.

**Validation Rules:**
- `long_pct + short_pct` should approximately equal 100.0 (application-level check)
- `long_pct` in range [0, 100]
- `short_pct` in range [0, 100]
- `total_positions >= 0`

---

### 2.7 NewsArticles

**Purpose:** Financial news headlines with FinBERT-derived sentiment scores. FinBERT runs locally (no API cost). Used for sentiment analysis in the LLM confidence modulation step (Step 4 of the signal pipeline).

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| published_at | TIMESTAMPTZ | NOT NULL | Article publication timestamp |
| headline | TEXT | NOT NULL | Article headline text |
| summary | TEXT | nullable | Article summary or snippet |
| source_name | VARCHAR(50) | nullable | Publisher name, e.g. `Reuters`, `Bloomberg` |
| source_url | TEXT | nullable | Original article URL |
| sentiment_score | NUMERIC(5,4) | nullable | FinBERT score: -1.0 (bearish) to +1.0 (bullish) |
| sentiment_label | VARCHAR(20) | nullable | Categorical: `positive`, `negative`, `neutral` |
| relevance_score | NUMERIC(5,4) | nullable | Relevance to EUR/USD: 0.0 to 1.0 |
| source_api | VARCHAR(20) | NOT NULL | API used to fetch: `finnhub`, `alphavantage` |

**Unique Constraint:** `(published_at, headline)` -- prevents duplicate articles.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** None. Consumed by the FinBERT sentiment pipeline and LLM confidence modulator.

**Validation Rules:**
- `sentiment_score` in range [-1.0, 1.0]
- `relevance_score` in range [0.0, 1.0]
- `sentiment_label` must be one of: `positive`, `negative`, `neutral`
- News is considered stale if older than 6 hours (re-fetched on next cycle)

---

### 2.8 CrossAssetPrices

**Purpose:** Daily values for cross-asset instruments that provide context for EUR/USD trading decisions. Includes DXY (US Dollar Index), US/DE 10Y yields (for rate differential), and gold.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| date | DATE | NOT NULL | Trading date |
| asset | VARCHAR(20) | NOT NULL | Asset code: `DXY`, `US10Y`, `DE10Y`, `XAU_USD` |
| value | NUMERIC(15,6) | NOT NULL | Asset price or yield value |
| source | VARCHAR(20) | NOT NULL | Data provider: `fred`, `ecb`, `oanda` |

**Unique Constraint:** `(date, asset, source)` -- one value per asset per day per source.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** None. Consumed by the cross-asset score calculator.

**Validation Rules:**
- `asset` must be a recognized cross-asset code
- Yield values (US10Y, DE10Y) are stored as percentages (e.g., 4.25 for 4.25%)
- DXY is an index value (typically 90-120 range)
- XAU_USD is a price in USD per troy ounce

---

### 2.9 CMEFutures

**Purpose:** CME EUR/USD futures data including volume and open interest. Provides institutional flow context beyond spot FX. Source is Nasdaq Data Link (formerly Quandl).

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| date | DATE | NOT NULL | Trading date |
| contract | VARCHAR(20) | NOT NULL | Contract code, e.g. `CME_EC1` (front month) |
| open | NUMERIC(10,5) | nullable | Session open price |
| high | NUMERIC(10,5) | nullable | Session high price |
| low | NUMERIC(10,5) | nullable | Session low price |
| settle | NUMERIC(10,5) | nullable | Settlement price |
| volume | INTEGER | nullable | Daily trading volume (contracts) |
| open_interest | INTEGER | nullable | Total open interest at close |
| source | VARCHAR(30) | NOT NULL, DEFAULT 'nasdaq_data_link' | Data provider |

**Unique Constraint:** `(date, contract)` -- one row per contract per day.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** None. Consumed by the VRP calculator and cross-asset scoring.

**Validation Rules:**
- `high >= low` (when both non-null)
- `volume >= 0`
- `open_interest >= 0`

---

### 2.10 RegimeStates

**Purpose:** Market regime classification combining ADX-based primary detector (deterministic) with Online HMM secondary confirmation. Regime determines which strategy is active: `TRENDING` activates Strategy A, `RANGING` activates Strategy B. Regime detection runs on every 4H cycle.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| timestamp | TIMESTAMPTZ | NOT NULL | Assessment timestamp (aligned with 4H candle close) |
| pair | VARCHAR(10) | NOT NULL | Instrument code |
| regime | VARCHAR(15) | NOT NULL | Classification: `TRENDING`, `RANGING`, `VOLATILE`, `UNCERTAIN` |
| adx_value | NUMERIC(8,4) | nullable | ADX(14) value from primary detector |
| di_plus | NUMERIC(8,4) | nullable | DI+ value (directional indicator positive) |
| di_minus | NUMERIC(8,4) | nullable | DI- value (directional indicator negative) |
| bb_width_pct | NUMERIC(5,2) | nullable | BB Width percentile vs 252-day history (0-100) |
| primary_confidence | NUMERIC(5,4) | nullable | Confidence of ADX-based classification (0.0-1.0) |
| hmm_state | INTEGER | nullable | Online HMM hidden state (0 or 1) |
| hmm_probability | NUMERIC(5,4) | nullable | HMM state probability (0.0-1.0) |
| detectors_agree | BOOLEAN | nullable | True if ADX-based and HMM detectors agree on regime |
| atr_ratio | NUMERIC(8,4) | nullable | ATR current / ATR 20-period avg (volatility relative to recent history) |

**Unique Constraint:** `(timestamp, pair)` -- one regime assessment per pair per timestamp.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** None (consumed by signal engine). Implicitly linked to `ohlcv` and `technical_indicators` via timestamp.

**State Transitions (Regime):**

```
TRENDING ──────→ RANGING      (ADX drops below 20)
TRENDING ──────→ VOLATILE     (BB Width spikes > 80th pct + ATR ratio > 1.5)
RANGING  ──────→ TRENDING     (ADX rises above 25 + DI separation)
RANGING  ──────→ VOLATILE     (sudden volatility expansion)
VOLATILE ──────→ TRENDING     (ADX stabilizes > 25, BB Width normalizes)
VOLATILE ──────→ RANGING      (ADX < 20, BB Width normalizes)
UNCERTAIN ─────→ any          (when detectors disagree; resolves on agreement)
any ───────────→ UNCERTAIN    (when ADX and HMM give conflicting signals)
```

**Validation Rules:**
- `regime` must be one of: `TRENDING`, `RANGING`, `VOLATILE`, `UNCERTAIN`
- `adx_value` in range [0, 100]
- `di_plus` in range [0, 100]
- `di_minus` in range [0, 100]
- `bb_width_pct` in range [0, 100]
- `primary_confidence` in range [0.0, 1.0]
- `hmm_probability` in range [0.0, 1.0]
- `hmm_state` must be 0 or 1
- Primary detection rules (from PRD section 6.1):
  - `TRENDING`: ADX > 25 AND |DI+ - DI-| > 10 AND BB Width pct < 70
  - `RANGING`: ADX < 20 AND BB Width pct < 40
  - `VOLATILE`: BB Width pct > 80 AND ATR ratio > 1.5
  - `UNCERTAIN`: all other combinations

---

### 2.11 VarianceRiskPremium

**Purpose:** Variance Risk Premium (VRP) captures the difference between implied volatility (from CME options) and realized volatility (from daily returns). VRP has up to R-squared=17% for EUR/USD returns (Della Corte et al. 2021, JFE). Z-score standardized against trailing 1-year for signal generation.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| date | DATE | NOT NULL | Calculation date |
| pair | VARCHAR(10) | NOT NULL, DEFAULT 'EUR_USD' | Instrument (currently only EUR/USD) |
| implied_vol_1m | NUMERIC(8,4) | nullable | 1-month implied volatility from CME EUR/USD options |
| realized_vol_1m | NUMERIC(8,4) | nullable | 1-month realized volatility from daily returns |
| vrp | NUMERIC(8,4) | nullable | VRP = `implied_vol_1m - realized_vol_1m` |
| vrp_zscore | NUMERIC(8,4) | nullable | Z-score of VRP vs trailing 1-year distribution |
| source | VARCHAR(20) | NOT NULL, DEFAULT 'cme_nasdaq' | Data provider |

**Unique Constraint:** `(date, pair)` -- one VRP calculation per pair per day.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** None. Consumed by the cross-asset score calculator and 6-layer position sizing.

**Validation Rules:**
- `vrp` = `implied_vol_1m - realized_vol_1m` (application-level check)
- Volatilities are annualized percentages (e.g., 8.5 for 8.5%)
- `vrp_zscore` is unbounded but typically in range [-3, 3]
- Positive VRP (IV > RV) indicates risk premium being priced in

---

### 2.12 MonthEndFlows

**Purpose:** Captures month-end rebalancing flow signal based on relative performance of S&P 500 vs STOXX 600. When US equities outperform European equities within the month, pension funds and passive indexes rebalance by selling USD and buying EUR at month-end.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| date | DATE | NOT NULL | Calculation date |
| sp500_return_mtd | NUMERIC(8,4) | nullable | S&P 500 month-to-date return (decimal, e.g. 0.0250 = 2.5%) |
| stoxx600_return_mtd | NUMERIC(8,4) | nullable | STOXX 600 month-to-date return |
| performance_diff | NUMERIC(8,4) | nullable | `sp500_return_mtd - stoxx600_return_mtd` |
| flow_signal | NUMERIC(5,4) | nullable | Directional signal: -1.0 to +1.0 |
| business_days_to_month_end | INTEGER | nullable | Working days remaining until month-end |

**Unique Constraint:** `(date)` -- one calculation per day.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** None. Consumed by position sizing adjustments.

**Validation Rules:**
- `flow_signal` in range [-1.0, 1.0]
- `performance_diff` = `sp500_return_mtd - stoxx600_return_mtd` (application-level check)
- `business_days_to_month_end >= 0`
- Signal is most relevant when `business_days_to_month_end <= 5` (last week of month)

---

### 2.13 EMFXStress

**Purpose:** Emerging Market FX stress composite tracking USD strength against EM currencies (MXN, ZAR, TRY). When EM currencies weaken sharply against USD simultaneously, it signals broad USD strength / risk-off sentiment that also affects EUR/USD.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| timestamp | TIMESTAMPTZ | NOT NULL | Calculation timestamp |
| usd_mxn_change_1d | NUMERIC(8,4) | nullable | 1-day percentage change in USD/MXN |
| usd_zar_change_1d | NUMERIC(8,4) | nullable | 1-day percentage change in USD/ZAR |
| usd_try_change_1d | NUMERIC(8,4) | nullable | 1-day percentage change in USD/TRY |
| composite_zscore | NUMERIC(8,4) | nullable | Average of individual z-scores |
| stress_flag | BOOLEAN | nullable | `TRUE` if `composite_zscore > 1.5` SD |

**Unique Constraint:** `(timestamp)` -- one assessment per timestamp.

**Indexes:** The unique constraint implicitly creates an index.

**Relationships:** None. Consumed by position sizing adjustments and risk checks.

**Validation Rules:**
- `stress_flag` = `TRUE` when `composite_zscore > 1.5` (application-level check)
- When `stress_flag = TRUE`, position sizes should be reduced (risk-off environment)

---

### 2.14 Signal

**Purpose:** Core entity representing a trade recommendation generated by the deterministic signal engine and modulated by the LLM layer. Contains all component scores, LLM adjustments, entry/exit levels, and user action tracking. Each signal goes through a defined lifecycle from generation to execution or expiration.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Signal generation timestamp |
| pair | VARCHAR(10) | NOT NULL | Instrument code, e.g. `EUR_USD` |
| direction | VARCHAR(10) | NOT NULL | Trade direction: `BUY`, `SELL`, `NEUTRAL` |
| strength | NUMERIC(5,4) | NOT NULL | Deterministic signal strength: 0.0 to 1.0 |
| regime | VARCHAR(15) | NOT NULL | Active regime at signal time: `TRENDING`, `RANGING`, `VOLATILE`, `UNCERTAIN` |
| entry_price | NUMERIC(10,5) | nullable | Recommended entry price |
| stop_loss | NUMERIC(10,5) | nullable | Stop-loss level (ATR-based) |
| take_profit | NUMERIC(10,5) | nullable | Take-profit level |
| atr | NUMERIC(10,5) | nullable | ATR(14) at signal time (used for SL/TP calculation) |
| position_size | NUMERIC(12,2) | nullable | Recommended position in units (from 6-layer sizing) |
| technical_score | NUMERIC(5,4) | nullable | Technical analysis component score (0.0-1.0) |
| macro_score | NUMERIC(5,4) | nullable | Macro analysis component score (-1.0 to 1.0) |
| cross_asset_score | NUMERIC(5,4) | nullable | Cross-asset analysis component score |
| sentiment_score | NUMERIC(5,4) | nullable | News/sentiment component score |
| llm_conviction | NUMERIC(5,4) | nullable | LLM confidence modulation factor |
| llm_direction | VARCHAR(10) | nullable | LLM-suggested direction (cannot invert deterministic direction) |
| final_confidence | NUMERIC(5,4) | nullable | Final confidence after LLM modulation (+/-15% max) |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'pending' | Signal lifecycle state (see state machine below) |
| user_action | VARCHAR(20) | nullable | User decision: `approved`, `rejected`, `modified` |
| user_notes | TEXT | nullable | Free-text notes from user on approval/rejection/modification |

**Unique Constraint:** None beyond primary key (multiple signals can exist for the same pair/time).

**Indexes:** None explicitly defined in schema. Recommended additions:
- `idx_signals_status ON signals (status)` -- for filtering active signals
- `idx_signals_pair_created ON signals (pair, created_at DESC)` -- for recent signal lookup

**Relationships:**
- Referenced by `agent_reasoning.signal_id` (one-to-many: one signal has multiple agent reasoning entries)
- Referenced by `trades.signal_id` (one-to-one: one signal produces at most one trade)
- Referenced by `reflections.signal_id` (one-to-one: one signal has at most one reflection)

**State Transitions:** See Section 3.1 below.

**Validation Rules:**
- `direction` must be one of: `BUY`, `SELL`, `NEUTRAL`
- `strength` in range [0.0, 1.0]
- `final_confidence` in range [0.0, 1.0]
- `regime` must be one of: `TRENDING`, `RANGING`, `VOLATILE`, `UNCERTAIN`
- `status` must be one of: `pending`, `approved`, `rejected`, `executed`, `expired`
- `user_action` must be one of: `approved`, `rejected`, `modified` (or null)
- Signals with `final_confidence < 0.50` should not be presented for user approval
- LLM modulation is capped at +/-15%: `0.85 * strength <= final_confidence <= 1.15 * strength`
- LLM can never invert the deterministic `direction`
- If `direction = NEUTRAL`, the signal is logged but not presented to the user
- For BUY signals: `stop_loss < entry_price < take_profit`
- For SELL signals: `take_profit < entry_price < stop_loss`

---

### 2.15 AgentReasoning

**Purpose:** LLM audit trail storing the input, output, model, cost, and latency for each agent invocation during signal generation. Enables post-hoc analysis of LLM contributions and cost tracking.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| signal_id | INTEGER | FK -> signals(id) | Parent signal this reasoning belongs to |
| agent_name | VARCHAR(50) | NOT NULL | Agent identifier: `news_interpreter`, `macro_contextualizer`, `cross_asset_narrator`, `bull_researcher`, `bear_researcher`, `judge`, `risk_manager` |
| role | VARCHAR(50) | NOT NULL | Agent's functional role in the pipeline |
| input_summary | TEXT | nullable | Summary of data provided to the agent |
| output | TEXT | NOT NULL | Full agent response text |
| model_used | VARCHAR(50) | nullable | LLM model ID, e.g. `claude-haiku-4-5`, `gpt-4.1-mini` |
| tokens_used | INTEGER | nullable | Total tokens consumed (prompt + completion) |
| cost_usd | NUMERIC(8,6) | nullable | Estimated API cost in USD |
| latency_ms | INTEGER | nullable | Response time in milliseconds |
| memories_used | JSONB | nullable | Array of memory entries: `[{situation, reflection, score}]` |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Reasoning timestamp |

**Unique Constraint:** None beyond primary key (multiple agents reason about the same signal).

**Indexes:** Recommended:
- `idx_agent_reasoning_signal ON agent_reasoning (signal_id)` -- for fetching all reasoning for a signal

**Relationships:**
- `signal_id` -> `signals(id)` (many-to-one: multiple agent reasoning rows per signal)

**Validation Rules:**
- `agent_name` should be one of the recognized agent names listed above
- `tokens_used >= 0`
- `cost_usd >= 0`
- `latency_ms >= 0`
- `memories_used` must be valid JSONB array (when non-null)

---

### 2.16 Trade

**Purpose:** Represents an executed trade on OANDA (paper or live). Created when a signal is approved and executed. Tracks entry, exit, P&L, and the reason for closure. Each trade follows a lifecycle from open to closed, then reflected upon.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| signal_id | INTEGER | FK -> signals(id) | Originating signal |
| oanda_trade_id | VARCHAR(50) | nullable | OANDA broker trade identifier |
| pair | VARCHAR(10) | NOT NULL | Instrument code |
| direction | VARCHAR(10) | NOT NULL | `BUY` or `SELL` |
| entry_price | NUMERIC(10,5) | NOT NULL | Actual fill price |
| entry_time | TIMESTAMPTZ | NOT NULL | Actual fill timestamp |
| exit_price | NUMERIC(10,5) | nullable | Exit fill price (null while open) |
| exit_time | TIMESTAMPTZ | nullable | Exit fill timestamp (null while open) |
| stop_loss | NUMERIC(10,5) | nullable | Active stop-loss level |
| take_profit | NUMERIC(10,5) | nullable | Active take-profit level |
| position_size | NUMERIC(12,2) | nullable | Position size in units |
| pnl_pips | NUMERIC(10,1) | nullable | Profit/loss in pips (null while open) |
| pnl_usd | NUMERIC(12,2) | nullable | Profit/loss in USD (null while open) |
| exit_reason | VARCHAR(30) | nullable | Closure reason: `stop_loss`, `take_profit`, `time_stop`, `manual`, `event_stop` |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'open' | Trade lifecycle state: `open`, `closed` |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Record creation timestamp |

**Unique Constraint:** None beyond primary key.

**Indexes:** Recommended:
- `idx_trades_signal ON trades (signal_id)` -- for linking trades back to signals
- `idx_trades_status ON trades (status)` -- for filtering open trades
- `idx_trades_pair_time ON trades (pair, entry_time DESC)` -- for recent trade lookup

**Relationships:**
- `signal_id` -> `signals(id)` (many-to-one, but practically one-to-one)
- Referenced by `reflections.trade_id` (one-to-one: each closed trade gets one reflection)

**State Transitions:** See Section 3.2 below.

**Validation Rules:**
- `direction` must be `BUY` or `SELL`
- `status` must be `open` or `closed`
- `exit_reason` must be one of: `stop_loss`, `take_profit`, `time_stop`, `manual`, `event_stop` (or null if open)
- When `status = 'closed'`: `exit_price`, `exit_time`, `pnl_pips`, `pnl_usd`, and `exit_reason` must all be non-null
- When `status = 'open'`: `exit_price`, `exit_time`, `pnl_pips`, `pnl_usd`, and `exit_reason` must all be null
- `pnl_pips` for BUY: `(exit_price - entry_price) * 10000`
- `pnl_pips` for SELL: `(entry_price - exit_price) * 10000`
- Risk per trade must be <= 2% of capital (enforced at signal level)

---

### 2.17 Reflection

**Purpose:** Post-trade analysis generated by the Reflection Agent after a trade closes. Identifies which signal components were most/least predictive, extracts lessons learned, and adjusts analyst trust weights. Stored in BM25 memory indices (5 separate indices: technical_memory, macro_memory, sentiment_memory, trader_memory, risk_memory) for retrieval during future signal generation.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Auto-increment identifier |
| trade_id | INTEGER | FK -> trades(id) | The closed trade being reflected upon |
| signal_id | INTEGER | FK -> signals(id) | The originating signal |
| reflection_text | TEXT | NOT NULL | Full LLM-generated reflection analysis |
| most_predictive | VARCHAR(50) | nullable | Component that was most accurate: `technical`, `macro`, `cross_asset`, `sentiment` |
| least_predictive | VARCHAR(50) | nullable | Component that was least accurate |
| lesson_summary | TEXT | NOT NULL | Concise lesson extracted for memory storage |
| weights_before | JSONB | nullable | Component weights before adjustment, e.g. `{"technical": 0.25, "macro": 0.35, ...}` |
| weights_after | JSONB | nullable | Component weights after adjustment (+/-10% per trade) |
| model_used | VARCHAR(50) | nullable | LLM model used for reflection |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Reflection timestamp |

**Unique Constraint:** None beyond primary key (practically one reflection per trade).

**Indexes:** Recommended:
- `idx_reflections_trade ON reflections (trade_id)` -- for finding reflection by trade
- `idx_reflections_signal ON reflections (signal_id)` -- for finding reflection by signal

**Relationships:**
- `trade_id` -> `trades(id)` (one-to-one: each trade gets one reflection)
- `signal_id` -> `signals(id)` (one-to-one: each signal gets at most one reflection)

**Validation Rules:**
- `most_predictive` must be one of: `technical`, `macro`, `cross_asset`, `sentiment` (or null)
- `least_predictive` must be one of: `technical`, `macro`, `cross_asset`, `sentiment` (or null)
- `most_predictive != least_predictive` (when both non-null)
- `weights_before` and `weights_after` must be valid JSONB objects with keys summing to approximately 1.0
- Weight adjustment per trade is capped at +/-10%
- A reflection can only be created for a trade with `status = 'closed'`

---

## 3. State Machine Diagrams

### 3.1 Signal Lifecycle

```
                    ┌──────────┐
                    │ GENERATED│  (deterministic engine creates signal)
                    └────┬─────┘
                         │
                         │ confidence >= 0.50 AND direction != NEUTRAL
                         v
                    ┌──────────┐
                    │PRESENTED │  (shown to user via CLI/Telegram)
                    └────┬─────┘
                         │
              ┌──────────┼──────────┐
              │          │          │
              v          v          v
        ┌──────────┐ ┌──────────┐ ┌──────────┐
        │ APPROVED │ │ REJECTED │ │ MODIFIED │
        └────┬─────┘ └──────────┘ └────┬─────┘
             │         (terminal)      │
             │                         │ user adjusts SL/TP/size
             v                         v
        ┌──────────┐            ┌──────────┐
        │ EXECUTED │            │ EXECUTED │
        └──────────┘            └──────────┘
          (trade created)        (trade created with modifications)


        ┌──────────┐
        │ EXPIRED  │  (system crash recovery: signals older than 4H
        └──────────┘   without user action are marked expired)


  Database `status` column values: pending, approved, rejected, executed, expired

  Mapping:
    GENERATED  = status='pending', user_action=NULL
    PRESENTED  = status='pending', user_action=NULL  (presented to user)
    APPROVED   = status='approved', user_action='approved'
    REJECTED   = status='rejected', user_action='rejected'
    MODIFIED   = status='approved', user_action='modified'
    EXECUTED   = status='executed'
    EXPIRED    = status='expired'
```

### 3.2 Trade Lifecycle

```
                    ┌──────────┐
                    │   OPEN   │  (trade placed on OANDA)
                    └────┬─────┘
                         │
          ┌──────────────┼──────────────┬──────────────┐
          │              │              │              │
          v              v              v              v
    ┌──────────┐  ┌──────────┐  ┌───────────┐  ┌──────────────┐
    │  SL_HIT  │  │  TP_HIT  │  │ TIME_STOP │  │ MANUAL_CLOSE │
    └────┬─────┘  └────┬─────┘  └─────┬─────┘  └──────┬───────┘
         │             │              │               │
         │  P&L calculated, exit_reason set, status='closed'
         │             │              │               │
         v             v              v               v
    ┌──────────────────────────────────────────────────────┐
    │                     REFLECTED                         │
    │  (Reflection Agent analyzes trade outcome:            │
    │   - regime detection accuracy                         │
    │   - component predictiveness                          │
    │   - lessons learned                                   │
    │   - weight adjustments +/-10%                         │
    │   - stored in BM25 memory indices)                    │
    └──────────────────────────────────────────────────────┘


  Database representation:
    OPEN         = status='open', exit_reason=NULL
    SL_HIT       = status='closed', exit_reason='stop_loss'
    TP_HIT       = status='closed', exit_reason='take_profit'
    TIME_STOP    = status='closed', exit_reason='time_stop'
    MANUAL_CLOSE = status='closed', exit_reason='manual'
    EVENT_STOP   = status='closed', exit_reason='event_stop'
    REFLECTED    = trade is closed AND reflections row exists for trade_id
```

**Note on EVENT_STOP:** An additional exit reason not in the original lifecycle diagram. Triggered when a high-impact economic event is imminent and the risk manager decides to close the position preemptively.

---

## 4. Data Volume Estimates

Based on: single pair (EUR/USD), 3 timeframes (H4, H1, D), ~190-280 trades/year, 252 trading days/year.

| Table | Rows/Year | Calculation | Notes |
|-------|-----------|-------------|-------|
| **ohlcv** | ~12,300 | H4: 6/day x 252 = 1,512; H1: 24/day x 252 = 6,048; D: 252; per pair. With XAU_USD cross-asset: x1.5 | Primary query pattern: last 200 candles per timeframe |
| **technical_indicators** | ~7,800 | Mirrors ohlcv for EUR/USD only: 1,512 + 6,048 + 252 | Computed on each new candle close |
| **macro_indicators** | ~600 | ~50-100 data points/year per indicator, ~8-10 indicators (fed_funds, ecb_rate, CPI, GDP, PMI, etc.) | Updated on release schedule (monthly, quarterly) |
| **economic_events** | ~300-500 | ~12-15 high-impact events/year + ~100 medium + ~300 low impact for US + EU | Only high-impact events trigger Strategy C |
| **cot_reports** | ~52 | Weekly publication, 1 instrument (EURO_FX) | 3-day lag (Tuesday data, Friday publication) |
| **retail_sentiment** | ~2,000-4,000 | 1-4 snapshots/day x 252 trading days | Frequency depends on Myfxbook API availability |
| **news_articles** | ~5,000-10,000 | ~20-40 EUR/USD relevant articles/day from Finnhub + Alpha Vantage | Filtered by relevance_score > threshold |
| **cross_asset_prices** | ~1,000 | 4 assets (DXY, US10Y, DE10Y, XAU_USD) x 252 days | Daily granularity |
| **cme_futures** | ~252 | 1 front-month contract x 252 trading days | Daily granularity |
| **regime_states** | ~1,512 | 6 assessments/day (every 4H) x 252 days | Aligned with H4 candle closes |
| **variance_risk_premium** | ~252 | 1 calculation/day x 252 days | Requires CME options data |
| **month_end_flows** | ~252 | 1 calculation/day x 252 days | Signal strongest in last 5 business days of month |
| **em_fx_stress** | ~252-1,512 | 1-6 calculations/day x 252 days | Daily or aligned with H4 cycles |
| **signals** | ~500-1,000 | ~2-4 signal evaluations/day (most are NEUTRAL or below threshold) | Only ~190-280 result in trades |
| **agent_reasoning** | ~2,500-7,000 | ~5-7 agent entries per non-NEUTRAL signal x 500-1,000 signals | Largest text-volume table |
| **trades** | ~190-280 | Target trade frequency from PRD | ~0.75-1.1 trades/trading day on average |
| **reflections** | ~190-280 | One reflection per closed trade | Created asynchronously after trade closure |

**Total estimated rows/year:** ~35,000-45,000 (excluding news_articles: ~30,000-35,000)

**Storage estimate:** < 500 MB/year. PostgreSQL standard is more than adequate for this volume. TimescaleDB upgrade is unnecessary for the foreseeable future.

---

## 5. Migration Strategy

### 5.1 Technology

- **Tool:** Alembic (SQLAlchemy's migration companion)
- **ORM:** SQLAlchemy 2.x with declarative models
- **Driver:** psycopg2 (synchronous) or asyncpg (if async is needed)

### 5.2 Initial Migration

The first Alembic migration (`001_initial_schema.py`) creates all 17 tables defined in this document. This migration is idempotent and includes:

1. All `CREATE TABLE` statements with columns, types, and constraints
2. All `UNIQUE` constraints (defined inline in table creation)
3. All explicit indexes (e.g., `idx_ohlcv_pair_tf_time`)
4. All foreign key relationships (`agent_reasoning.signal_id`, `trades.signal_id`, `reflections.trade_id`, `reflections.signal_id`)

### 5.3 Migration Principles

1. **Additive only:** Subsequent migrations should only add columns, tables, or indexes. Destructive migrations (dropping columns/tables) require explicit approval and a deprecation period.

2. **Backward compatible:** New columns must have default values or be nullable so that existing application code continues to work during rolling deployments.

3. **Version controlled:** All migration files are committed to the repository alongside the SQLAlchemy models. The `alembic/versions/` directory is the single source of truth for schema history.

4. **Environment parity:** The same migration sequence runs in development, staging (paper trading), and production (live trading). No environment-specific schema divergence.

5. **Downgrade support:** Every migration must include a `downgrade()` function that reverses the changes, enabling rollback if a migration causes issues.

### 5.4 Migration Workflow

```
# Generate a new migration from model changes
alembic revision --autogenerate -m "add_column_x_to_signals"

# Review the generated migration file (ALWAYS review before applying)
# Ensure upgrade() and downgrade() are correct

# Apply migration
alembic upgrade head

# Rollback one step if needed
alembic downgrade -1

# Check current migration state
alembic current
alembic history
```

### 5.5 Seed Data

After the initial migration, seed scripts populate:
- `macro_indicators`: Historical FRED/ECB data (backfill)
- `ohlcv`: Historical OANDA candle data (backfill for backtesting)
- `cot_reports`: Historical CFTC data (backfill for 52-week percentile calculation)
- `economic_events`: Historical calendar data (backfill for Strategy C backtesting)

Seed scripts are separate from migrations and live in `scripts/seed/`.
