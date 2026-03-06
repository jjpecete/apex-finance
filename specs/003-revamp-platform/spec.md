# Feature Specification: APEX Multi-Agent EUR/USD Trading Platform

**Feature Branch**: `003-revamp-platform`
**Created**: 2026-03-04
**Status**: Draft
**Input**: User description: "Multi-strategy regime-aware portfolio trading platform for EUR/USD. 3 concurrent strategies (trend-following, mean-reversion, event-driven), hybrid deterministic + LLM architecture, 6-layer position sizing, gold-standard backtesting."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Receive Actionable Trade Signal (Priority: P1)

As a trader, I want to receive a structured trade recommendation for EUR/USD with entry price, stop loss, take profit, position size, and confidence score so I can make an informed decision to approve or reject the trade.

**Why this priority**: This is the core value proposition. Without signals, nothing else matters. The system must ingest data, detect regime, generate signals, calculate risk, and present a recommendation.

**Independent Test**: Can be fully tested by running a scheduled analysis cycle with historical data and verifying a signal card is produced with all required fields populated and within valid ranges.

**Acceptance Scenarios**:

1. **Given** the system has ingested current EUR/USD price data, macro indicators, and news sentiment, **When** the 4H candle closes during London-NY overlap, **Then** the system produces a signal card with direction (BUY/SELL/NEUTRAL), entry price, stop loss (2x ATR), take profit (4x ATR), position size, and confidence score (0.0-1.0).
2. **Given** the regime is detected as TRENDING with ADX > 25 and DI confirming direction, **When** price breaks the Donchian(20) channel, **Then** Strategy A generates a SELL or BUY signal aligned with macro direction.
3. **Given** the regime is detected as RANGING with ADX < 20, **When** price touches a Bollinger Band extreme with RSI confirmation, **Then** Strategy B generates a mean-reversion signal in the macro-aligned direction.
4. **Given** a high-impact macro event releases data with |standardized surprise| > threshold, **When** 5 minutes have passed since release, **Then** Strategy C generates an event-driven signal with appropriate direction and asymmetric sizing for negative surprises.
5. **Given** any generated signal, **When** the system presents it to the user, **Then** the signal card includes regime classification, component scores (technical, macro, cross-asset, sentiment), LLM confidence adjustment rationale, and risk check results.

---

### User Story 2 - Approve and Execute Trade via Paper Trading (Priority: P1)

As a trader, I want to approve, reject, or modify a signal via a CLI interface and have the system execute the approved trade on my OANDA practice account so I can validate the strategy with real market conditions without risking money.

**Why this priority**: Equal to US1 because signal generation without execution is incomplete. The end-to-end loop from signal to trade is the MVP.

**Independent Test**: Can be tested by approving a signal and verifying the corresponding order appears on the OANDA practice account with correct parameters.

**Acceptance Scenarios**:

1. **Given** a signal is presented with confidence ≥ 0.50, **When** the user approves it, **Then** the system places the corresponding order on OANDA with the exact entry, SL, TP, and position size from the signal.
2. **Given** a signal is presented, **When** the user rejects it, **Then** the system logs the rejection reason and does not place any order.
3. **Given** a signal is presented, **When** the user modifies parameters (e.g., tighter stop loss), **Then** the system recalculates position size based on new SL and executes with modified parameters.
4. **Given** an open trade, **When** the trade hits SL, TP, or time stop, **Then** the system records the outcome (P&L in pips and USD, exit reason, hold duration) and triggers a reflection cycle.

---

### User Story 3 - Portfolio Risk Management in Real Time (Priority: P1)

As a trader, I want the system to automatically manage risk across all 3 strategies so that no single trade or drawdown can cause catastrophic loss.

**Why this priority**: Risk management is inseparable from signal generation. Without it, the system is dangerous.

**Independent Test**: Can be tested by simulating a drawdown scenario and verifying position sizes reduce according to the CPPI graduated schedule.

**Acceptance Scenarios**:

1. **Given** current portfolio drawdown is 4%, **When** a new signal is generated, **Then** position size is reduced by 25% (CPPI Layer 5).
2. **Given** portfolio drawdown reaches 15%, **When** any new signal is generated, **Then** the system halts all trading and alerts the user.
3. **Given** Strategy A and Strategy B have rolling 21-day correlation > 0.70, **When** a new signal is generated for either, **Then** both strategies have position sizes reduced by 30% (correlation circuit breaker).
4. **Given** aggregate open risk across all strategies is ≥ 3% of capital, **When** a new signal would add risk, **Then** the signal is queued until open risk decreases.
5. **Given** any trade, **When** position size is calculated, **Then** it passes through all 6 layers (strategy vol target, risk parity, portfolio vol target, dynamic Kelly, CPPI drawdown, correlation breaker) and the result never exceeds 1.5% of capital.

---

### User Story 4 - Central Bank Communication Analysis (Priority: P2)

As a trader, I want the system to automatically classify ECB and Fed communications as hawkish/dovish/neutral in real time so the event-driven strategy can trade on the information edge that quantitative systems cannot extract.

**Why this priority**: This is the unique LLM-as-data-source edge. It enhances Strategy C significantly but the system can operate without it (using only surprise magnitude).

**Independent Test**: Can be tested by feeding historical CB statements to the classifier and comparing output against known hawkish/dovish labels.

**Acceptance Scenarios**:

1. **Given** a new FOMC or ECB press release is published, **When** the system processes it, **Then** FOMC-RoBERTa classifies each sentence as hawkish/dovish/neutral with a confidence score within 30 seconds.
2. **Given** a classified statement, **When** the system computes the tone delta vs the previous meeting, **Then** it determines if the CB became MORE hawkish or dovish relative to expectations.
3. **Given** a CB event with |tone_delta| > threshold, **When** combined with the surprise magnitude, **Then** Strategy C uses this as directional input for the event-driven trade.
4. **Given** a CB classification, **When** self-consistency check (3 runs) shows < 60% agreement, **Then** the system marks confidence as low and does not use it as a signal input.

---

### User Story 5 - Backtest and Validate Strategies (Priority: P2)

As a trader, I want to backtest all strategies on historical data using gold-standard methodology so I can determine whether the edge is statistically real before risking capital on paper trading.

**Why this priority**: No strategy should run live (even paper) without statistical validation. This is the "should we continue or stop?" gate.

**Independent Test**: Can be tested by running the full walk-forward analysis pipeline on historical data and verifying DSR, PBO, and Monte Carlo outputs against defined thresholds.

**Acceptance Scenarios**:

1. **Given** Dukascopy tick data and ALFRED vintage macro data for 2010-2025, **When** the system runs Walk-Forward Analysis with 8 rolling windows (75/25 split), **Then** it reports WFE per window and overall profitability in ≥ 6/8 OOS windows.
2. **Given** backtest results for any strategy, **When** the system calculates DSR, **Then** DSR ≥ 0.95 accounting for all parameter combinations tested.
3. **Given** backtest results, **When** the system runs CSCV with 16 subsets, **Then** PBO < 0.50.
4. **Given** backtest results, **When** the system runs Monte Carlo permutation with 10,000 shuffles, **Then** p-value < 0.05.
5. **Given** all backtested metrics, **When** the system applies a 30% haircut, **Then** haircutted Sharpe > 0.5 and haircutted win rate > 45%.
6. **Given** the backtest pipeline, **When** Strategy C trades are evaluated, **Then** transaction costs of 10-30 pips are applied (not 1-2 pips).

---

### User Story 6 - Post-Trade Reflection and Learning (Priority: P3)

As a trader, I want the system to learn from each closed trade by analyzing what worked and what failed so that agent memories improve over time.

**Why this priority**: Learning improves long-term performance but is not required for the MVP signal→trade loop.

**Independent Test**: Can be tested by closing a trade and verifying that a reflection entry is stored in the BM25 memory and retrieved for similar future situations.

**Acceptance Scenarios**:

1. **Given** a trade closes (via SL, TP, time stop, or manual), **When** the reflection agent runs, **Then** it produces a structured analysis identifying the most and least predictive data sources and stores it in BM25 memory.
2. **Given** a stored reflection, **When** a new analysis cycle encounters a similar situation (BM25 similarity > 0.3), **Then** the relevant past memories are injected into the agent context.
3. **Given** 20+ closed trades, **When** reviewing memory retrieval quality, **Then** > 50% of retrieved memories are judged relevant by the user.

---

### User Story 7 - Cross-Asset Signal Enhancement (Priority: P3)

As a trader, I want the system to incorporate unique cross-asset signals (Variance Risk Premium, month-end flows, EM FX stress) so the strategy has edges that retail competitors do not implement.

**Why this priority**: These are differentiating signals but the core system functions without them.

**Independent Test**: Can be tested by verifying VRP z-score, month-end flow signal, and EM stress composite are correctly calculated against known historical values.

**Acceptance Scenarios**:

1. **Given** CME EUR/USD options implied vol and realized vol data, **When** the system calculates VRP, **Then** VRP z-score is standardized against trailing 1-year distribution and available for position sizing adjustment.
2. **Given** S&P 500 and STOXX 600 month-to-date returns with ≤ 3 business days to month end, **When** the performance differential exceeds 1%, **Then** a month-end flow signal is generated in the predicted rebalancing direction.
3. **Given** USD/MXN, USD/ZAR, and USD/TRY daily returns, **When** all 3 EM currencies weaken by > 1 SD simultaneously, **Then** an EM FX stress flag is raised as a bearish EUR early warning.

---

### Edge Cases

- When OANDA API is temporarily unavailable during a scheduled cycle, the system queues the signal and retries execution every 60 seconds (max 5 attempts). If all retries fail, it alerts the user and logs the failure.
- How does the system behave when HMM and ADX disagree on regime classification?
- What happens if a high-impact event occurs during an already-open Strategy A trade?
- How does the system handle a flash crash (ATR ratio > 3.0 in seconds)?
- What happens when the meta-labeling RF model returns P(profit) = exactly 0.50?
- How does the system behave during market holidays or reduced liquidity periods?
- On system crash or restart, the system recovers state from the database and resumes at the next scheduled cycle. No high-availability infrastructure is required for paper trading. Signals in GENERATED or PRESENTED state at crash time are marked EXPIRED on recovery.
- When two strategies generate conflicting signals simultaneously (e.g., A says SELL, B says BUY), both execute independently. Each strategy operates within its own risk budget. The 6-layer position sizing pipeline and correlation circuit breaker (Layer 6) manage aggregate portfolio risk without strategies needing awareness of each other.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST ingest EUR/USD OHLCV data at H4, H1, and D timeframes from OANDA every scheduled cycle.
- **FR-002**: System MUST calculate and cache technical indicators (Donchian, ADX, DI+/DI-, BB, RSI, MACD, ATR, Stochastic) deterministically — same input MUST always produce same output.
- **FR-003**: System MUST detect market regime as TRENDING, RANGING, VOLATILE, or UNCERTAIN using ADX+DI+BB Width as primary method.
- **FR-004**: System MUST run an Online HMM (Cappe 2009) as secondary regime confirmation that never introduces look-ahead bias.
- **FR-005**: System MUST generate Strategy A signals only when 4 conditions are met: regime=TRENDING, Donchian breakout, macro alignment, COT not contrarian.
- **FR-006**: System MUST train a meta-labeling Random Forest on triple-barrier labels to determine whether to take a Strategy A trade (P(profit) > 0.5).
- **FR-007**: System MUST generate Strategy B signals only in RANGING regime with BB touch + RSI extreme + macro direction filter.
- **FR-008**: System MUST generate Strategy C signals within 5min-3h window after high-impact events when |standardized surprise| exceeds tier-specific threshold (see FR-029).
- **FR-009**: System MUST classify CB communications using FOMC-RoBERTa locally (per-sentence, confidence-weighted aggregation) for Strategy C.
- **FR-010**: System MUST calculate position size through 6 layers: strategy vol target → risk parity → portfolio vol target → dynamic Kelly → CPPI drawdown → correlation breaker.
- **FR-011**: System MUST implement CPPI graduated drawdown control (25% reduction at 3% DD, 50% at 5%, 75% at 10%, halt at 15%).
- **FR-012**: System MUST execute approved trades on OANDA practice account with correct entry, SL, TP, and position size.
- **FR-013**: System MUST persist every signal with all input data, component scores, LLM adjustments, and risk check results for audit trail.
- **FR-014**: System MUST never allow LLM to invert a signal's direction — maximum confidence modulation is ±15%.
- **FR-015**: System MUST backtest using Dukascopy price data and ALFRED vintage macro data to prevent look-ahead bias.
- **FR-016**: System MUST validate backtests with DSR ≥ 0.95, PBO < 0.50, Monte Carlo p < 0.05, and apply 30% haircut to all metrics.
- **FR-017**: System MUST calculate VRP (implied vol - realized vol, z-score standardized) as a cross-asset position sizing signal.
- **FR-018**: System MUST compute month-end rebalancing flow signal based on S&P 500 vs STOXX 600 return differential.
- **FR-019**: System MUST monitor EM FX stress composite (USD/MXN, USD/ZAR, USD/TRY) as an early warning indicator.
- **FR-020**: System MUST trigger post-trade reflection when any trade closes and store structured lessons in BM25 memory.
- **FR-021**: System MUST run SHAP feature importance analysis on the meta-labeling model and remove features with mean |SHAP| < 0.01.
- **FR-022**: System MUST apply asymmetric position sizing for Strategy C: +20% for negative surprises (documented greater impact).
- **FR-023**: System MUST prefer execution during London-NY overlap (12:00-17:00 GMT) and deprioritize Asian session signals unless confidence > 0.70.
- **FR-024**: System MUST support a dual trigger model: scheduled (every 4H) for Strategies A/B and event-driven (post-release) for Strategy C.
- **FR-025**: System MUST apply a carry conviction overlay that adjusts position size ±20% based on interest rate differential (fed_rate vs ecb_rate) alignment with trade direction.
- **FR-026**: System MUST enforce max 3 concurrent open trades (one per active strategy). Additional signals for a strategy with an open trade MUST be queued.
- **FR-027**: System MUST enforce minimum risk:reward ratios per strategy: Strategy A ≥ 1:2, Strategy B ≥ 1:1.5, Strategy C ≥ 1:2. Signals below these thresholds MUST be rejected.
- **FR-028**: System MUST use EWMA (lambda=0.94) for all volatility estimations (more recent-weighted than simple moving average).
- **FR-029**: System MUST differentiate event surprise thresholds by tier: Tier 1 events (FOMC, NFP, ECB) require |surprise| > 0.75 SD; Tier 2 events (CPI, PMI, Retail Sales) require |surprise| > 1.0 SD.
- **FR-030**: System MUST maintain 5 domain-specific BM25 memory stores (technical, macro, sentiment, trader, risk) for post-trade reflections, each queried independently with k=2 and similarity threshold > 0.3.
- **FR-031**: System MUST update analyst trust weights ±10% per trade based on which data source was most/least predictive, with normalization to sum to 1.0.

### Key Entities

- **Signal**: A trade recommendation with direction, entry, SL, TP, position size, confidence, component scores, and regime context. Generated by the deterministic engine + LLM modulation. Lifecycle: GENERATED → PRESENTED → APPROVED/REJECTED/MODIFIED → EXECUTED/EXPIRED.
- **Trade**: An executed signal on the broker account, with entry/exit prices, P&L, hold duration, and exit reason. Links back to its originating signal. Lifecycle: OPEN → SL_HIT/TP_HIT/TIME_STOP/MANUAL_CLOSE → REFLECTED.
- **Regime State**: A point-in-time classification of the market (TRENDING/RANGING/VOLATILE/UNCERTAIN) with detector agreement status and confidence.
- **Strategy**: One of three independent trading strategies (A: Trend-Following, B: Mean-Reversion, C: Event-Driven), each with its own entry rules, exit rules, and risk budget.
- **CB Classification**: A structured output from FOMC-RoBERTa classifying a central bank statement with per-sentence labels, aggregate score, and tone delta vs previous meeting.
- **Reflection**: A post-trade analysis identifying predictive vs misleading data sources, stored in BM25 memory for future retrieval.
- **VRP Signal**: Variance Risk Premium computed as implied vol minus realized vol, z-score standardized against trailing 1-year distribution.
- **Portfolio State**: Aggregate risk metrics across all strategies including current drawdown, pairwise correlations, 1st PC variance ratio, and CPPI multiplier.

## Clarifications

### Session 2026-03-04

- Q: What is the user interface channel for signal approval/rejection/modification? → A: CLI / terminal interface for MVP.
- Q: What happens when OANDA API is unavailable during a scheduled cycle? → A: Queue signal and retry execution every 60s (max 5 attempts), alert user if all retries fail.
- Q: What are the state transitions for Signal and Trade entities? → A: Signal: GENERATED → PRESENTED → APPROVED/REJECTED/MODIFIED → EXECUTED/EXPIRED. Trade: OPEN → SL_HIT/TP_HIT/TIME_STOP/MANUAL_CLOSE → REFLECTED.
- Q: What are the availability and recovery requirements? → A: Best-effort with checkpointing. On restart, recover state from DB and process next scheduled cycle. No HA required for paper trading.
- Q: What happens when two strategies generate conflicting signals simultaneously? → A: Both execute independently. Each strategy has its own risk budget. The 6-layer position sizing and correlation circuit breaker manage aggregate risk.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The system generates a complete signal card within 20 seconds of a scheduled trigger and within 15 seconds of an event trigger.
- **SC-002**: Walk-Forward Analysis produces profitable results in ≥ 6 out of 8 OOS windows on 2010-2025 data.
- **SC-003**: After 30% haircut, portfolio Sharpe ratio exceeds 0.5 in backtesting.
- **SC-004**: All 3 statistical validation tests pass (DSR ≥ 0.95, PBO < 0.50, Monte Carlo p < 0.05) before paper trading begins.
- **SC-005**: During paper trading, no risk rule is ever violated (max 1.5% per trade, CPPI activations respected, aggregate open risk ≤ 3%).
- **SC-006**: 100% of signals have a complete audit trail (all inputs, scores, reasoning, and risk checks persisted).
- **SC-007**: CB classification achieves ≥ 70% agreement with known hawkish/dovish labels on historical test data.
- **SC-008**: Strategy A and Strategy B maintain rolling 21-day correlation below 0.30 during paper trading (confirming barbell diversification).
- **SC-009**: After 6 months of paper trading (≥ 100 trades), portfolio Sharpe > 0.0 (positive edge confirmed).
- **SC-010**: Total operational cost (LLM API calls + data APIs) remains below $50/month during paper trading.
- **SC-011**: Memory retrieval provides relevant past situations > 50% of the time after 20+ closed trades.
- **SC-012**: SHAP analysis is run after meta-labeling training, and features with |SHAP| < 0.01 are removed from the model.
