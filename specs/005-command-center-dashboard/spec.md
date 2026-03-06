# Feature Specification: APEX Command Center Dashboard

**Feature Branch**: `005-command-center-dashboard`
**Created**: 2026-03-05
**Status**: Draft
**Input**: User description: "Necesito que hagamos un front moderno donde se cargue toda esta informacion en un front minimalista y moderno, necesito las señales, las graficas, estrategias, ultimos eventos, calendarios, es decir, basicamente necesito todo, un centro de mando de toda la api y todo lo que tenemos el el framework"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Dashboard Overview with Portfolio & Signals (Priority: P1)

As a trader, I need a single-screen command center that shows my portfolio status, active signals, and current market regime at a glance, so I can make informed trading decisions without switching between multiple tools.

**Why this priority**: The dashboard overview is the entry point for all user interactions. Without it, no other feature is accessible. It delivers immediate value by consolidating portfolio health, signal status, and regime detection into one view.

**Independent Test**: Can be fully tested by loading the dashboard and verifying that portfolio balance/NAV/drawdown, active signals with direction/confidence/entry/SL/TP, and current market regime are all visible and updated.

**Acceptance Scenarios**:

1. **Given** the system has data from a completed pipeline cycle, **When** the user opens the dashboard, **Then** they see portfolio balance, NAV, unrealized P&L, drawdown percentage, and open trade count displayed prominently.
2. **Given** the pipeline has generated signals, **When** the user views the signals panel, **Then** each signal shows direction (LONG/SHORT), entry price, stop loss, take profit, confidence score, strategy name, and status (generated/approved/rejected).
3. **Given** the regime detector has classified the market, **When** the user views the regime indicator, **Then** the current regime (TRENDING/RANGING/VOLATILE/UNCERTAIN) is displayed with its confidence level and ADX value.
4. **Given** the user is on the dashboard, **When** new data arrives from the pipeline, **Then** the dashboard updates without requiring a full page reload.

---

### User Story 2 - Price Charts with Technical Indicators (Priority: P2)

As a trader, I need interactive price charts with overlaid technical indicators (Bollinger Bands, EMA 50/200, RSI, MACD, Stochastic, ADX) so I can visually confirm signal quality and understand market structure.

**Why this priority**: Charts are the core visual tool for any trading platform. Signal data without chart context is incomplete for decision-making.

**Independent Test**: Can be fully tested by loading the chart view, selecting different timeframes (H1, H4, D), and verifying that candlestick data renders with selectable indicator overlays.

**Acceptance Scenarios**:

1. **Given** candlestick data is available, **When** the user opens the chart view, **Then** an interactive candlestick chart renders for EUR/USD with zoom, pan, and crosshair functionality.
2. **Given** the chart is displayed, **When** the user selects a timeframe (H1, H4, Daily), **Then** the chart reloads with the appropriate candle data.
3. **Given** the chart is displayed, **When** the user toggles indicators (Bollinger Bands, EMA 50, EMA 200, RSI, MACD, Stochastic, ADX), **Then** the selected indicators render as overlays or sub-charts below the main chart.
4. **Given** a signal exists, **When** the user views the chart, **Then** signal entry, stop loss, and take profit levels are drawn as horizontal lines on the chart with labels.

---

### User Story 3 - Macro Data & Economic Calendar (Priority: P3)

As a trader, I need to see macro-economic context (interest rates, CPI, GDP, rate differential), the economic calendar with impact levels, and the latest news with sentiment scores, so I can understand the fundamental backdrop.

**Why this priority**: Macro context and calendar events directly influence signal confidence and strategy activation. This completes the fundamental analysis view.

**Independent Test**: Can be fully tested by loading the macro section and verifying interest rates, calendar events for the current week, and news headlines with sentiment labels are displayed.

**Acceptance Scenarios**:

1. **Given** macro data is available, **When** the user opens the macro panel, **Then** they see Fed funds rate, ECB deposit rate, rate differential, US/EU CPI, and US/EU GDP values.
2. **Given** calendar events exist, **When** the user views the calendar, **Then** events are listed with event name, country, time, impact level (High/Medium/Low), forecast, previous, and actual values. High-impact events are visually distinguished.
3. **Given** news articles are available, **When** the user views the news feed, **Then** articles show headline, source, publication time, and sentiment score with a bullish/bearish/neutral label.
4. **Given** the user views the calendar, **When** they filter by impact level (High only), **Then** only high-impact events are displayed.

---

### User Story 4 - Sentiment & Cross-Asset Intelligence (Priority: P4)

As a trader, I need a consolidated view of sentiment data (news sentiment, COT positioning) and cross-asset indicators (DXY, bond yields, gold, equity indices), so I can gauge market positioning and intermarket correlations.

**Why this priority**: Sentiment and cross-asset data provide the multi-dimensional context that differentiates this platform from simple charting tools.

**Independent Test**: Can be fully tested by loading the sentiment panel and verifying news sentiment score/label, COT net speculative and 52-week percentile, DXY, US10Y, DE10Y, gold, S&P 500, and STOXX 600 values are displayed.

**Acceptance Scenarios**:

1. **Given** sentiment data is available, **When** the user views the sentiment panel, **Then** they see news sentiment average with bullish/bearish/neutral label, COT net speculative position, and COT 52-week percentile.
2. **Given** cross-asset data is available, **When** the user views the cross-asset panel, **Then** DXY index, US 10Y yield, German 10Y yield, gold price, S&P 500 MTD return, and STOXX 600 MTD return are displayed.
3. **Given** COT data shows extreme positioning (above 90th or below 10th percentile), **When** the user views the sentiment panel, **Then** a visual warning highlights the contrarian risk.

---

### User Story 5 - Strategy Configuration & Pipeline Control (Priority: P5)

As a trader, I need to view strategy configurations, trust weight allocations, trigger a pipeline cycle manually, and approve/reject generated signals, so I can actively manage the trading system.

**Why this priority**: Active control over the system transforms the dashboard from a passive display into an operational command center.

**Independent Test**: Can be fully tested by viewing strategy configs, triggering a pipeline run, and approving or rejecting a signal.

**Acceptance Scenarios**:

1. **Given** the user is on the strategies panel, **When** they view the configuration, **Then** they see each strategy's name, regime filter, minimum R:R ratio, and current activation status based on regime.
2. **Given** the user is on the dashboard, **When** they click the "Run Pipeline" action, **Then** a pipeline cycle is triggered, a loading indicator is shown, and results (signals generated, duration) are displayed upon completion.
3. **Given** a signal with status "generated" exists, **When** the user clicks "Approve" on that signal, **Then** the signal status changes to "approved" and the UI reflects the update.
4. **Given** a signal with status "generated" exists, **When** the user clicks "Reject" on that signal, **Then** the signal status changes to "rejected" and the UI reflects the update.
5. **Given** the user views trust weights, **When** they see the allocations, **Then** technical, macro, cross-asset, and sentiment weight percentages are displayed with their current values.

---

### User Story 6 - LLM Intelligence Pipeline Visibility (Priority: P3)

As a trader, I need to see the full LLM intelligence pipeline output — central bank tone classification (hawkish/dovish/neutral), per-headline FinBERT sentiment breakdown, self-consistency check results, and the final confidence modulation — so I can understand why the system adjusted signal confidence and trust the AI reasoning.

**Why this priority**: The LLM pipeline is the core differentiator of APEX. Without visibility into its reasoning, the trader cannot trust or validate the AI-driven confidence adjustments. This is as critical as macro data for decision-making.

**Independent Test**: Can be fully tested by triggering a pipeline cycle with news headlines available, then verifying the LLM panel shows CB classification label/score, individual headline sentiments with FinBERT scores, self-consistency agreement percentage, and the final confidence adjustment delta.

**Acceptance Scenarios**:

1. **Given** the LLM pipeline has processed central bank text, **When** the user views the LLM panel, **Then** they see the CB classification result: label (hawkish/dovish/neutral), net score (-1 to +1), and per-sentence breakdown with individual classifications.
2. **Given** news headlines were analyzed by FinBERT, **When** the user views the LLM panel, **Then** each headline is listed with its individual sentiment score (-1 to +1), label (positive/negative/neutral), and the aggregate sentiment average.
3. **Given** the self-consistency checker ran, **When** the user views the LLM panel, **Then** they see the agreement percentage (e.g., "3/3 runs agreed"), the majority label, and whether the consistency check passed or failed.
4. **Given** confidence modulation was applied, **When** the user views a signal's detail, **Then** they see the base confidence, the LLM adjustment delta (e.g., "+4.5%"), the final confidence, and a breakdown of what contributed to the adjustment (CB tone 40%, news sentiment 30%, self-consistency 30%).
5. **Given** the LLM pipeline skipped modulation (e.g., self-consistency failed), **When** the user views the LLM panel, **Then** a clear explanation is shown: "Modulation skipped: self-consistency check failed (agreement below 60%)."

---

### User Story 7 - Full Pipeline Flow Visualization (Priority: P4)

As a trader, I need to see the complete pipeline flow — from data ingestion through regime detection, strategy selection, signal generation, meta-labeling, LLM modulation, to position sizing — so I can understand the full decision chain for each signal.

**Why this priority**: Understanding the full flow from data to signal builds trust and allows the trader to identify which stage filtered out potential signals or modified confidence.

**Independent Test**: Can be fully tested by triggering a pipeline cycle and verifying the pipeline status panel shows each stage with its status (passed/filtered/skipped), timing, and key outputs.

**Acceptance Scenarios**:

1. **Given** a pipeline cycle has completed, **When** the user views the pipeline flow panel, **Then** they see each stage listed in order: Data Ingestion → Regime Detection → Strategy Selection → Signal Generation → Meta-Labeling → LLM Modulation → Position Sizing.
2. **Given** a strategy was filtered out during strategy selection, **When** the user views the pipeline flow, **Then** the stage shows which strategies were active and which were excluded with the reason (e.g., "Trend Following: excluded — regime is UNCERTAIN, requires TRENDING").
3. **Given** a signal was filtered by meta-labeling, **When** the user views the pipeline flow, **Then** the meta-labeling stage shows the probability score and the threshold it failed to meet (e.g., "P(profit) = 0.42, threshold = 0.50 — FILTERED").
4. **Given** position sizing was applied, **When** the user views a signal, **Then** they see the sizing result: units, percentage of capital, and which sizing layers were applied (vol target, ERC, portfolio vol, Kelly, CPPI, correlation breaker).

---

### Edge Cases

- What happens when the backend is unreachable? The dashboard displays a connection error banner and retries automatically every 10 seconds.
- What happens when no signals have been generated yet? The signals panel shows an empty state message: "No signals generated. Run the pipeline or wait for the next scheduled cycle."
- What happens when calendar/news data is empty? The respective panels show "No data available for this period" rather than broken layouts.
- What happens when the pipeline is already running and the user triggers another run? The trigger button is disabled with a "Pipeline running..." state until the current cycle completes.
- What happens when the user's screen is small (tablet/mobile)? The layout adapts responsively, stacking panels vertically with collapsible sections.
- What happens when LLM models failed to load (FOMC-RoBERTa or FinBERT unavailable)? The LLM panel shows "LLM components unavailable — confidence modulation skipped" with the specific models that failed to initialize.
- What happens when no CB text is available (no recent FOMC meeting)? The CB classification section shows "No central bank statement available" and the modulation contribution from CB tone is displayed as 0%.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST display a dashboard overview showing portfolio balance, NAV, unrealized P&L, drawdown percentage, max drawdown, and open trade count.
- **FR-002**: System MUST display current market regime (TRENDING/RANGING/VOLATILE/UNCERTAIN) with confidence level, ADX value, and detector agreement status.
- **FR-003**: System MUST list all generated signals with direction, entry price, stop loss, take profit, confidence, strategy ID, R:R ratio, expected value, and status.
- **FR-004**: System MUST render interactive candlestick charts for EUR/USD with H1, H4, and Daily timeframe selection.
- **FR-005**: System MUST support toggling technical indicator overlays: Bollinger Bands, EMA 50, EMA 200, RSI (sub-chart), MACD (sub-chart), Stochastic (sub-chart), and ADX (sub-chart).
- **FR-006**: System MUST display signal levels (entry, SL, TP) as horizontal annotations on the price chart.
- **FR-007**: System MUST display macro-economic context: Fed funds rate, ECB deposit rate, rate differential, US/EU CPI year-over-year, US/EU GDP quarter-over-quarter.
- **FR-008**: System MUST display the economic calendar for the current week with event name, country, time, impact level, forecast, previous, and actual values.
- **FR-009**: System MUST allow filtering economic calendar events by impact level (High, Medium, Low).
- **FR-010**: System MUST display news articles with headline, source, publication time, and sentiment score with bullish/bearish/neutral label.
- **FR-011**: System MUST display sentiment data: news sentiment average with label, COT net speculative positions, and COT 52-week percentile.
- **FR-012**: System MUST display cross-asset data: DXY, US 10Y yield, DE 10Y yield, gold price, S&P 500 MTD return, STOXX 600 MTD return.
- **FR-013**: System MUST allow the user to trigger a pipeline cycle manually and display results upon completion.
- **FR-014**: System MUST allow the user to approve or reject individual signals.
- **FR-015**: System MUST display strategy configurations: name, regime filter, minimum R:R, and current activation status.
- **FR-016**: System MUST display trust weight allocations (technical, macro, cross-asset, sentiment percentages).
- **FR-021**: System MUST display the CB classification result: label (hawkish/dovish/neutral), net score (-1 to +1), and per-sentence classification breakdown.
- **FR-022**: System MUST display per-headline FinBERT sentiment analysis: each headline with its score (-1 to +1), label, and the aggregate average.
- **FR-023**: System MUST display the self-consistency check result: number of runs, agreement percentage, majority label, and pass/fail status.
- **FR-024**: System MUST display confidence modulation breakdown for each signal: base confidence, LLM adjustment delta, final confidence, and contribution weights (CB tone, news sentiment, self-consistency).
- **FR-025**: System MUST display a clear explanation when LLM modulation was skipped, including the specific reason (e.g., self-consistency failure, no headlines available, no CB text).
- **FR-026**: System MUST display the full pipeline flow for the last cycle: each stage (Data Ingestion, Regime Detection, Strategy Selection, Signal Generation, Meta-Labeling, LLM Modulation, Position Sizing) with status (passed/filtered/skipped) and key outputs.
- **FR-027**: System MUST show which strategies were active vs excluded during strategy selection, with the reason for exclusion (regime mismatch).
- **FR-028**: System MUST display meta-labeling results: probability score and whether the signal passed or was filtered by the threshold.
- **FR-029**: System MUST display position sizing breakdown: units, percentage of capital, and which sizing layers contributed (vol target, ERC, portfolio vol, Kelly, CPPI, correlation breaker).
- **FR-017**: System MUST update displayed data automatically when new pipeline data is available, without requiring a full page reload.
- **FR-018**: System MUST show a connection error state when the backend is unreachable and retry automatically.
- **FR-019**: System MUST display appropriate empty states when no data is available for any panel.
- **FR-020**: System MUST be responsive, adapting layout for desktop (1280px+) and tablet (768px+) viewports.

### Key Entities

- **Portfolio Snapshot**: Represents the current portfolio state — balance, NAV, unrealized P&L, drawdown, open trade count, CPPI multiplier, aggregate risk percentage.
- **Signal**: A trading signal with direction, price levels (entry/SL/TP), confidence score, component scores (technical/macro/sentiment/cross-asset/meta-label/LLM modulation), strategy ID, status, and expiry.
- **Market Regime**: Current market classification (trending/ranging/volatile/uncertain) with confidence, ADX value, and detector agreement.
- **Economic Event**: A calendar event with name, country, time, impact level, forecast, previous, and actual values.
- **News Article**: A headline with source, publication time, summary, and sentiment score.
- **Macro Context**: Aggregated macro-economic indicators — interest rates, inflation, GDP growth, rate differential.
- **Cross-Asset Data**: Intermarket indicators — dollar index, bond yields, gold, equity index returns, VRP z-score.
- **Sentiment Summary**: Combined sentiment — news sentiment average/label, COT positioning, retail positioning.
- **Strategy Config**: Strategy parameters — name, regime filter, minimum R:R, vol target.
- **Trust Weights**: Allocation weights for signal component scoring — technical, macro, cross-asset, sentiment.
- **CB Classification**: Central bank tone analysis result — label (hawkish/dovish/neutral), net score, confidence, per-sentence breakdown.
- **FinBERT Sentiment Detail**: Per-headline sentiment analysis — headline text, score (-1 to +1), label, plus aggregate average.
- **Self-Consistency Result**: Multi-run agreement check — number of runs, agreement percentage, majority label, pass/fail status.
- **Confidence Modulation**: LLM adjustment applied to signal — base confidence, adjustment delta, final confidence, component contributions (CB 40%, sentiment 30%, consistency 30%).
- **Pipeline Stage Status**: Per-stage execution result — stage name, status (passed/filtered/skipped), duration, key outputs, filter reason if applicable.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Users can view all critical trading information (portfolio, signals, regime, macro, calendar, sentiment, cross-asset) from a single screen within 3 seconds of loading.
- **SC-002**: Users can trigger a pipeline cycle and see results within 30 seconds (limited by pipeline execution time, not UI).
- **SC-003**: Users can approve or reject a signal in 2 clicks or fewer.
- **SC-004**: Dashboard data refreshes automatically within 5 seconds of new pipeline data becoming available.
- **SC-005**: Users can switch chart timeframes and toggle indicators with updates rendering in under 2 seconds.
- **SC-006**: The dashboard is fully usable on screens 1280px wide or larger without horizontal scrolling.
- **SC-007**: 100% of existing backend data (all 20+ endpoints) is accessible through the dashboard without needing to use the CLI or direct API calls.
- **SC-008**: When the backend is unreachable, users see a clear error indication within 5 seconds and automatic reconnection attempts occur every 10 seconds.
- **SC-009**: Users can trace the full decision chain for any signal — from data ingestion through all 7 pipeline stages to final sizing — within 3 clicks from the signal card.
- **SC-010**: Users can see the LLM intelligence breakdown (CB tone, per-headline sentiment, self-consistency, confidence adjustment) for the most recent pipeline cycle without navigating away from the main dashboard.

## Assumptions

- The existing backend API (25+ endpoints) covers most data needs. New backend endpoints will be needed to expose LLM pipeline details (CB classification, FinBERT per-headline breakdown, self-consistency results, pipeline stage status) since these are currently only available in structured logs.
- The dashboard is intended for a single user (the trader/system operator). Multi-user authentication is out of scope.
- EUR/USD is the only currency pair supported in the current system; the dashboard reflects this single-pair focus.
- The dashboard is a read-heavy interface; write operations are limited to pipeline trigger, signal approve/reject.
- Real-time price streaming is not required; the dashboard polls the backend or uses the existing SSE stream endpoint for updates.
- The design should be dark-themed, consistent with financial/trading platform conventions.

## Out of Scope

- Multi-user authentication and role-based access control
- Mobile-optimized layout (below 768px)
- Direct trade execution from the dashboard (OANDA integration)
- Historical backtesting UI (backtest runs via CLI, results could be added later)
- Custom indicator configuration or strategy parameter editing from the UI
- Push notifications (email, SMS, or browser push)
