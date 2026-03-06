# PRD: APEX — Multi-Agent EUR/USD Swing Trading Platform

**Version:** 3.0
**Date:** 2026-03-04
**Author:** Javier Pecete
**Status:** Draft — Second extreme evaluation: signal simplification, CPPI drawdown, new cross-asset signals, rigorous backtesting
**Branch:** 003-revamp-platform

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement](#2-problem-statement)
3. [Goals & Non-Goals](#3-goals--non-goals)
4. [Trading Strategy](#4-trading-strategy)
5. [System Architecture](#5-system-architecture)
6. [Deterministic Layer (Signal Engine)](#6-deterministic-layer-signal-engine)
7. [LLM Layer (Classification-First, No Debate)](#7-llm-layer-v3--classification-first-no-debate)
8. [Memory & Reflection System](#8-memory--reflection-system)
9. [Data Sources & APIs](#9-data-sources--apis)
10. [Database Schema](#10-database-schema)
11. [Agent Specifications](#11-agent-specifications)
12. [Signal Generation Flow](#12-signal-generation-flow)
13. [Risk Management](#13-risk-management)
14. [User Interface & Notifications](#14-user-interface--notifications)
15. [Backtesting Framework](#15-backtesting-framework)
16. [Technical Stack](#16-technical-stack)
17. [Phased Rollout Plan](#17-phased-rollout-plan)
18. [Realistic Expectations & Error Rates](#18-realistic-expectations--error-rates)
19. [Validation Protocol](#19-validation-protocol)
20. [Success Metrics](#20-success-metrics)
21. [References](#21-references)

---

## 1. Executive Summary

APEX is a **multi-strategy, hybrid** trading system for EUR/USD that runs a **portfolio of 3 uncorrelated strategies** (trend-following, mean-reversion, event-driven) on a deterministic signal engine augmented by LLM-powered analysis. The system uses **4H and 1H timeframes** with a **hybrid execution model** (scheduled every 4H + event-triggered after macro releases).

### v3 Core Design Principles (after second extreme evaluation)

1. **Portfolio over single strategy** — Running 3 uncorrelated strategies simultaneously increases Sharpe by ~24% (Clenow 2019) and reaches statistical significance 3x faster.
2. **Simplicity in signals, complexity in sizing** — Entry signals use 3-4 conditions max (avoiding the "12-condition trap" where P(all correct) = 14.2%). Complexity moves to 6-layer position sizing (see section 13).
3. **LLMs as structured data sources** — FOMC-RoBERTa (local, free) for CB classification + Fin-E5/FAISS for historical similarity + self-consistency classification. NO debate pattern (unproven, expensive). See section 7.
4. **Event-driven signals, not event avoidance** — Post-event 5min-3h window is the highest signal-to-noise period (Andersen et al. 2003, AER). We TARGET it.
5. **Donchian over MACD as primary signal** — Donchian Channel breakout has 1 parameter (vs MACD's 3), captures structural tails, and has 100+ years of evidence (Hurst/Ooi/Pedersen 2017). MACD becomes a feature in the meta-labeling model.
6. **CPPI graduated drawdown control** — Replace binary "5% weekly stop" with graduated deleveraging (25% at 3%, 50% at 5%, 75% at 10%, halt at 15%). Based on Black & Perold 1992.
7. **Cross-asset signals nobody implements** — Variance Risk Premium (R²=17%, Della Corte et al. 2021), month-end rebalancing flows, EM FX stress composite. These are our unique edge.
8. **Gold-standard backtesting** — Dukascopy data, ALFRED vintages, online HMM, DSR ≥ 0.95, PBO < 0.50, 30% haircut on all metrics.

**Target:** EUR/USD only (single pair focus for v1)
**Strategies:** 3 concurrent (trend-following + mean-reversion + event-driven) + carry overlay
**Timeframes:** 4H (direction) + 1H (entry refinement via trained meta-labeling RF)
**Trades/year:** ~190-280 (vs 75 in v1) → validation in ~2 years
**Automation:** Semi-automatic (agents recommend, user approves)
**Capital:** Paper trading / demo account initially
**Execution:** OANDA v20 API (practice account)
**Estimated success probability:** ~40-50% (vs 35-45% in v2, 25-30% in v1)

---

## 2. Problem Statement

Retail forex traders face several challenges:
- Information overload: macro data, technical indicators, news, sentiment — too much for manual processing
- Emotional decision-making: fear and greed override analysis
- Inconsistent analysis: different conclusions from the same data on different days
- No systematic learning from past trades

A multi-agent system can address these by:
- Systematically processing all relevant data sources
- Providing structured, reproducible analysis (deterministic layer)
- Adding contextual interpretation without emotional bias (LLM layer)
- Learning from past trade outcomes (memory/reflection system)
- Requiring explicit user approval (human-in-the-loop)

---

## 3. Goals & Non-Goals

### Goals
- Build a data ingestion pipeline for EUR/USD covering price, macro, sentiment, and cross-asset data
- Implement a deterministic signal engine that produces reproducible, auditable signals
- Build LLM agents that interpret, debate, and contextualize signals
- Implement BM25-based memory so agents learn from past trades
- Generate actionable trade recommendations with entry, SL, TP, and position size
- Support paper trading via OANDA practice account
- Maintain full audit trail of every signal and agent reasoning

### Non-Goals (v1)
- Real money trading (only paper trading)
- Multi-pair trading (EUR/USD only)
- High-frequency or intraday scalping
- Fully autonomous execution (human approval required)
- Mobile app or web dashboard (CLI/notification only)
- Custom LLM fine-tuning
- Order book / Level 2 data analysis

---

## 4. Trading Strategy

### 4.1 Strategy Name
**"Multi-Strategy Regime-Aware Portfolio Trading" (APEX v2)**

### 4.2 Portfolio Architecture (The Barbell)

APEX v2 runs **3 concurrent strategies with independent risk budgets** plus 2 overlays. This is the single most evidence-backed improvement over v1 (Dalio's Holy Grail, Clenow 2019, Hurst/Ooi/Pedersen 2017).

| Strategy | Regime | Timeframe | Trades/Year | Risk/Trade | Correlation with A |
|----------|--------|-----------|-------------|------------|-------------------|
| **A: Trend-Following** | TRENDING | 4H direction + 1H entry | 100-120 | 1.0% | — |
| **B: Mean-Reversion** | RANGING | 1H with 4H filter | 50-80 | 1.0% | ~-0.05 (Barbell) |
| **C: Event-Driven** | ANY (post-event) | 5min-3h window | 30-50 | 1.5% | ~0.15 (low) |
| **Overlay: Carry** | ALL | Background | — | ±20% size adj | — |
| **Overlay: Sentiment** | ALL | Filter | — | Pass/fail gate | — |

**Expected portfolio Sharpe improvement:** +24% vs single strategy (at 0.3 avg correlation).

### 4.3 Core Thesis

EUR/USD is driven by forces at different timescales. **Each strategy targets a different force:**

| Force | Timescale | Strategy | Data Source |
|-------|-----------|----------|-------------|
| Monetary policy divergence (Fed vs ECB) | Weeks to months | A (direction) + C (events) | FRED, ECB, Finnhub, LLM CB analysis |
| Institutional positioning & flow | Days to weeks | Sentiment overlay | CFTC COT, Myfxbook, CME volume |
| Technical momentum & structure | Hours to days | A (entry) + B (full) | OANDA OHLCV, pandas-ta indicators |
| Cross-asset confirmation | Days to weeks | A + B (filter) | DXY, US 10Y, Gold, Bund spread |
| Macro surprises & CB communication | Minutes to hours | C (primary) | Finnhub calendar, LLM real-time parsing |
| Options-implied expectations | Days to weeks | All (filter) | CME EUR/USD options, EUVIX |

### 4.4 Strategy A: Trend-Following (v3 — simplified signals, Donchian primary)

**Regime:** TRENDING only | **Timeframe:** 4H direction + 1H entry (trained meta-labeling RF) | **Risk:** vol-targeted ~1%

**v3 Design Principle:** Only 4 conditions for entry. Everything else (carry, sentiment, event proximity, timing) affects POSITION SIZING, not the entry decision. This avoids the "12-condition trap" where P(all conditions correct) = 0.85^12 = 14.2%.

#### Entry — SELL EUR/USD (ALL 4 must be met):
1. **Regime = TRENDING** — ADX(14) > 25 AND DI(-) > DI(+) on 1D (deterministic, no training required)
2. **Donchian Channel breakout** — Price breaks below Donchian(20) low on 4H (structural breakout, 1 parameter, captures tails)
3. **Macro direction aligns** — macro_score < -0.2 (from rule-based composite, section 6.3)
4. **COT not contrarian** — net_spec_pct NOT in top 10% short (already too short = dangerous)

#### Meta-labeling on 1H (trained model determines WHETHER to take the trade):
- **Model:** Random Forest trained on triple-barrier labels (Lopez de Prado, AFML ch. 3)
- **Features:** 1H RSI, 1H BB position, 1H MACD histogram, time-of-day, VRP z-score, volume delta
- **Training:** On in-sample walk-forward window using triple-barrier method (SL at 2x ATR, TP at 4x ATR, time stop at 5 days)
- **Output:** P(profitable trade) — if > 0.5, take the trade; else, skip
- **SHAP analysis required:** After training, run SHAP to identify which features actually matter. Remove features with mean |SHAP| < 0.01 to reduce overfitting.
- **Note:** MACD becomes a FEATURE here, not the primary signal. It contributes to meta-labeling but doesn't gate entry.

#### Entry — BUY EUR/USD (mirror logic):
Same structure: ADX > 25 AND DI(+) > DI(-), price breaks above Donchian(20) high, macro_score > 0.2, COT not extreme long.

#### Why Donchian replaces MACD as primary signal:
| Criterion | MACD(12,26,9) | Donchian(20) |
|---|---|---|
| Parameters | 3 (more overfitting risk) | 1 (robust) |
| Type | Lagging (based on EMAs) | Structural (breakout of actual range) |
| Tail capture | Misses the start (signal arrives late) | Captures from the break |
| Track record | 606K trades: "lagging, limited standalone" | Turtle Traders: $175M+; Hurst/Ooi/Pedersen: 100 years |
| False positives in trending | Moderate (whipsaws) | Low (clean breakout) |

#### Execution timing preference:
- **Short EUR:** Prefer European morning (07:00-12:00 GMT) — aligns with documented EUR depreciation during local hours (Breedon & Ranaldo 2013)
- **Long EUR:** Prefer post-London fix (16:00-17:00 GMT) — aligns with documented USD post-fix depreciation (Krohn et al. 2024)
- **Both:** Prefer London-NY overlap (12:00-16:00 GMT) for tightest spreads (0.1-0.3 pips)
- **Avoid:** Asian session (23:00-07:00 GMT) unless signal is extremely strong

#### Exit Rules:
- **Stop Loss:** 2x ATR(14) on 1D from entry
- **Take Profit:** 4x ATR(14) on 1D from entry — minimum 1:2 R:R
- **Time stop:** Close if no significant move after 5 trading days
- **Trailing stop:** After 2x ATR profit, trail at 1x ATR

### 4.5 Strategy B: Mean-Reversion (NEW — independent risk budget)

**Regime:** RANGING only | **Timeframe:** 1H with 4H filter | **Risk:** 1% per trade

#### Entry conditions:
1. **Regime = RANGING** (HMM state = low-volatility AND ADX(14) < 20)
2. **1H Bollinger Band touch** — Price at lower band (BUY) or upper band (SELL) on 1H
3. **1H RSI extreme** — RSI(14) < 30 (BUY) or RSI(14) > 70 (SELL)
4. **4H macro direction filter** — Trade ONLY in direction of 4H macro bias (don't fade the macro trend)
5. **1H Stochastic confirmation** — Stochastic(14,3,3) in oversold/overbought zone

#### Exit Rules:
- **Stop Loss:** 1x ATR(14) on 4H from entry (tighter than Strategy A)
- **Take Profit:** Bollinger middle band (BB20 middle) — minimum 1:1.5 R:R
- **Time stop:** Close after 2 trading days if no move
- **Regime change stop:** Close immediately if regime transitions to TRENDING or VOLATILE

### 4.6 Strategy C: Event-Driven (NEW)

**Regime:** ANY (post-event) | **Timeframe:** 5min-3h window | **Risk:** 1.5% per trade

This strategy exploits the highest signal-to-noise period documented in forex: the minutes and hours following major macro releases (Andersen et al. 2003, AER; Conrad & Lamla 2010).

#### Trigger conditions:
1. **High-impact event releases data** (FOMC, NFP, ECB rate decision, CPI, PMI)
2. **Standardized surprise > 1 SD:** `surprise = (actual - forecast) / historical_std_of_surprises`
   - Below 1 SD: no trade (Yamada & Ito 2022 show small surprises REVERSE, not persist)
3. **Wait 5 minutes** after release (noise filter — initial knee-jerk is unreliable)
4. **LLM real-time analysis** (for central bank events): Parse press conference/statement, classify hawkish/dovish, identify key themes

#### Direction logic:
- **Positive USD surprise (NFP > forecast, CPI > forecast):** SELL EUR/USD
- **Negative USD surprise:** BUY EUR/USD
- **ECB hawkish surprise (LLM classification):** BUY EUR/USD
- **ECB dovish surprise:** SELL EUR/USD
- **Asymmetry rule:** Bad news has greater impact than good news (Andersen et al. 2003). Position size +20% for negative surprises.

#### Exit Rules:
- **Stop Loss:** 1.5x ATR(14) on 1H from entry
- **Take Profit:** 3x ATR(14) on 1H from entry OR close at end of trading session (same day)
- **Time stop:** Close after 3 hours if no clear continuation
- **Regime override:** If HMM transitions to VOLATILE during hold, tighten stop to 1x ATR

#### Event priority (by documented EUR/USD impact):
| Priority | Event | Typical Impact | Optimal Window |
|---|---|---|---|
| 1 | FOMC Rate Decision | 50-200 pips | 5 min - 2 hours |
| 2 | Non-Farm Payrolls | 50-150 pips | 5 min - 3 hours |
| 3 | ECB Rate Decision + Press Conference | 50-150 pips | 5 min - 2 hours |
| 4 | US CPI | 30-100 pips | 5 min - 1 hour |
| 5 | US Retail Sales, PMI, GDP | 20-60 pips | 5 min - 30 min |

### 4.7 Event Handling (REVISED — was "avoid", now "target")

| Period | v1 (wrong) | v2 (evidence-based) |
|---|---|---|
| 4h before event | No trading | **Normal trading** (pre-event vol is lower than average) |
| 30 min before event | No trading | **Close or reduce any Strategy A/B positions** |
| 0-5 min after event | No trading | **Observe only** (noise too high) |
| 5 min - 3h after event | Normal schedule (usually misses window) | **Strategy C activates** if \|surprise\| > 1 SD |
| 3h+ after event | Normal schedule | Resume Strategy A/B normal schedule |

**Evidence:** Pre-event volatility is typically LOWER than normal (market waits). EUR/USD median spreads during US CPI releases were 17% LOWER than at other times. The 4-hour blackout in v1 cost us the highest signal-to-noise periods. (Andersen et al. 2003; Yamada & Ito 2022)

### 4.8 Carry Conviction Overlay

Not a standalone strategy. Modulates position sizing based on interest rate differential:

```python
def carry_adjustment(direction: str, fed_rate: float, ecb_rate: float) -> float:
    """Returns position size multiplier: 0.8 to 1.2"""
    carry_favors_usd = fed_rate > ecb_rate
    if direction == "SELL" and carry_favors_usd:
        return 1.20  # Carry aligns with direction → boost
    elif direction == "BUY" and not carry_favors_usd:
        return 1.20
    elif direction == "SELL" and not carry_favors_usd:
        return 0.80  # Carry opposes direction → reduce
    elif direction == "BUY" and carry_favors_usd:
        return 0.80
    return 1.0
```

**Evidence:** Burnside et al. (NBER) — carry trade Sharpe ~0.91 diversified. Using it as a conviction overlay (not standalone) avoids single-pair crash risk.

### 4.9 Academic Validation

| Strategy Component | Evidence | Source |
|---|---|---|
| **Portfolio diversification** | 15 uncorrelated streams reduce vol 80% | Dalio's Holy Grail; Clenow 2019 |
| **Barbell (trend + mean-reversion)** | Combined Sharpe 0.91, correlation -0.05 | Moskowitz/Ooi/Pedersen 2012; Price Action Lab |
| **Meta-labeling (4H→1H)** | +15-30% Sharpe improvement | Lopez de Prado 2018 |
| **Post-event trading** | Macro surprises cause conditional mean jumps in FX | Andersen et al. 2003 (AER) |
| **ECB communication moves EUR/USD** | Significant within 30 min | Conrad & Lamla 2010 (JMCB) |
| **London fix reversal pattern** | +1.9 bps/day, t-stat 5.5, 21 years, 9 currencies | Krohn et al. 2024 (JoF) |
| **EUR depreciates in local hours** | Statistically significant across currencies | Breedon & Ranaldo 2013 (JMCB) |
| **LLM CB communication analysis** | 2.5% model improvement; 80%+ hawkish/dovish accuracy | Fortes & Le Guenedal 2021; BIS WP 1215 |
| **Volatility targeting improves Sharpe** | Reduces left-tail risk, introduces momentum overlay | Man Group Research; FAJ 2020 |
| **Carry trade anomaly** | Sharpe ~0.91 diversified | Burnside et al. 2008 (NBER) |
| MACD+RSI combined win rate | 55-73% (78-86% is overfitted) | Chio 2022 (arXiv:2206.12282) |
| HMM regime detection on EUR/USD | Two-state validated, reduces drawdown ~50% | Engel & Hamilton 1990; Chan 2012 |
| COT predictive at extremes | Statistically significant | Bessembinder & Chan 1992 |
| Technical rules declining but non-zero | 21,000+ rules, 30 currencies, 45 years | Hsu, Taylor & Wang 2016 |
| Fundamentals useless at <1 week | Meese-Rogoff puzzle (40+ years robust) | Meese & Rogoff 1983 |
| Bad news > good news impact in FX | Asymmetric response documented | Andersen et al. 2003 (AER) |
| IV term structure predicts FX returns | Steep slope → negative returns | Della Corte et al. 2021 (JFE) |
| **v3 additions** | | |
| **Donchian breakout (trend-following)** | 100+ years of evidence across all asset classes | Hurst/Ooi/Pedersen 2017 (AQR); Turtle Traders |
| **Variance Risk Premium** | R² up to 17% for EUR/USD returns | Della Corte et al. 2021 (JFE); Ornelas (BCB WP 454) |
| **CPPI graduated drawdown** | Used by ~70% of European structured products | Black & Perold 1992 |
| **Online HMM (no look-ahead)** | Incremental learning, avoids batch bias | Cappe 2009 (JRSS-B) |
| **FOMC-RoBERTa local classifier** | Purpose-trained for CB statements, no dovish bias | gtfintechlab (Hugging Face) |
| **Tone delta > absolute level** | Unexpected changes move FX more than levels | Hansen & McMahon 2016 (JIE) |
| **Multiple testing correction** | >50% of published strategies fail OOS | Harvey, Liu & Zhu 2016 (RFS) |
| **Month-end rebalancing flows** | Documented structural flow patterns | BNY iFlow; macro HF practitioner consensus |
| **Google Trends volatility** | Search volume predicts financial market moves | Preis, Moat & Stanley 2013 (Sci. Rep.) |

### 4.10 What the Strategy Does NOT Do

- Does not use PPP (works at 3-5 year horizons — irrelevant for swing)
- Does not use DXY as a "leading" indicator (tautological — EUR is 57.6% of DXY)
- Does not rely on tick volume (unreliable, broker-dependent)
- Does not use single indicators in isolation (proven to be below 50% win rate)
- Does not trade during the 0-5 min knee-jerk reaction after events (noise too high)
- Does not trade during Asian session unless signal is very strong (wide spreads, low liquidity)
- Does not use triangular arbitrage (impossible at retail latency)
- Does not use stat arb between pairs (catastrophic tail risk — SNB 2015)

---

## 5. System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        DATA INGESTION LAYER                        │
│                                                                     │
│  Scheduled Jobs (APScheduler):                                      │
│  ├─ Every 1H: OANDA candles (EUR_USD H4 + H1) + tech indicators    │
│  ├─ Every 1D: OANDA candles (1D), DXY, XAU_USD, cross-assets       │
│  ├─ Every 1D: FRED macro (rates, yields), ECB macro                 │
│  ├─ Every 1H: Finnhub economic calendar (event monitor)             │
│  ├─ Every 6H: Finnhub/FinBERT news                                 │
│  ├─ Every Friday 16:00 ET: CFTC COT report                         │
│  └─ Every 6H: Myfxbook retail sentiment                            │
│                                                                     │
│  Event Monitor (continuous, every 1 min):                           │
│  └─ Check if high-impact event released → trigger Strategy C        │
│                                                                     │
│  All data → PostgreSQL (normalized, timestamped, sourced)           │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                v
┌─────────────────────────────────────────────────────────────────────┐
│                     DETERMINISTIC SIGNAL ENGINE                     │
│                                                                     │
│  1. Regime Detector (HMM + ADX + ATR ratio + BB width)              │
│     Output: TRENDING | RANGING | VOLATILE + confidence              │
│                                                                     │
│  2. Technical Signal Calculator (pandas-ta)                         │
│     Output: RSI, MACD, EMA, BB, ATR — exact numbers                │
│                                                                     │
│  3. Macro Score Calculator (rule-based)                             │
│     Output: rate_diff, rate_direction, last NFP/CPI surprise        │
│                                                                     │
│  4. Cross-Asset Score (rule-based)                                  │
│     Output: DXY trend, yield_spread direction, gold trend           │
│                                                                     │
│  5. COT/Sentiment Score (rule-based)                                │
│     Output: net_spec percentile, retail ratio, contrarian flag      │
│                                                                     │
│  6. Composite Signal Generator                                      │
│     Input: all scores above                                         │
│     Output: SIGNAL (BUY/SELL/NEUTRAL), strength (0-1),              │
│             entry, SL, TP, position_size                            │
│     → 100% deterministic, same input = same output                  │
│                                                                     │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                v
┌─────────────────────────────────────────────────────────────────────┐
│                    LLM INTERPRETATION LAYER (LangGraph)             │
│                                                                     │
│  Receives: deterministic signal + all raw data + past memories      │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │ ANALYSTS (parallel, using exact data from deterministic layer)│   │
│  │                                                              │   │
│  │ ├─ News Interpreter                                          │   │
│  │ │   "ECB held rates. Last 3 times this happened in similar   │   │
│  │ │    conditions, EUR/USD fell 80 pips avg in 3 days."        │   │
│  │ │                                                            │   │
│  │ ├─ Macro Contextualizer                                      │   │
│  │ │   "Rate diff is +1.25% favoring USD. But CPI trend is     │   │
│  │ │    decelerating, suggesting Fed may pivot in 2 meetings."  │   │
│  │ │                                                            │   │
│  │ └─ Cross-Asset Narrator                                      │   │
│  │     "Gold +2% this week (risk-off). DXY at 104.5, testing   │   │
│  │      resistance at 105. Bund-Treasury spread narrowing."     │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                │                                    │
│                                v                                    │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │ CB CLASSIFIER (v3: replaces debate)                          │   │
│  │                                                              │   │
│  │ FOMC-RoBERTa (local): hawkish/dovish/neutral per-sentence   │   │
│  │ Fin-E5 + FAISS (local): historical event similarity         │   │
│  │ FinBERT (local): news headline sentiment                     │   │
│  │ Self-consistency (API, 3 parallel runs): agreement check     │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                │                                    │
│                                v                                    │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │ CONFIDENCE MODULATOR (v3: data-driven, ±15%)                 │   │
│  │                                                              │   │
│  │ Deterministic signal: SELL @ 0.72                            │   │
│  │ CB classification: hawkish (aligns) → +10%                   │   │
│  │ News sentiment: neutral → 0%                                 │   │
│  │ Adjusted: 0.72 * 1.10 = 0.79                                │   │
│  │                                                              │   │
│  │ LLM can NEVER invert the signal direction.                   │   │
│  │ LLM can reduce confidence to below threshold (0.50) → SKIP  │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                │                                    │
│                                v                                    │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │ RISK MANAGER                                                 │   │
│  │                                                              │   │
│  │ Checklist (deterministic):                                   │   │
│  │ □ Risk per trade ≤ 2% of capital                             │   │
│  │ □ No high-impact event in next 4 hours                       │   │
│  │ □ Weekly drawdown < 5%                                       │   │
│  │ □ No open position in same direction                         │   │
│  │ □ Confidence ≥ 0.50                                          │   │
│  │                                                              │   │
│  │ → APPROVED / REJECTED (with reason)                          │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                     │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                v
┌─────────────────────────────────────────────────────────────────────┐
│                      USER NOTIFICATION                              │
│                                                                     │
│  Signal card with: direction, entry, SL, TP, confidence,            │
│  agent reasoning summary, risk check results                        │
│                                                                     │
│  User: APPROVE → Execute via OANDA API                              │
│  User: REJECT → Log rejection reason                                │
│  User: MODIFY → Adjust parameters, then execute                     │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                v
┌─────────────────────────────────────────────────────────────────────┐
│                  POST-TRADE: MEMORY & REFLECTION                    │
│                                                                     │
│  When trade closes (SL, TP, time stop, or manual):                  │
│  1. Calculate P&L in pips and $                                     │
│  2. Reflection Agent analyzes:                                      │
│     - Was the regime detection correct?                             │
│     - Which analyst was most/least accurate?                        │
│     - What signals were missed?                                     │
│     - What should change in similar situations?                     │
│  3. Store (situation, reflection) in BM25 memories                  │
│  4. Update analyst trust weights (±10% per trade)                   │
│                                                                     │
│  5 separate BM25 memories:                                          │
│     technical_memory, macro_memory, sentiment_memory,               │
│     trader_memory, risk_memory                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 6. Deterministic Layer (Signal Engine)

### 6.1 Regime Detector (v3 — ADX+DI+BB Width primary, Online HMM secondary)

**v3 change:** ADX-based regime detection is now PRIMARY (deterministic, no training, no look-ahead bias). HMM moves to secondary confirmation role. This addresses: (a) HMM's unquantified false positive rate, (b) look-ahead bias in batch HMM training, (c) 1-5 day lag in transition detection.

**Primary method:** ADX(14) + DI+/DI- + BB Width percentile (all deterministic):

```python
def detect_regime(adx_14: float, di_plus: float, di_minus: float,
                  bb_width_percentile: float) -> tuple[str, float]:
    """
    Deterministic regime detection — no training, no look-ahead bias.

    Returns: (regime, confidence)
    """
    if adx_14 > 25:
        if bb_width_percentile > 70:
            return ("VOLATILE", 0.80)   # strong trend + expanding vol = dangerous
        else:
            return ("TRENDING", 0.85)   # strong trend + normal vol = tradeable
    elif adx_14 < 20:
        if bb_width_percentile < 30:
            return ("RANGING", 0.80)    # weak trend + narrow vol = mean-reversion
        else:
            return ("UNCERTAIN", 0.50)  # weak trend + normal vol = no edge
    else:
        return ("UNCERTAIN", 0.40)      # ADX 20-25 = transition zone
```

**Secondary confirmation:** Online HMM (Cappe 2009 online EM algorithm):
```
Input: daily log-returns, updated incrementally (NO batch retraining)
Model: Online GaussianHMM(n_components=2) — sees only past data at each step
Output: current_state (0 = calm, 1 = turbulent) + state_probability
```

- If ADX says TRENDING and HMM agrees → full position
- If ADX says TRENDING but HMM disagrees → reduce position size 30%
- HMM NEVER blocks a trade by itself — only modulates position sizing

**Volatility override (unchanged):** ATR(14) current / ATR(14) 20-period average
- Ratio > 1.5 → VOLATILE → Strategy A/B no new trades; Strategy C may activate

**Academic basis:**
- ADX: Welles Wilder (1978). Standard, widely validated.
- Online HMM: Cappe (2009, JRSS-B). Eliminates look-ahead bias from batch training.
- BB Width for volatility regime: Bollinger (2001). Percentile relative to 252-day history.

### 6.2 Technical Signal Calculator

All indicators calculated with `pandas-ta` or `ta-lib` (deterministic, exact):

| Indicator | Parameters | Timeframe | Use |
|---|---|---|---|
| **Donchian Channel** | **20** | **4H** | **Primary entry signal (breakout above/below channel)** |
| EMA | 50, 200 | 1D | Trend direction (EMA50 > EMA200 = bullish) |
| MACD | 12, 26, 9 | 1H | **Meta-labeling feature** (no longer primary signal) |
| RSI | 14 | 4H + 1H | Momentum filter (4H) + meta-labeling feature (1H) |
| Bollinger Bands | 20, 2 | 4H + 1H | Mean reversion (Strategy B) + BB Width for regime detection |
| ATR | 14 | 1D + 4H | Stop-loss/take-profit + volatility estimation |
| ADX + DI+/DI- | 14 | 1D | **Primary regime detector** (replaces HMM as primary) |
| Stochastic | 14, 3, 3 | 1H | Overbought/oversold in RANGING (Strategy B) |

**v3 change:** MACD moved from primary 4H signal to 1H meta-labeling feature. Donchian Channel is now the primary entry trigger (fewer parameters, structural breakout, 100+ years of trend-following evidence).

### 6.3 Macro Score Calculator

```python
def calculate_macro_score() -> float:
    """Returns -1.0 (strong USD) to +1.0 (strong EUR)"""
    score = 0.0

    # Rate differential (weight: 40%)
    rate_diff = ecb_deposit_rate - fed_funds_rate
    if rate_diff > 0.5: score += 0.4
    elif rate_diff > 0: score += 0.2
    elif rate_diff > -0.5: score -= 0.2
    else: score -= 0.4

    # NFP surprise (weight: 20%)
    nfp_surprise = last_nfp_actual - last_nfp_forecast
    if nfp_surprise > 50_000: score -= 0.2  # Strong USD
    elif nfp_surprise < -50_000: score += 0.2  # Weak USD

    # CPI trend (weight: 20%)
    cpi_direction = us_cpi[-1] - us_cpi[-3]  # 3-month trend
    if cpi_direction > 0.3: score -= 0.2  # Rising → Fed hawkish → USD
    elif cpi_direction < -0.3: score += 0.2  # Falling → Fed dovish → EUR

    # ECB/Fed forward guidance (weight: 20%)
    # Based on last rate decision + statement tone
    score += forward_guidance_score  # -0.2 to +0.2

    return max(-1.0, min(1.0, score))
```

### 6.4 Cross-Asset Score

```python
def calculate_cross_asset_score() -> float:
    """Returns -1.0 (bearish EUR) to +1.0 (bullish EUR)"""
    score = 0.0

    # Yield spread: US 10Y - Bund 10Y (weight: 40%)
    spread_change_5d = yield_spread[-1] - yield_spread[-5]
    if spread_change_5d > 0.1: score -= 0.4  # Widening → USD
    elif spread_change_5d < -0.1: score += 0.4  # Narrowing → EUR

    # Gold trend (weight: 30%)
    gold_ema20 = gold_prices.ewm(span=20).mean().iloc[-1]
    if gold_prices.iloc[-1] > gold_ema20: score += 0.3  # Risk-off / weak USD
    else: score -= 0.3

    # DXY momentum (weight: 30%) — used as confirmation only
    dxy_rsi = calculate_rsi(dxy_prices, 14)
    if dxy_rsi > 70: score += 0.3  # DXY overbought → may reverse → EUR bullish
    elif dxy_rsi < 30: score -= 0.3  # DXY oversold → may reverse → EUR bearish
    # Note: DXY is tautological (EUR=57.6%), so only use RSI extremes

    return max(-1.0, min(1.0, score))
```

### 6.5 Composite Signal Generator

```python
def generate_signal(
    regime: str,
    technical_data: dict,
    macro_score: float,
    cross_asset_score: float,
    cot_data: dict,
    sentiment_data: dict,
) -> Signal:
    if regime == "VOLATILE":
        return Signal(direction="NEUTRAL", strength=0.0, reason="Volatile regime — no trade")

    if regime == "TRENDING":
        return _trending_signal(technical_data, macro_score, cross_asset_score, cot_data)
    else:  # RANGING
        return _ranging_signal(technical_data, macro_score, cross_asset_score, cot_data)


def _trending_signal(tech, macro, cross, cot) -> Signal:
    """
    v3: 4 conditions only. Donchian breakout is primary.
    Complexity moves to position sizing, not entry filtering.
    """
    # === CONDITION 1: Regime (already checked in caller) ===
    # ADX > 25 AND DI direction confirmed

    # === CONDITION 2: Donchian Channel breakout (PRIMARY) ===
    donchian_high = tech["donchian_20_high_4h"]
    donchian_low = tech["donchian_20_low_4h"]
    price = tech["current_price"]

    if price > donchian_high:
        direction = "BUY"
    elif price < donchian_low:
        direction = "SELL"
    else:
        return Signal(direction="NEUTRAL", strength=0.0, reason="No Donchian breakout")

    # === CONDITION 3: Macro direction alignment ===
    if direction == "BUY" and macro < -0.2:
        return Signal(direction="NEUTRAL", strength=0.0, reason="Macro opposes BUY")
    if direction == "SELL" and macro > 0.2:
        return Signal(direction="NEUTRAL", strength=0.0, reason="Macro opposes SELL")

    # === CONDITION 4: COT not contrarian ===
    net_spec_pct = cot["net_spec_percentile_52w"]
    if direction == "BUY" and net_spec_pct > 90:
        return Signal(direction="NEUTRAL", strength=0.0, reason="COT extreme long, contrarian risk")
    if direction == "SELL" and net_spec_pct < 10:
        return Signal(direction="NEUTRAL", strength=0.0, reason="COT extreme short, contrarian risk")

    # === STRENGTH: composite of alignment factors ===
    strength = 0.50  # base for passing all 4 conditions
    strength += min(0.20, abs(macro) * 0.30)   # macro alignment bonus
    strength += 0.10 if abs(cross) > 0.3 else 0.0  # cross-asset alignment bonus
    strength += 0.10 if (direction == "SELL" and net_spec_pct > 60) or \
                        (direction == "BUY" and net_spec_pct < 40) else 0.0  # COT alignment
    strength = min(1.0, strength)

    # === META-LABELING: 1H RF decides whether to take the trade ===
    # This runs AFTER the 4 conditions pass, not as a condition itself.
    # See section 4.4 for meta-labeling details.
    # If RF says P(profit) < 0.5 → return NEUTRAL
    # This is implemented in the pipeline, not in this function.

    # === Calculate execution parameters ===
    atr = tech["atr14_1d"]
    entry = price
    if direction == "BUY":
        sl = entry - (2 * atr)
        tp = entry + (4 * atr)
    else:
        sl = entry + (2 * atr)
        tp = entry - (4 * atr)

    return Signal(
        direction=direction,
        strength=strength,
        entry=entry,
        stop_loss=sl,
        take_profit=tp,
        atr=atr,
        regime="TRENDING",
    )
```

---

## 7. LLM Layer (v3 — Classification-First, No Debate)

### 7.1 Design Principle (v3 — LLM as Structured Data Source)

**v1:** LLM interprets and modulates via debate. **v2:** LLM is also a data source, still debates. **v3:** LLM is PRIMARILY a structured data source. Debate is REMOVED for v1 (no evidence it helps trading, costs 4-6 calls/cycle, StockBench 2025 shows LLM agents don't outperform buy-and-hold).

**v3 LLM Architecture — 3 Tiers:**

| Tier | Model | Latency | Cost | Use |
|---|---|---|---|---|
| **Tier 1: Local** | FOMC-RoBERTa (`gtfintechlab/FOMC-RoBERTa`) | 10-30ms | FREE | CB statement classification (hawkish/dovish/neutral) |
| **Tier 1: Local** | FinBERT (`ProsusAI/finbert`) | ~100ms | FREE | News headline sentiment |
| **Tier 1: Local** | Fin-E5 embeddings + FAISS | 5-50ms | FREE | Historical event similarity search |
| **Tier 2: API** | Claude Haiku 4.5 / GPT-4.1-mini | 1-3s | ~$0.001 | Press conference summarization, topic extraction |
| **Tier 3: API** | Claude Sonnet 4.6 / GPT-4.1 | 3-10s | ~$0.01 | Complex context analysis (only Strategy C high-impact events) |

**Key insight: Track DELTAS, not absolutes.** What moves markets is not "ECB is hawkish" but "ECB became MORE hawkish than last meeting" (Hansen & McMahon 2016).

| LLM Responsibility | Role | Model Tier | Feeds Into |
|---|---|---|---|
| **CB statement classification** (per-sentence, confidence-weighted) | **DATA SOURCE** | Tier 1 (FOMC-RoBERTa) | Strategy C signal engine |
| **Tone delta computation** (current vs previous meeting) | **DATA SOURCE** | Tier 1 + code | Macro score calculator |
| **Historical event similarity** (has this happened before?) | **DATA SOURCE** | Tier 1 (Fin-E5/FAISS) | Strategy C context |
| **Press conference summarization** + topic extraction | **DATA SOURCE** | Tier 2 (Haiku) | Strategy C signal engine |
| News headline sentiment scoring | **DATA SOURCE** | Tier 1 (FinBERT) | Sentiment filter |
| **Self-consistency classification** (3 runs, check agreement) | **VALIDATION** | Tier 2 | Confidence modulation |
| Generate narrative for user notification | Output | Tier 2 | User notification |
| Reflect post-trade | Learning | Tier 2 | BM25 memory |

**Critical implementation detail — Self-Consistency replaces Debate:**
```python
def self_consistent_classification(text: str, model: str, n_runs: int = 3) -> dict:
    """Run classification N times with temperature > 0, check agreement.
    If < 60% agree → low confidence → don't use as signal.
    Faster (parallel) + cheaper (3 small calls vs 6 large) + more reliable (statistical)."""
    results = [classify_with_llm(text, model, temperature=0.3) for _ in range(n_runs)]
    labels = [r["label"] for r in results]
    most_common = max(set(labels), key=labels.count)
    agreement = labels.count(most_common) / len(labels)
    return {"label": most_common, "agreement": agreement,
            "confidence": agreement if agreement >= 0.6 else 0.0}
```

**Dovish bias mitigation (Mantion et al. 2024):** Use FOMC-RoBERTa (purpose-trained, no known bias) as primary classifier. When using general LLMs (Tier 2/3), apply self-consistency and compare against FOMC-RoBERTa baseline.

### 7.2 LLM Agent Architecture (v3 — Simplified)

**v3 removes the debate pattern.** Instead of 7 agents (3 analysts + bull + bear + judge + reflection), v3 uses:

| Agent | Model | When | Purpose |
|---|---|---|---|
| **CB Classifier** | FOMC-RoBERTa (local) | Every CB event | Classify statements hawkish/dovish/neutral per-sentence |
| **News Scorer** | FinBERT (local) | Every 6H | Score news headlines for sentiment |
| **Similarity Finder** | Fin-E5 + FAISS (local) | Every Strategy C event | Find top-5 similar historical events |
| **Summarizer** | Haiku 4.5 / GPT-4.1-mini (API) | Strategy C CB events | Summarize press conferences, extract themes |
| **Context Narrator** | Haiku 4.5 / GPT-4.1-mini (API) | Every scheduled cycle | Generate human-readable context (for user notification) |
| **Reflection Agent** | Haiku 4.5 / GPT-4.1-mini (API) | After trade closes | Analyze what worked/failed, write to BM25 memory |

**Cost comparison:**
- v2 (debate): ~6-8 LLM API calls per cycle × ~$0.005-0.05/call = $0.03-0.40/cycle
- v3 (classification): ~1-2 LLM API calls per cycle (Tier 1 is free) = $0.001-0.01/cycle
- **~90% cost reduction**

### 7.3 FOMC-RoBERTa — Primary CB Classifier

```python
from transformers import pipeline

classifier = pipeline("text-classification", model="gtfintechlab/FOMC-RoBERTa")

def classify_cb_statement(text: str) -> dict:
    """Per-sentence classification with confidence-weighted aggregation."""
    sentences = split_into_sentences(text)
    results = []
    for sentence in sentences:
        result = classifier(sentence)
        results.append({"text": sentence, "label": result[0]["label"], "score": result[0]["score"]})

    hawk_score = sum(r["score"] for r in results if r["label"] == "hawkish")
    dove_score = sum(r["score"] for r in results if r["label"] == "dovish")
    total = hawk_score + dove_score + 0.001

    net_score = (hawk_score - dove_score) / total  # -1 (dovish) to +1 (hawkish)
    return {"label": "hawkish" if net_score > 0.1 else "dovish" if net_score < -0.1 else "neutral",
            "score": net_score, "sentence_details": results}

def compute_tone_delta(current_score: float, previous_score: float) -> float:
    """What matters is the CHANGE, not the level (Hansen & McMahon 2016)."""
    return current_score - previous_score
```

### 7.4 Confidence Modulation (v3 — LLM as data, not judge)

```python
def modulate_confidence(
    deterministic_signal: Signal,
    cb_classification: dict | None,  # from FOMC-RoBERTa
    news_sentiment: float,            # from FinBERT aggregate
    self_consistency: dict | None,    # from self-consistency classification
) -> float:
    """
    v3: LLM adjusts confidence via structured data, not debate.
    Maximum adjustment: ±15% (reduced from ±20%).
    LLM can NEVER invert direction.
    """
    base = deterministic_signal.strength

    # CB classification alignment (±10%)
    cb_adj = 0.0
    if cb_classification and cb_classification["confidence"] > 0.6:
        if _cb_aligns_with_signal(cb_classification, deterministic_signal):
            cb_adj = 0.10 * cb_classification["confidence"]
        else:
            cb_adj = -0.10 * cb_classification["confidence"]

    # News sentiment alignment (±5%)
    news_adj = 0.0
    if abs(news_sentiment) > 0.3:
        if _sentiment_aligns(news_sentiment, deterministic_signal):
            news_adj = 0.05
        else:
            news_adj = -0.05

    adjusted = base * (1.0 + cb_adj + news_adj)
    return max(0.0, min(1.0, adjusted))
```

**Rule unchanged:** If adjusted confidence < 0.50, signal becomes SKIP.

---

## 8. Memory & Reflection System

### 8.1 Architecture

Based on TradingAgents' proven BM25 approach (31k+ GitHub stars, tested on equities).

**5 separate BM25 memory stores:**
- `technical_memory` — lessons about technical signals
- `macro_memory` — lessons about macro events
- `sentiment_memory` — lessons about positioning/sentiment
- `trader_memory` — lessons about trade execution timing
- `risk_memory` — lessons about risk management decisions

**Storage:** JSON files with BM25 index rebuilt on load. Path: `data/memory/`

### 8.2 Memory Format

Each memory entry is a tuple:

```json
{
  "situation": "2026-02-15: EUR/USD SELL signal. Regime: TRENDING. RSI(14)=38, MACD bearish cross. Rate diff +1.25% (USD). COT net spec at 25th percentile. DXY at 104.5 testing resistance...",
  "reflection": "Trade was profitable (+120 pips). The MACD bearish cross combined with expanding yield spread was the strongest signal. However, entry was late — price had already moved 40 pips from the ideal level. Next time in similar conditions, use a limit order at the 4H EMA20 retest instead of market entry.",
  "timestamp": "2026-02-20T14:00:00Z",
  "outcome_pips": 120.0
}
```

### 8.3 Retrieval

Before each analysis cycle:
1. Build current situation string from all current data
2. Query each memory store with k=2 (top 2 similar situations)
3. Filter by similarity score > 0.3 (discard irrelevant memories)
4. Inject relevant memories into each agent's prompt

### 8.4 Reflection Trigger

Reflection runs when a trade closes (any reason: SL, TP, time stop, manual):

```python
REFLECTION_PROMPT = """
Trade closed: {direction} EUR/USD
Entry: {entry} | Exit: {exit} | P&L: {pnl_pips} pips
Held for: {days} days

Data at entry:
- Regime: {regime} (confidence: {regime_confidence})
- Technical: RSI={rsi}, MACD={macd_state}, EMA trend={ema_trend}
- Macro score: {macro_score} (rate diff: {rate_diff})
- Cross-asset: {cross_asset_score}
- COT: net spec percentile {cot_pct}
- LLM confidence modulation: {confidence_adj}

Questions:
1. Was the regime detection correct?
2. Which data source was most predictive?
3. Which data source was misleading?
4. What should be done differently in a similar situation?
5. Condense into one actionable lesson (under 150 words).
"""
```

### 8.5 Trust Weight Update

After reflection, update analyst trust weights:

```python
INITIAL_WEIGHTS = {
    "technical": 0.25,
    "macro": 0.35,
    "cross_asset": 0.20,
    "sentiment": 0.20,
}

def update_weights(weights: dict, reflection_result: dict) -> dict:
    """Adjust ±10% per trade based on which source was most/least accurate."""
    best = reflection_result["most_predictive_source"]
    worst = reflection_result["least_predictive_source"]

    weights[best] *= 1.10
    weights[worst] *= 0.90

    # Normalize to sum to 1.0
    total = sum(weights.values())
    return {k: v / total for k, v in weights.items()}
```

---

## 9. Data Sources & APIs

### 9.1 Complete Data Source Map

| Data | Source | API | Frequency | Free Tier | Backup |
|------|--------|-----|-----------|-----------|--------|
| EUR/USD OHLCV (4H, 1D) | OANDA | REST v20 | Every 4H / 1D | Yes (practice account) | Massive.com ($49/mo) |
| EUR/USD historical (backtest) | OANDA | REST v20 (InstrumentsCandlesFactory) | One-time bulk | Yes | Massive.com flat files |
| XAU/USD OHLCV (1D) | OANDA | REST v20 | Daily | Yes | — |
| DXY (trade-weighted dollar) | FRED | REST | Daily | Yes (120 req/min) | — |
| Fed Funds Rate | FRED | REST (`DFF`) | Daily | Yes | — |
| US 10Y Treasury Yield | FRED | REST (`DGS10`) | Daily | Yes | — |
| US 2Y Treasury Yield | FRED | REST (`DGS2`) | Daily | Yes | — |
| US CPI | FRED | REST (`CPIAUCSL`) | Monthly | Yes | — |
| US Non-Farm Payrolls | FRED | REST (`PAYEMS`) | Monthly | Yes | — |
| US GDP Growth | FRED | REST (`A191RL1Q225SBEA`) | Quarterly | Yes | — |
| US ISM Manufacturing PMI | FRED | REST (`NAPM`) | Monthly | Yes | — |
| ECB Deposit Rate | ECB SDW | REST (`FM.D.U2.EUR.4F.KR.DFR.LEV`) | Daily | Yes (no auth) | — |
| Eurozone HICP (inflation) | ECB SDW | REST (`ICP.M.U2.N.000000.4.ANR`) | Monthly | Yes | — |
| Euro Area 10Y Yield (AAA) | ECB SDW | REST (`YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y`) | Daily | Yes | — |
| Euro Area Unemployment | ECB SDW | REST (`LFSI.M.I9.S.UNEHRT.TOTAL0.15_74.T`) | Monthly | Yes | — |
| EUR/USD ref rate (official) | ECB SDW | REST (`EXR.D.USD.EUR.SP00.A`) | Daily | Yes | — |
| Economic Calendar | Finnhub | REST | Daily | Yes (60 req/min) | — |
| Forex News | Finnhub | REST (`/news?category=forex`) | Every 6H | Yes (60 req/min) | — |
| News Sentiment Scoring | Local FinBERT | `ProsusAI/finbert` model | Per article | Free (local GPU/CPU) | Alpha Vantage (25/day) |
| COT Report (Legacy) | CFTC Socrata | REST (`6dca-aqww`) | Weekly (Fri) | Yes (~1000 req/hr) | `cot_reports` lib |
| COT Report (TFF) | CFTC Socrata | REST (`gpe5-46if`) | Weekly (Fri) | Yes | `cot_reports` lib |
| CME EUR Futures Volume + OI | Nasdaq Data Link | REST (`CHRIS/CME_EC1`) | Daily | Yes (~300 req/day) | COT open_interest field |
| Retail Sentiment | Myfxbook | REST (session auth) | Every 6H | Yes (100 req/day) | — |

#### v3 New Data Sources

| Data | Source | API | Frequency | Free Tier | Use |
|------|--------|-----|-----------|-----------|-----|
| **EUR/USD 1M ATM implied vol** | CME DataMine / Nasdaq Data Link | REST | Daily | Yes (~300/day) | VRP calculation (section 15) |
| **EUR/USD realized vol** | Calculated from Dukascopy/OANDA | Local | Daily | N/A | VRP calculation |
| **S&P 500 monthly return** | FRED (`SP500`) / Yahoo Finance | REST | Daily | Yes | Month-end flow signal |
| **STOXX 600 monthly return** | Yahoo Finance (`^STOXX`) | REST | Daily | Yes | Month-end flow signal |
| **Euro STOXX Banks (SX7E)** | Yahoo Finance / OANDA DE30 proxy | REST | Daily | Yes | Eurozone stress proxy (iTraxx substitute) |
| **USD/MXN, USD/ZAR, USD/TRY** | OANDA | REST v20 | Daily | Yes | EM FX stress composite |
| **Google Trends** | pytrends library | REST (unofficial) | Daily | Yes (rate limited) | Volatility forecasting overlay |
| **Dukascopy tick data** | Dukascopy | HTTP download | One-time bulk | Yes | Backtesting (higher quality) |
| **ALFRED vintage data** | St. Louis Fed | REST (same as FRED) | One-time bulk | Yes | Backtest macro data (no revision bias) |

### 9.2 API Authentication Summary

| API | Auth Method | Key/Token |
|-----|-------------|-----------|
| OANDA v20 | Bearer token (header) | Personal Access Token from fxTrade profile |
| FRED | API key (query param) | Free registration at fred.stlouisfed.org |
| ECB SDW | None | No auth required |
| Finnhub | API key (query param or header) | Free registration at finnhub.io |
| CFTC Socrata | Optional app token | Free registration for higher rate limits |
| Nasdaq Data Link | API key | Free registration at data.nasdaq.com |
| Myfxbook | Session-based (email/password → session_id) | Myfxbook account |
| FinBERT | None | Local model, no API key |

### 9.3 Rate Limit Budget (Worst Case per Cycle)

One analysis cycle (every 4 hours) requires:

| API | Calls per Cycle | Budget Used |
|-----|----------------|-------------|
| OANDA | 3 (EUR_USD H4, EUR_USD D, XAU_USD D) | 3/120 per second = 0.025% |
| FRED | 8 (DFF, DGS10, DGS2, CPIAUCSL, PAYEMS, etc.) | 8/120 per minute = 6.7% |
| ECB | 5 (deposit rate, HICP, yield, unemployment, EUR/USD) | ~5 of ~unlimited |
| Finnhub | 3 (calendar, forex candles, news) | 3/60 per minute = 5% |
| CFTC | 1 (weekly only) | 1/1000 per hour |
| Nasdaq Data Link | 1 (daily only) | 1/300 per day |
| Myfxbook | 1 | 1/100 per day |

**Total: ~22 API calls per cycle.** Well within all free tier limits.

### 9.4 OANDA v20 Technical Specifications

- **Base URL (practice):** `https://api-fxpractice.oanda.com`
- **Candles endpoint:** `GET /v3/instruments/{instrument}/candles`
- **Max candles per request:** 5000
- **Granularities for our use:** `H4` (6 candles/day), `D` (1/day)
- **Historical depth:** ~2005 for EUR_USD
- **Volume field:** Tick count (NOT real volume — proxy only)
- **Price types:** `M` (mid), `B` (bid), `A` (ask), `MBA` (all three)
- **Key rule:** `complete: true` filter for finalized candles only
- **Pagination:** Manual (use last candle time as next `from`), or auto via `InstrumentsCandlesFactory`
- **Instruments available:** EUR_USD, XAU_USD, USB10Y_USD (bond CFD), DE30_EUR, NOT DXY
- **Rate limits:** 120 req/s (REST), 20 concurrent streams (WebSocket)

### 9.5 FRED Series Reference

| Series ID | Name | Frequency | Lag |
|-----------|------|-----------|-----|
| `DFF` | Fed Funds Rate (daily) | Daily | 1 day |
| `DGS10` | 10Y Treasury Yield | Daily | 1 day |
| `DGS2` | 2Y Treasury Yield | Daily | 1 day |
| `CPIAUCSL` | CPI All Urban | Monthly | ~2 weeks |
| `PAYEMS` | Non-Farm Payrolls | Monthly | ~1 week (1st Friday) |
| `A191RL1Q225SBEA` | GDP Growth (annualized) | Quarterly | ~1 month |
| `NAPM` | ISM Manufacturing PMI | Monthly | 1st business day |
| `DEXUSEU` | EUR/USD Rate | Daily | 1 day |
| `DTWEXBGS` | Trade-Weighted Dollar Index | Daily | ~1 week |

### 9.6 ECB Series Reference

| Series Key | Name | Frequency |
|------------|------|-----------|
| `FM.D.U2.EUR.4F.KR.DFR.LEV` | ECB Deposit Facility Rate | Daily |
| `FM.D.U2.EUR.4F.KR.MRR_FR.LEV` | ECB Main Refinancing Rate | Daily |
| `ICP.M.U2.N.000000.4.ANR` | Eurozone HICP (YoY) | Monthly |
| `EXR.D.USD.EUR.SP00.A` | EUR/USD Reference Rate | Daily |
| `YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y` | 10Y Euro Govt Bond Yield | Daily |
| `YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y` | 2Y Euro Govt Bond Yield | Daily |
| `MNA.Q.Y.I9.W2.S1.S1.B.B1GQ._Z._Z._Z.EUR.LR.GY` | Euro Area GDP (QoQ) | Quarterly |
| `LFSI.M.I9.S.UNEHRT.TOTAL0.15_74.T` | Euro Area Unemployment | Monthly |

### 9.7 CFTC COT Reference

- **Commodity:** EURO FX (CME), CFTC Code: `099741`
- **Report types:** Legacy (`6dca-aqww`), TFF (`gpe5-46if`)
- **Key fields (Legacy):** `noncomm_positions_long_all`, `noncomm_positions_short_all`, `open_interest_all`
- **Key fields (TFF):** `lev_money_positions_long_all`, `lev_money_positions_short_all`
- **Schedule:** Published Friday 15:30 ET, data as of previous Tuesday
- **Lag:** 3 business days

---

## 10. Database Schema

### 10.1 Technology Choice

**PostgreSQL** (standard, not TimescaleDB). Rationale:
- Swing trading on a single pair generates ~2,200 4H candles/year and ~250 daily candles/year
- This volume does not justify a specialized time-series database
- PostgreSQL provides full SQL, excellent Python support (psycopg2, SQLAlchemy), and easy deployment
- Can upgrade to TimescaleDB extension later if needed without migration

### 10.2 Tables

```sql
-- ========================================
-- PRICE DATA
-- ========================================

CREATE TABLE ohlcv (
    id              SERIAL PRIMARY KEY,
    timestamp       TIMESTAMPTZ     NOT NULL,
    pair            VARCHAR(10)     NOT NULL,  -- 'EUR_USD', 'XAU_USD'
    timeframe       VARCHAR(5)      NOT NULL,  -- 'H4', 'D'
    open            NUMERIC(10, 5)  NOT NULL,
    high            NUMERIC(10, 5)  NOT NULL,
    low             NUMERIC(10, 5)  NOT NULL,
    close           NUMERIC(10, 5)  NOT NULL,
    tick_volume     INTEGER,
    source          VARCHAR(20)     NOT NULL DEFAULT 'oanda',
    UNIQUE (timestamp, pair, timeframe, source)
);

CREATE INDEX idx_ohlcv_pair_tf_time ON ohlcv (pair, timeframe, timestamp DESC);

-- ========================================
-- TECHNICAL INDICATORS (calculated, cached)
-- ========================================

CREATE TABLE technical_indicators (
    id              SERIAL PRIMARY KEY,
    timestamp       TIMESTAMPTZ     NOT NULL,
    pair            VARCHAR(10)     NOT NULL,
    timeframe       VARCHAR(5)      NOT NULL,
    rsi_14          NUMERIC(8, 4),
    macd_line       NUMERIC(12, 6),
    macd_signal     NUMERIC(12, 6),
    macd_histogram  NUMERIC(12, 6),
    ema_50          NUMERIC(10, 5),
    ema_200         NUMERIC(10, 5),
    bb_upper        NUMERIC(10, 5),
    bb_middle       NUMERIC(10, 5),
    bb_lower        NUMERIC(10, 5),
    bb_width        NUMERIC(10, 6),
    atr_14          NUMERIC(10, 5),
    adx_14          NUMERIC(8, 4),
    stoch_k         NUMERIC(8, 4),
    stoch_d         NUMERIC(8, 4),
    UNIQUE (timestamp, pair, timeframe)
);

-- ========================================
-- MACRO ECONOMIC DATA
-- ========================================

CREATE TABLE macro_indicators (
    id              SERIAL PRIMARY KEY,
    date            DATE            NOT NULL,
    indicator_name  VARCHAR(50)     NOT NULL,  -- 'fed_funds_rate', 'ecb_deposit_rate', etc.
    value           NUMERIC(15, 6)  NOT NULL,
    country         VARCHAR(5)      NOT NULL,  -- 'US', 'EU'
    series_id       VARCHAR(100),              -- FRED/ECB series ID for traceability
    source          VARCHAR(20)     NOT NULL,  -- 'fred', 'ecb'
    UNIQUE (date, indicator_name, source)
);

-- ========================================
-- ECONOMIC CALENDAR
-- ========================================

CREATE TABLE economic_events (
    id              SERIAL PRIMARY KEY,
    event_time      TIMESTAMPTZ     NOT NULL,
    country         VARCHAR(5)      NOT NULL,
    event_name      VARCHAR(200)    NOT NULL,
    impact          VARCHAR(10)     NOT NULL,  -- 'high', 'medium', 'low'
    actual          NUMERIC(15, 4),
    forecast        NUMERIC(15, 4),
    previous        NUMERIC(15, 4),
    unit            VARCHAR(20),
    source          VARCHAR(20)     NOT NULL DEFAULT 'finnhub',
    UNIQUE (event_time, event_name, country)
);

-- ========================================
-- COT REPORTS
-- ========================================

CREATE TABLE cot_reports (
    id                      SERIAL PRIMARY KEY,
    report_date             DATE            NOT NULL,
    data_date               DATE            NOT NULL,  -- Tuesday date the data covers
    instrument              VARCHAR(20)     NOT NULL,   -- 'EURO_FX'
    -- Legacy fields
    noncomm_long            INTEGER,
    noncomm_short           INTEGER,
    noncomm_spread          INTEGER,
    comm_long               INTEGER,
    comm_short              INTEGER,
    open_interest           INTEGER,
    -- TFF fields
    lev_money_long          INTEGER,
    lev_money_short         INTEGER,
    asset_mgr_long          INTEGER,
    asset_mgr_short         INTEGER,
    -- Calculated
    net_speculative         INTEGER,  -- noncomm_long - noncomm_short
    net_spec_pct_52w        NUMERIC(5, 2),  -- percentile within 52-week range
    source                  VARCHAR(20)     NOT NULL DEFAULT 'cftc',
    UNIQUE (report_date, instrument)
);

-- ========================================
-- RETAIL SENTIMENT
-- ========================================

CREATE TABLE retail_sentiment (
    id              SERIAL PRIMARY KEY,
    timestamp       TIMESTAMPTZ     NOT NULL,
    pair            VARCHAR(10)     NOT NULL,
    long_pct        NUMERIC(5, 2),
    short_pct       NUMERIC(5, 2),
    total_positions INTEGER,
    source          VARCHAR(20)     NOT NULL,  -- 'myfxbook'
    UNIQUE (timestamp, pair, source)
);

-- ========================================
-- NEWS & SENTIMENT
-- ========================================

CREATE TABLE news_articles (
    id              SERIAL PRIMARY KEY,
    published_at    TIMESTAMPTZ     NOT NULL,
    headline        TEXT            NOT NULL,
    summary         TEXT,
    source_name     VARCHAR(50),
    source_url      TEXT,
    sentiment_score NUMERIC(5, 4),  -- -1.0 to +1.0 from FinBERT
    sentiment_label VARCHAR(20),    -- 'positive', 'negative', 'neutral'
    relevance_score NUMERIC(5, 4),  -- 0.0 to 1.0
    source_api      VARCHAR(20)     NOT NULL,  -- 'finnhub', 'alphavantage'
    UNIQUE (published_at, headline)
);

-- ========================================
-- CROSS-ASSET DATA
-- ========================================

CREATE TABLE cross_asset_prices (
    id              SERIAL PRIMARY KEY,
    date            DATE            NOT NULL,
    asset           VARCHAR(20)     NOT NULL,  -- 'DXY', 'US10Y', 'DE10Y', 'XAU_USD'
    value           NUMERIC(15, 6)  NOT NULL,
    source          VARCHAR(20)     NOT NULL,  -- 'fred', 'ecb', 'oanda'
    UNIQUE (date, asset, source)
);

-- ========================================
-- CME FUTURES (volume + open interest)
-- ========================================

CREATE TABLE cme_futures (
    id              SERIAL PRIMARY KEY,
    date            DATE            NOT NULL,
    contract        VARCHAR(20)     NOT NULL,  -- 'CME_EC1'
    open            NUMERIC(10, 5),
    high            NUMERIC(10, 5),
    low             NUMERIC(10, 5),
    settle          NUMERIC(10, 5),
    volume          INTEGER,
    open_interest   INTEGER,
    source          VARCHAR(30)     NOT NULL DEFAULT 'nasdaq_data_link',
    UNIQUE (date, contract)
);

-- ========================================
-- REGIME DETECTION (v3: ADX primary, HMM secondary)
-- ========================================

CREATE TABLE regime_states (
    id              SERIAL PRIMARY KEY,
    timestamp       TIMESTAMPTZ     NOT NULL,
    pair            VARCHAR(10)     NOT NULL,
    regime          VARCHAR(15)     NOT NULL,  -- 'TRENDING', 'RANGING', 'VOLATILE', 'UNCERTAIN'
    -- Primary detector (ADX + DI + BB Width)
    adx_value       NUMERIC(8, 4),
    di_plus         NUMERIC(8, 4),
    di_minus        NUMERIC(8, 4),
    bb_width_pct    NUMERIC(5, 2),             -- BB width percentile vs 252-day history
    primary_confidence NUMERIC(5, 4),
    -- Secondary detector (Online HMM)
    hmm_state       INTEGER,                   -- 0 or 1
    hmm_probability NUMERIC(5, 4),
    -- Combined
    detectors_agree BOOLEAN,                   -- ADX and HMM agree on regime?
    atr_ratio       NUMERIC(8, 4),             -- ATR current / ATR 20-period avg
    UNIQUE (timestamp, pair)
);

-- ========================================
-- VARIANCE RISK PREMIUM (v3 new signal)
-- ========================================

CREATE TABLE variance_risk_premium (
    id              SERIAL PRIMARY KEY,
    date            DATE            NOT NULL,
    pair            VARCHAR(10)     NOT NULL DEFAULT 'EUR_USD',
    implied_vol_1m  NUMERIC(8, 4),             -- from CME options
    realized_vol_1m NUMERIC(8, 4),             -- from daily returns
    vrp             NUMERIC(8, 4),             -- IV - RV
    vrp_zscore      NUMERIC(8, 4),             -- standardized vs trailing 1-year
    source          VARCHAR(20)     NOT NULL DEFAULT 'cme_nasdaq',
    UNIQUE (date, pair)
);

-- ========================================
-- MONTH-END FLOW SIGNAL (v3 new signal)
-- ========================================

CREATE TABLE month_end_flows (
    id              SERIAL PRIMARY KEY,
    date            DATE            NOT NULL,
    sp500_return_mtd NUMERIC(8, 4),
    stoxx600_return_mtd NUMERIC(8, 4),
    performance_diff NUMERIC(8, 4),            -- SP500 - STOXX600
    flow_signal     NUMERIC(5, 4),             -- -1.0 to +1.0
    business_days_to_month_end INTEGER,
    UNIQUE (date)
);

-- ========================================
-- EM FX STRESS COMPOSITE (v3 new signal)
-- ========================================

CREATE TABLE em_fx_stress (
    id              SERIAL PRIMARY KEY,
    timestamp       TIMESTAMPTZ     NOT NULL,
    usd_mxn_change_1d NUMERIC(8, 4),
    usd_zar_change_1d NUMERIC(8, 4),
    usd_try_change_1d NUMERIC(8, 4),
    composite_zscore NUMERIC(8, 4),            -- average of z-scores
    stress_flag     BOOLEAN,                   -- TRUE if composite > 1.5 SD
    UNIQUE (timestamp)
);

-- ========================================
-- SIGNALS (deterministic engine output)
-- ========================================

CREATE TABLE signals (
    id              SERIAL PRIMARY KEY,
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    pair            VARCHAR(10)     NOT NULL,
    direction       VARCHAR(10)     NOT NULL,  -- 'BUY', 'SELL', 'NEUTRAL'
    strength        NUMERIC(5, 4)   NOT NULL,  -- 0.0 to 1.0
    regime          VARCHAR(15)     NOT NULL,
    entry_price     NUMERIC(10, 5),
    stop_loss       NUMERIC(10, 5),
    take_profit     NUMERIC(10, 5),
    atr             NUMERIC(10, 5),
    position_size   NUMERIC(12, 2),            -- in units
    -- Component scores
    technical_score NUMERIC(5, 4),
    macro_score     NUMERIC(5, 4),
    cross_asset_score NUMERIC(5, 4),
    sentiment_score NUMERIC(5, 4),
    -- LLM modulation
    llm_conviction  NUMERIC(5, 4),
    llm_direction   VARCHAR(10),
    final_confidence NUMERIC(5, 4),
    -- Status
    status          VARCHAR(20)     NOT NULL DEFAULT 'pending',
    -- 'pending', 'approved', 'rejected', 'executed', 'expired'
    user_action     VARCHAR(20),    -- 'approved', 'rejected', 'modified'
    user_notes      TEXT
);

-- ========================================
-- AGENT REASONING (audit trail)
-- ========================================

CREATE TABLE agent_reasoning (
    id              SERIAL PRIMARY KEY,
    signal_id       INTEGER         REFERENCES signals(id),
    agent_name      VARCHAR(50)     NOT NULL,
    -- 'news_interpreter', 'macro_contextualizer', 'cross_asset_narrator',
    -- 'bull_researcher', 'bear_researcher', 'judge', 'risk_manager'
    role            VARCHAR(50)     NOT NULL,
    input_summary   TEXT,           -- what data was provided
    output          TEXT            NOT NULL,  -- full agent response
    model_used      VARCHAR(50),    -- 'claude-haiku-4-5', 'gpt-4.1-mini', etc.
    tokens_used     INTEGER,
    cost_usd        NUMERIC(8, 6),
    latency_ms      INTEGER,
    memories_used   JSONB,          -- [{situation: ..., reflection: ..., score: ...}]
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

-- ========================================
-- TRADES (paper or live)
-- ========================================

CREATE TABLE trades (
    id              SERIAL PRIMARY KEY,
    signal_id       INTEGER         REFERENCES signals(id),
    oanda_trade_id  VARCHAR(50),
    pair            VARCHAR(10)     NOT NULL,
    direction       VARCHAR(10)     NOT NULL,
    entry_price     NUMERIC(10, 5)  NOT NULL,
    entry_time      TIMESTAMPTZ     NOT NULL,
    exit_price      NUMERIC(10, 5),
    exit_time       TIMESTAMPTZ,
    stop_loss       NUMERIC(10, 5),
    take_profit     NUMERIC(10, 5),
    position_size   NUMERIC(12, 2),
    pnl_pips        NUMERIC(10, 1),
    pnl_usd         NUMERIC(12, 2),
    exit_reason     VARCHAR(30),    -- 'stop_loss', 'take_profit', 'time_stop', 'manual', 'event_stop'
    status          VARCHAR(20)     NOT NULL DEFAULT 'open',
    -- 'open', 'closed'
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

-- ========================================
-- REFLECTIONS (post-trade learning)
-- ========================================

CREATE TABLE reflections (
    id              SERIAL PRIMARY KEY,
    trade_id        INTEGER         REFERENCES trades(id),
    signal_id       INTEGER         REFERENCES signals(id),
    reflection_text TEXT            NOT NULL,
    most_predictive VARCHAR(50),    -- 'technical', 'macro', 'cross_asset', 'sentiment'
    least_predictive VARCHAR(50),
    lesson_summary  TEXT            NOT NULL,
    weights_before  JSONB,          -- {"technical": 0.25, "macro": 0.35, ...}
    weights_after   JSONB,
    model_used      VARCHAR(50),
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);
```

---

## 11. Agent Specifications

### 11.1 Agent: News Interpreter

**Purpose:** Convert raw news headlines into actionable forex context.

**Input:**
- Latest 10-20 forex news headlines with FinBERT sentiment scores
- Current macro data (rates, CPI trend)
- Deterministic signal direction

**Output (structured):**
```json
{
  "summary": "ECB held rates as expected. Forward guidance slightly dovish...",
  "impact_on_eur_usd": "mildly_bearish",
  "key_themes": ["ecb_dovish", "us_data_strong"],
  "confidence": 0.65,
  "time_horizon": "1-3 days"
}
```

### 11.2 Agent: Macro Contextualizer

**Purpose:** Interpret macro data trends and policy divergence.

**Input:**
- All macro indicators (rates, CPI, NFP, GDP, PMI) from DB
- Rate differential and its 3-month direction
- Upcoming economic events

**Output (structured):**
```json
{
  "policy_divergence": "widening_usd_favorable",
  "key_driver": "Fed holds while ECB signals cuts",
  "risk_events": ["FOMC minutes in 48h"],
  "bias": "bearish_eur",
  "confidence": 0.70
}
```

### 11.3 Agent: Cross-Asset Narrator

**Purpose:** Identify cross-asset confirmations or divergences.

**Input:**
- DXY price + RSI
- US 10Y yield + Bund 10Y yield + spread
- Gold price + trend
- EUR/USD current signal

**Output (structured):**
```json
{
  "yield_spread_signal": "widening → bearish EUR",
  "gold_signal": "rising → risk-off → mixed for EUR",
  "dxy_signal": "overbought (RSI 72) → potential reversal",
  "divergences": ["Gold rising but EUR falling — unusual"],
  "net_bias": "mildly_bearish_eur",
  "confidence": 0.55
}
```

### 11.4 Agent: CB Classifier (v3 — replaces Bull/Bear/Judge debate)

**Purpose:** Classify central bank communication as hawkish/dovish/neutral using FOMC-RoBERTa locally.

**Model:** `gtfintechlab/FOMC-RoBERTa` (Hugging Face, local execution)
**Latency:** 10-30ms per statement
**Cost:** FREE

**Input:** Full text of CB statement, press conference transcript, or meeting minutes.

**Output (structured):**
```json
{
  "label": "hawkish",
  "score": 0.35,
  "tone_delta": 0.15,
  "sentence_details": [
    {"text": "Inflation remains above target...", "label": "hawkish", "score": 0.92},
    {"text": "Economic growth has moderated...", "label": "dovish", "score": 0.78}
  ]
}
```

**Note:** `tone_delta` compares to previous meeting. This delta is what moves markets (Hansen & McMahon 2016).

### 11.5 Agent: Event Similarity Finder (v3 — NEW)

**Purpose:** Find historically similar events and their outcomes using Fin-E5 embeddings + FAISS.

**Model:** Fin-E5 (financial-specific sentence embeddings) + FAISS flat index
**Latency:** 5-50ms
**Cost:** FREE

**Input:** Current event description (e.g., "FOMC holds rates at 5.25%, surprise = 0.0 SD, statement slightly hawkish")
**Output:** Top-5 most similar past events with outcomes:
```json
{
  "similar_events": [
    {"date": "2024-06-12", "description": "FOMC hold...", "eur_usd_move_24h": -45, "similarity": 0.92},
    {"date": "2023-09-20", "description": "FOMC hold...", "eur_usd_move_24h": -30, "similarity": 0.88}
  ],
  "avg_move": -37.5,
  "direction_agreement": "4/5 bearish"
}
```

### 11.6 Agent: Risk Manager

**Purpose:** Final checklist before signal delivery.

**Deterministic checks (code, not LLM):**
1. `risk_per_trade <= 0.015 * capital` → PASS/FAIL (v3: 1.5% hard cap)
2. `no_high_impact_event_next_30min` (Strategy A/B) → PASS/FAIL (reduced from 4h in v1)
3. `cppi_multiplier > 0.0` (drawdown not at halt level) → PASS/FAIL
4. `no_duplicate_open_position` → PASS/FAIL
5. `final_confidence >= 0.50` → PASS/FAIL
6. `aggregate_open_risk < 0.03 * capital` → PASS/FAIL (v3: across all strategies)

**LLM addition:** If any check fails, explain why in natural language.

---

## 12. Signal Generation Flow (v3 — Simplified Signals, Classification LLM)

### 12.1 Dual Trigger Model

**Trigger 1: Scheduled (every 4H)** — For Strategy A (Trend-Following) and Strategy B (Mean-Reversion)
- Runs at 4H candle close: 00:00, 04:00, 08:00, 12:00, 16:00, 20:00 UTC
- **Preference:** Signals generated at 12:00 and 16:00 UTC get execution priority (London-NY overlap)
- **Deprioritize:** 00:00 and 04:00 UTC signals (Asian session, wider spreads) — only execute if confidence > 0.70

**Trigger 2: Event-Driven (on macro release)** — For Strategy C (Event-Driven)
- Monitors Finnhub economic calendar for high-impact events
- Fires 5 minutes after data release IF |standardized surprise| > threshold:
  - Tier 1 events (FOMC, NFP, ECB): threshold = 0.75 SD
  - Tier 2 events (CPI, PMI, Retail Sales): threshold = 1.0 SD
- Overrides next scheduled run to avoid conflicting signals

### 12.2 Pipeline — Scheduled Cycle (Strategies A & B)

```
Step 1: Data Ingestion (5-10 seconds)
  → Fetch latest H4 + 1H candles from OANDA
  → Fetch latest macro data if stale (from ALFRED-synced local DB)
  → Fetch latest news if stale (>6h old) → run through FinBERT (local)
  → Fetch latest VRP data, month-end flow signal, EM FX stress
  → Fetch latest COT/sentiment if stale

Step 2: Deterministic Signal Engine (< 1 second)
  → Detect regime: ADX + DI + BB Width (primary) + Online HMM (secondary)
  → Calculate macro score (rule-based composite)
  → IF TRENDING:
      → Check 4 conditions for Strategy A: regime + Donchian breakout + macro + COT
      → IF all 4 met: run meta-labeling RF on 1H features → P(profit) > 0.5?
  → IF RANGING:
      → Check conditions for Strategy B: regime + BB touch + RSI extreme + macro filter
  → Calculate cross-asset scores (VRP, month-end flows, EM stress)

Step 3: Position Sizing (< 1 second) — WHERE THE COMPLEXITY LIVES
  → 6-layer calculation:
    Layer 1: Strategy vol target (A=4%, B=3%, C=3%)
    Layer 2: Equal Risk Contribution across strategies
    Layer 3: Portfolio vol target (10% annualized)
    Layer 4: Dynamic fractional Kelly (0.25-0.50 based on trailing edge)
    Layer 5: CPPI drawdown control (graduated)
    Layer 6: Correlation circuit breaker
  → Apply carry overlay (±20%) to final size
  → Apply VRP/month-end/EM stress adjustments

Step 4: LLM Confidence Modulation (1-5 seconds) — MUCH FASTER than v2
  → Retrieve memories (BM25 + FAISS, < 100ms)
  → Run FinBERT on recent news (local, < 1 second)
  → Aggregate CB classification scores (already computed, < 100ms)
  → Self-consistency check if needed (3 API calls in parallel, ~2 seconds)
  → Modulate confidence ±15% (never invert direction)

Step 5: Execution Timing + Risk Check (< 1 second) → Notification → User Action

Total cycle: ~10-20 seconds (was 30-45s in v2 — debate removed)
```

### 12.3 Pipeline — Event-Driven Cycle (Strategy C)

```
Step 0: Event Monitor (continuous, every 1 minute)
  → Finnhub economic calendar check
  → When high-impact event releases:
      surprise = (actual - forecast) / historical_std_dev
      IF abs(surprise) < threshold: LOG "small surprise, skip" → END
      ELSE: WAIT 5 minutes (noise filter) → proceed

Step 1: Rapid Data Ingestion (2-5 seconds)
  → Fetch latest 1H candle from OANDA
  → Fetch event data (actual vs forecast)
  → For CB events: FOMC-RoBERTa classifies statement (local, 10-30ms)
      → Output: hawkish_dovish_score, tone_delta vs previous meeting
  → Fin-E5 + FAISS: find top-5 similar historical events (5-50ms)

Step 2: Event Signal Engine (< 1 second)
  → Direction from surprise sign (positive USD surprise → SELL EUR/USD)
  → Strength from surprise magnitude (0.75-2 SD → moderate, >2 SD → strong)
  → Apply asymmetry rule (negative surprises → +20% position)
  → Check historical similarity: if 4/5 similar events moved same direction → boost
  → Check regime (VOLATILE → tighter stops, not a blocker)

Step 3: LLM Context (2-5 seconds) — only for CB events
  → Haiku/GPT-4.1-mini summarizes press conference (Tier 2)
  → Extract key themes beyond simple hawkish/dovish
  → Self-consistency check (3 parallel calls)
  → No debate — just structured classification + agreement check

Step 4: 6-Layer Position Sizing → Risk Check → Notification → Execution

Total cycle: ~10-15 seconds (was 15-25s in v2)
```

---

## 13. Risk Management (v3 — 6-Layer Position Sizing + CPPI Drawdown)

### 13.1 Position Sizing — 6-Layer Architecture

**v1:** Static 2% risk. **v2:** 3-step (base → Kelly → vol target). **v3:** 6-layer architecture where each layer can only REDUCE the position, never increase above base. Complexity moves from signals to sizing (Ed Thorp, AQR risk parity).

```python
def calculate_position_v3(
    capital: float,
    strategy: str,                    # 'A', 'B', 'C'
    stop_loss_pips: float,
    trailing_win_rate: float,         # rolling 6-month
    trailing_payoff_ratio: float,     # avg_win / avg_loss, rolling 6-month
    current_vol: float,               # annualized realized vol (EWMA lambda=0.94)
    portfolio_current_vol: float,     # portfolio-level annualized vol
    drawdown_pct: float,              # current peak-to-trough drawdown
    strategy_correlations: dict,      # pairwise rolling 21-day correlations
    pc1_variance_ratio: float,        # 1st principal component share of total variance
    pip_value: float = 10.0,
) -> float:
    """
    6-layer position sizing. Each layer can only REDUCE, never increase above base.
    """
    # === LAYER 1: Strategy volatility target ===
    strategy_vol_target = {"A": 0.04, "B": 0.03, "C": 0.03}[strategy]  # sum ~10%
    base_risk = strategy_vol_target / max(current_vol, 0.01)
    base_risk = min(base_risk, 0.015)  # hard cap at 1.5%

    # === LAYER 2: Equal Risk Contribution (risk parity) ===
    # Weight inversely proportional to strategy's rolling 30-day returns volatility
    # Automatically reduces allocation to the most volatile strategy
    erc_multiplier = 1.0  # compute from rolling strategy returns in production

    # === LAYER 3: Portfolio volatility target ===
    portfolio_vol_target = 0.10  # 10% annualized (conservative: 8%)
    portfolio_vol_ratio = portfolio_vol_target / max(portfolio_current_vol, 0.01)
    portfolio_multiplier = min(portfolio_vol_ratio, 1.5)  # cap upside at 1.5x

    # === LAYER 4: Dynamic fractional Kelly ===
    if trailing_win_rate > 0 and trailing_payoff_ratio > 0:
        full_kelly = trailing_win_rate - ((1 - trailing_win_rate) / trailing_payoff_ratio)
        # Dynamic fraction: more aggressive when edge is clearer
        if full_kelly > 0.15:
            fraction = 0.50   # strong edge → half Kelly
        elif full_kelly > 0.05:
            fraction = 0.35   # moderate edge → third Kelly
        else:
            fraction = 0.25   # weak edge → quarter Kelly
        kelly_multiplier = max(0.0, full_kelly * fraction / 0.10)
    else:
        kelly_multiplier = 0.5  # conservative until we have data

    # === LAYER 5: CPPI graduated drawdown control ===
    # Replaces binary "5% weekly stop" with smooth deleveraging (Black & Perold 1992)
    if drawdown_pct >= 0.15:
        cppi_multiplier = 0.0    # HALT: 15% drawdown → stop trading, full review
    elif drawdown_pct >= 0.10:
        cppi_multiplier = 0.25   # 10% drawdown → 75% reduction
    elif drawdown_pct >= 0.05:
        cppi_multiplier = 0.50   # 5% drawdown → 50% reduction
    elif drawdown_pct >= 0.03:
        cppi_multiplier = 0.75   # 3% drawdown → 25% reduction
    else:
        cppi_multiplier = 1.0    # no significant drawdown → full size

    # === LAYER 6: Correlation circuit breaker ===
    # When strategies become correlated, diversification disappears
    max_pairwise_corr = max(strategy_correlations.values()) if strategy_correlations else 0.0
    if max_pairwise_corr > 0.70:
        corr_multiplier = 0.70   # reduce both correlated strategies 30%
    elif pc1_variance_ratio > 0.50:
        corr_multiplier = 0.60   # 1st PC dominates → reduce portfolio 40%
    else:
        corr_multiplier = 1.0

    # === FINAL CALCULATION ===
    adjusted_risk = (
        base_risk * erc_multiplier * portfolio_multiplier
        * kelly_multiplier * cppi_multiplier * corr_multiplier
    )
    risk_amount = capital * adjusted_risk
    lots = risk_amount / (stop_loss_pips * pip_value)
    return round(max(0.0, lots), 2)
```

**CPPI Drawdown Control — Why it replaces binary stop:**

| Drawdown | v2 Action | v3 CPPI Action | Benefit |
|---|---|---|---|
| 0-3% | Full trading | Full trading | Same |
| 3-5% | Full trading | Reduce 25% | Early risk reduction |
| 5% | STOP ALL for the week | Reduce 50% | Still participates in recovery |
| 5-10% | Still stopped | Reduce 50% | Gradual, no "cliff effect" |
| 10-15% | Still stopped | Reduce 75% | Minimal exposure maintained |
| >15% | Still stopped | HALT + full review | Ultimate circuit breaker |

**Evidence:** CPPI (Black & Perold 1992) used by ~70% of European structured products. Graduated deleveraging avoids the "cliff effect" where a binary stop causes you to miss the recovery.

**Correlation Circuit Breaker — Prevents false diversification:**

Measurement: Rolling 21-day Pearson correlation between daily returns of each strategy pair + PCA on combined returns.

| Condition | Action |
|---|---|
| Any pairwise correlation > 0.70 | Reduce both strategies 30% |
| 1st principal component > 50% of total variance | Reduce entire portfolio 40% |
| All pairwise < 0.50 AND 1st PC < 40% | Normal sizing |

### 13.2 Risk Rules (v3)

| Rule | Threshold | Action |
|------|-----------|--------|
| Max risk per trade (any strategy) | Kelly-adjusted, capped at 1.5% | Hard limit, cannot override |
| Max aggregate open risk | 3% of capital (across all strategies) | Queue additional signals |
| CPPI drawdown control | Graduated (see Layer 5 above) | Automatic position reduction |
| Max concurrent trades | 3 (one per active strategy) | Queue within same strategy |
| Min risk:reward (Strategy A) | 1:2 | Reject signals below this |
| Min risk:reward (Strategy B) | 1:1.5 | Reject signals below this |
| Min risk:reward (Strategy C) | 1:2 | Reject signals below this |
| Event proximity (Strategy A/B) | 30 min before high-impact | Close or reduce positions |
| Event proximity (Strategy C) | 5 min after event release | ACTIVATE (not avoid) |
| Regime = VOLATILE (Strategy A/B) | ATR ratio > 1.5 | No new trades; Strategy C may activate |
| Confidence threshold | < 0.50 after LLM modulation | Skip signal |
| Execution window | Outside 12:00-17:00 GMT + confidence < 0.70 | Queue for preferred window |
| Correlation breaker | Pairwise > 0.70 OR 1st PC > 50% | Reduce correlated strategies |
| Vol estimation | EWMA lambda=0.94 | Used for all vol calculations (more recent-weighted than simple) |

---

## 14. User Interface & Notifications

### 14.1 v1: CLI + Log File

Signals printed to terminal and logged to `data/signals/YYYY-MM-DD_HH.json`.

### 14.2 v2: Telegram Bot (future)

Signal cards sent via Telegram with inline buttons: `[Approve] [Reject] [Modify]`.

### 14.3 Signal Card Format

```
╔══════════════════════════════════════════╗
║  APEX SIGNAL — 2026-03-04 16:00 UTC     ║
╠══════════════════════════════════════════╣
║  Pair: EUR/USD                           ║
║  Direction: SELL                         ║
║  Regime: TRENDING (HMM: 0.87, ADX: 32)  ║
║                                          ║
║  Entry:       1.0850                     ║
║  Stop Loss:   1.0930 (80 pips, 2x ATR)  ║
║  Take Profit: 1.0690 (160 pips, 4x ATR) ║
║  Risk:Reward: 1:2                        ║
║  Position:    0.15 lots (1.5% risk)      ║
║                                          ║
║  CONFIDENCE                              ║
║  Deterministic: 0.72                     ║
║  LLM modulation: -0.04 (debate: bear)   ║
║  Final: 0.68                             ║
║                                          ║
║  SCORES                                  ║
║  Technical:   0.25 (MACD bear, RSI 38)   ║
║  Macro:       0.32 (rate diff +1.25%)    ║
║  Cross-Asset: 0.15 (yield spread ↑)      ║
║  Sentiment:   0.12 (COT 25th pct)        ║
║                                          ║
║  KEY INSIGHT (Context):                  ║
║  "Donchian breakout + rate differential  ║
║   expansion align. CB tone hawkish.      ║
║   Main risk: DXY overbought RSI 72."    ║
║                                          ║
║  RISK CHECK: ✓ ALL PASSED                ║
║                                          ║
║  [APPROVE]  [REJECT]  [MODIFY]           ║
╚══════════════════════════════════════════╝
```

---

## 15. Backtesting Framework (v3 — Gold Standard Methodology)

### 15.1 Approach

Backtest the **deterministic layer only** first (no LLM costs during backtest). For Strategy C (event-driven), use historical hawkish/dovish labels as LLM proxy.

**Critical rule:** Apply **30% haircut** to all backtested metrics before making go/no-go decisions (Harvey, Liu & Zhu 2016: >50% of published strategies fail out of sample).

### 15.2 Data Requirements (v3 — bias-free sources)

| Data | Period | Source | Why this source |
|------|--------|--------|-----------------|
| EUR/USD tick data | 2010-2025 | **Dukascopy** (free download) | Higher quality than OANDA; used by academic researchers |
| EUR/USD H4/H1/D candles | Derived from ticks | **Dukascopy** → aggregate locally | Consistent with tick data |
| Macro data (rates, CPI, NFP, GDP, PMI) | 2010-2025 | **ALFRED** (Archival FRED) | Provides data vintages — what was actually available at the time. FRED provides revised data (look-ahead bias) |
| ECB data | 2010-2025 | ECB SDW | No revision issue for ECB rates |
| COT Reports | 2010-2025 | CFTC Socrata | No revision issue |
| Event calendar (actuals vs forecasts) | 2010-2025 | Finnhub historical + manual for older data | Need actual vs forecast for surprise calculation |
| CME EUR/USD options IV | 2010-2025 | Nasdaq Data Link / CME DataMine | For VRP calculation |
| S&P 500 + STOXX 600 monthly returns | 2010-2025 | FRED / Yahoo Finance | For month-end flow signal |
| DXY | 2010-2025 | FRED (`DTWEXBGS`) | Cross-asset |
| US/EU 10Y yields | 2010-2025 | FRED / ECB SDW | Cross-asset |

### 15.3 Transaction Cost Model (CRITICAL for Strategy C)

| Condition | Spread | Slippage | Total cost/trade |
|---|---|---|---|
| Normal (London-NY overlap, 12-16 GMT) | 0.1-0.3 pips | 0.1-0.5 pips | **1 pip** |
| Off-hours (Asian session, 23-07 GMT) | 0.5-1.5 pips | 0.3-1 pip | **2.5 pips** |
| Post-event (NFP, FOMC, ECB — Strategy C) | 3-20 pips | 5-50 pips | **10-30 pips** |

**v2 assumed 1-2 pips for all trades.** This dramatically underestimates Strategy C costs.

### 15.4 Walk-Forward Analysis Specification

```
Total period: 2010-2025 (15 years)
Number of windows: 8 rolling
In-sample / Out-of-sample split: 75% / 25% per window

Window 1: IS = 2010-2013.9  | OOS = 2013.10-2014.9
Window 2: IS = 2011-2014.9  | OOS = 2014.10-2015.9
Window 3: IS = 2012-2015.9  | OOS = 2015.10-2016.9
Window 4: IS = 2013-2016.9  | OOS = 2016.10-2017.9
Window 5: IS = 2014-2017.9  | OOS = 2017.10-2018.9
Window 6: IS = 2015-2018.9  | OOS = 2018.10-2019.9
Window 7: IS = 2016-2019.9  | OOS = 2019.10-2020.9
Window 8: IS = 2017-2020.9  | OOS = 2020.10-2021.9

Holdout (NEVER seen during development): 2022-2025

Walk-Forward Efficiency (WFE) = OOS_return / IS_return
Target: WFE > 50% for each window
Pass criteria: Profitable in ≥6/8 OOS windows
```

### 15.5 Statistical Validation — 3 Must-Pass Tests

**Test 1: Deflated Sharpe Ratio (DSR) ≥ 0.95**
- Bailey & Lopez de Prado (2014): Adjusts Sharpe for number of parameter combinations tried
- If we tested 30 configs and best has Sharpe 1.2, DSR tells us if that's real or lucky
- DSR ≥ 0.95 means 95% confidence the Sharpe is not due to multiple testing

**Test 2: Probability of Backtest Overfitting (PBO) < 0.50**
- Bailey et al. (2017) CSCV method: Split into 16 subsets, form all combinations
- PBO = fraction of combinations where IS-optimal model is OOS-worst
- PBO < 0.50 means what works in-sample also works out-of-sample more often than not

**Test 3: Monte Carlo Permutation (p < 0.05)**
- Shuffle trade sequence 10,000 times, compare Sharpe distribution
- p < 0.05 means the edge is in the strategy, not in luck of trade ordering

### 15.6 Metrics (v3 — with 30% haircut)

| Metric | Backtested target | After 30% haircut | Minimum acceptable |
|--------|-------------------|--------------------|--------------------|
| Sharpe Ratio | > 0.8 | > 0.56 | > 0.5 |
| Sortino Ratio | > 1.2 | > 0.84 | > 0.7 |
| Max Drawdown | < 20% | < 26% (haircut on return, not DD) | < 25% |
| Win Rate | > 52% | > 48.4% | > 45% |
| Profit Factor | > 1.5 | > 1.35 | > 1.2 |
| Avg Win / Avg Loss | > 2.0 | > 1.8 | > 1.5 |
| Trades per year (portfolio) | > 150 | N/A | > 100 |
| DSR | ≥ 0.95 | N/A | ≥ 0.95 |
| PBO | < 0.50 | N/A | < 0.50 |
| Monte Carlo p | < 0.05 | N/A | < 0.05 |

### 15.7 Stress Test Scenarios

| Scenario | Period | What it tests |
|---|---|---|
| COVID crash | Mar 2020 | Extreme volatility, regime transition speed |
| USD rally | Sep-Oct 2022 | Strong trending, how well Strategy A captures |
| Banking crisis | Mar 2023 (SVB + CS) | Eurozone stress, correlation spike |
| Low volatility | 2017 | Strategy B in calm markets, avoiding false signals |
| Brexit vote | Jun 2016 | Event-driven Strategy C performance |
| Fed taper tantrum | May 2013 | CB communication → market reaction |

### 15.8 Complete Validation Pipeline Checklist

```
Phase 0: Data Integrity
□ Dukascopy tick data downloaded and validated (no gaps > 4 hours)
□ ALFRED macro data with correct vintages loaded
□ Event calendar with actuals vs forecasts for 2010-2025
□ Transaction cost model: normal (1 pip), off-hours (2.5 pips), event (10-30 pips)
□ CME options data for VRP calculation
□ S&P 500 + STOXX 600 monthly returns for month-end flow signal

Phase 1: In-Sample Development
□ Strategy A: Donchian(20) + ADX + DI + macro filter — parameter selection
□ Strategy B: BB(20,2) + RSI(14) + Stoch(14,3,3) — parameter selection
□ Strategy C: Surprise calculator + historical hawkish/dovish labels as LLM proxy
□ Meta-labeling RF trained on triple-barrier labels
□ SHAP feature importance analysis on meta-labeling model
□ Online HMM calibrated with Cappe (2009) algorithm
□ VRP signal calculated and z-score standardized
□ Month-end flow signal computed from equity return differentials

Phase 2: Walk-Forward Analysis
□ 8 rolling windows, 75/25 split
□ WFE > 50% for each strategy independently
□ Profitable in ≥6/8 OOS windows for portfolio
□ No reoptimization based on OOS results (strict discipline)

Phase 3: Statistical Tests
□ DSR ≥ 0.95 (accounting for all parameter combinations tested)
□ PBO < 0.50 (CSCV with 16 subsets)
□ Monte Carlo p < 0.05 (10,000 permutations)
□ Apply 30% haircut → haircutted Sharpe still > 0.5?

Phase 4: Stress Tests
□ Performance during all 6 stress scenarios above
□ No strategy blow-up (max single-strategy DD < 30%)
□ CPPI drawdown control activates appropriately
□ Correlation circuit breaker activates during stress

Phase 5: Final Gate
□ All Phase 3 statistical tests passed
□ All Phase 4 stress tests survived
□ Haircutted Sharpe > 0.5
□ → PROCEED to paper trading
□ If fails: diagnose why, adjust, repeat Phases 1-4 (max 3 iterations before reassess)
```

---

## 16. Technical Stack

### 16.1 Core

| Component | Technology |
|-----------|-----------|
| Language | Python 3.12+ |
| Agent orchestration | LangGraph |
| LLM providers | Anthropic (Claude), OpenAI (GPT) |
| CB classification (local) | transformers (gtfintechlab/FOMC-RoBERTa) |
| News sentiment (local) | transformers (ProsusAI/finbert) |
| Embeddings + similarity | sentence-transformers (Fin-E5) + faiss-cpu |
| Database | PostgreSQL 16 |
| ORM | SQLAlchemy 2.x |
| Scheduler | APScheduler |
| Data processing | pandas, numpy |
| Technical indicators | pandas-ta |
| Regime detection (primary) | pandas-ta (ADX, DI, BB Width) — deterministic |
| Regime detection (secondary) | hmmlearn (Online HMM via Cappe 2009) |
| Meta-labeling | scikit-learn (RandomForestClassifier) |
| Feature importance | shap |
| BM25 memory | rank-bm25 |
| Broker API | oandapyV20 |
| Volatility estimation | numpy (EWMA lambda=0.94) |

### 16.2 Data APIs

| API | Python Library |
|-----|----------------|
| OANDA v20 | oandapyV20 |
| FRED | fredapi |
| ECB SDW | ecbdata or requests (direct HTTP) |
| Finnhub | finnhub-python |
| CFTC COT | cot_reports + requests (Socrata) |
| Nasdaq Data Link | nasdaq-data-link |
| Myfxbook | requests (custom client) |

### 16.3 Infrastructure

| Component | Technology |
|-----------|-----------|
| Containerization | Docker + docker-compose |
| DB hosting | Docker (local) or Supabase (cloud) |
| CI/CD | GitHub Actions |
| Monitoring | Logging to file + optional Grafana |

---

## 17. Phased Rollout Plan (v3)

### Phase 1: Data Foundation (Weeks 1-3)
- Set up PostgreSQL schema (v3 with VRP, month-end flows, EM stress tables)
- Implement OANDA data ingestion (EUR/USD H4, H1, D + EM pairs for stress composite)
- Implement FRED/ALFRED + ECB macro data ingestion
- Implement Finnhub economic calendar ingestion + event monitor
- Bulk download Dukascopy historical tick data (2010-2025)
- Bulk download ALFRED vintage macro data (2010-2025)
- Calculate and cache technical indicators (4H + 1H + 1D)
- Implement economic surprise calculator (actual - forecast / historical_std_dev)
- Implement VRP calculator (CME implied vol - realized vol, z-score standardization)
- Implement month-end rebalancing flow signal (S&P 500 vs STOXX 600 return differential)
- Implement EM FX stress composite (USD/MXN + USD/ZAR + USD/TRY z-scores)

### Phase 2: Strategy A — Trend-Following Engine (Weeks 4-6)
- Implement regime detector: ADX + DI + BB Width (primary, deterministic)
- Implement Online HMM (Cappe 2009 algorithm) as secondary confirmation
- Implement Donchian Channel breakout signal (replaces MACD as primary)
- Implement macro direction filter (rule-based composite)
- Train meta-labeling Random Forest on triple-barrier labels (1H features)
- Run SHAP feature importance analysis — prune features with |SHAP| < 0.01
- Implement time-of-day execution preference logic
- Implement 6-layer position sizing architecture (with CPPI + correlation breaker)
- Implement carry conviction overlay
- Backtest Strategy A: Walk-Forward Analysis (8 windows, 2010-2021) + holdout (2022-2025)

### Phase 3: Strategy B — Mean-Reversion Engine (Weeks 7-8)
- Implement RANGING regime signal generator (BB + RSI + Stochastic on 1H)
- Implement 4H macro direction filter
- Independent risk budget management via 6-layer sizing
- Backtest Strategy B: Walk-Forward Analysis
- Validate barbell effect: rolling correlation between A and B < 0.15

### Phase 4: LLM Layer + Strategy C Event Engine (Weeks 9-11)
- Set up FOMC-RoBERTa (local, Tier 1) for CB statement classification
- Set up Fin-E5 + FAISS (local, Tier 1) for historical event similarity
- Set up FinBERT (local, Tier 1) for news sentiment
- Implement self-consistency classification (3 runs with agreement check)
- Implement tone delta computation (current vs previous meeting)
- Implement LangGraph workflow (simplified: classifiers → context narrator → confidence modulation)
- Implement Strategy C: event-driven signal engine
  - Surprise calculator + 5-minute noise filter
  - Asymmetric position sizing (bad news → +20%)
  - Historical similarity lookup before each trade
- Implement BM25 memory system (text-heavy) + FAISS (pattern similarity)
- Implement confidence modulation (v3: structured data, ±15% max)
- Implement post-trade reflection agent
- Backtest Strategy C on event data 2010-2025 (with 10-30 pip cost model)

### Phase 5: Integration & Paper Trading (Weeks 12-14)
- Integrate all 3 strategies into portfolio manager
- Implement 6-layer position sizing with CPPI drawdown control
- Implement correlation circuit breaker (pairwise + PCA)
- Implement OANDA order execution (paper trading)
- Implement signal notification (CLI + Telegram)
- Implement trade tracking and P&L calculation per strategy
- Run statistical validation pipeline (DSR ≥ 0.95, PBO < 0.50, Monte Carlo p < 0.05)
- Apply 30% haircut to all metrics — still passes? → proceed
- Run paper trading for 4+ weeks (all 3 strategies live)

### Phase 6: Validation & Iteration (Ongoing — 6-12 months)
- Walk-Forward Analysis on each strategy independently
- Monte Carlo permutation tests on portfolio
- Compare paper trading results with backtest expectations
- Track correlation between strategies (should stay < 0.3)
- A/B test: portfolio vs Strategy A alone
- A/B test: with LLM vs without LLM
- Quarterly HMM recalibration
- Semestral parameter re-optimization (Bayesian)

---

## 18. Realistic Expectations & Error Rates

> **"No podemos garantizar que este sistema gane dinero."**
> La evidencia académica sugiere que la probabilidad de que un sistema retail de swing trading en EUR/USD sea consistentemente rentable es del **20-30%** (datos ESMA de brokers regulados). La mayoría de las estrategias algorítmicas fallan. Sin embargo, el framework de validación permite detectar rápidamente si el edge existe.

### 18.1 Datos regulatorios de rentabilidad retail

| Fuente | Dato | Año |
|--------|------|-----|
| **ESMA** (brokers regulados EU) | **74-89% de cuentas retail de forex pierden dinero** | 2018-2025, publicación trimestral obligatoria |
| **CFTC** (NFA Reg. 5.5, US) | ~**33% de cuentas** son rentables en un trimestre dado | Datos continuos |
| **VectorVest** | Tasa de éxito de swing trading: **~10%** a un año | 2024 |

**Fuentes:** [ESMA Broker Profitability Disclosures](https://www.financemagnates.com/forex/brokers/which-brokers-house-the-most-winning-clients-post-esma/), [CFTC Retail Traders Data](https://www.cftc.gov/node/249641), [Babypips: 80% Unprofitable](https://www.babypips.com/news/almost-80-percent-of-retail-traders-are-unprofitable)

### 18.2 Tasa de error por componente

#### MACD (señal de timing)

| Métrica | Valor | Condición | Fuente |
|---------|-------|-----------|--------|
| Win rate standalone | ~50-55% | Todas las condiciones | [Quantified Strategies](https://www.quantifiedstrategies.com/what-is-the-accuracy-of-macd-trading-strategies/) |
| Win rate en trending | 65-80% | Solo mercado en tendencia | [LuxAlgo](https://www.luxalgo.com/blog/macd-crossovers-in-trending-vs-ranging-markets/) |
| Win rate en ranging | 40-50% | Mercado lateral | [LuxAlgo](https://www.luxalgo.com/blog/macd-crossovers-in-trending-vs-ranging-markets/) |
| **False positive rate en ranging** | **60-70%** | Whipsaws frecuentes | [LuxAlgo](https://www.luxalgo.com/blog/macd-crossovers-in-trending-vs-ranging-markets/) |

**Test a gran escala:** 606,422 trades con MACD concluyeron que es un indicador "lagging" con valor limitado como señal standalone ([Liberated Stock Trader](https://www.liberatedstocktrader.com/macd-indicator/)). **Por esto lo usamos condicionado al régimen (trending only).**

#### RSI (filtro de momentum)

| Métrica | Valor | Fuente |
|---------|-------|--------|
| Accuracy standalone | ~62% | [Quantified Strategies](https://www.quantifiedstrategies.com/rsi-trading-strategy/) |
| Combinado con MA | ~78% | [Quantified Strategies](https://www.quantifiedstrategies.com/rsi-trading-strategy/) |
| **False signal rate** | **~38%** | [Quantified Strategies](https://www.quantifiedstrategies.com/rsi-trading-strategy/) |

**Modo de fallo crítico:** En tendencias fuertes, RSI puede quedarse en sobrecompra/sobreventa durante semanas, señalando "vender" mientras el precio sube.

#### MACD + RSI combinados (nuestra señal técnica)

| Métrica | Valor | Fuente |
|---------|-------|--------|
| Win rate combinado | 55-73% | [Chio 2022](https://arxiv.org/abs/2206.12282), [Quantified Strategies](https://www.quantifiedstrategies.com/macd-and-rsi-strategy/) |
| Win rate en backtest optimizado | 78-86% | [Chio 2022](https://arxiv.org/abs/2206.12282) — **PRECAUCIÓN: probablemente overfitted** |
| Expected win rate real (OOS, con costes) | **50-58%** | Ajuste conservador basado en edge decay |

**Nota:** El 78-86% de Chio (2022) es sobre equities US (no forex), en un período específico (2015-2021), con 235 trades — insuficiente para significancia estadística.

#### HMM Regime Detection

| Métrica | Valor | Fuente |
|---------|-------|--------|
| Returns out-of-sample | 1.1% - 7.5% anual | [Ernie Chan 2012](http://epchan.blogspot.com/2012/03/hidden-markov-model-applied-to-fx.html) |
| Sharpe ratio out-of-sample | 0.11 - 0.71 | [Ernie Chan 2012](http://epchan.blogspot.com/2012/03/hidden-markov-model-applied-to-fx.html) |
| Reducción de drawdown | ~50% vs buy-and-hold | [LSEG Dev](https://developers.lseg.com/en/article-catalog/article/market-regime-detection) |
| Lag en detección de transición | 1-5 días | Latente en la naturaleza del modelo |

**Principal valor:** No genera alpha por sí solo, pero **reduce drawdown** ~50% al filtrar períodos desfavorables.

#### FinBERT (sentiment de noticias)

| Métrica | Valor | Fuente |
|---------|-------|--------|
| Accuracy de clasificación | ~84-87% | [FinBERT Paper](https://github.com/ProsusAI/finBERT) |
| **Accuracy para predecir dirección de precio** | **Mucho menor** | Sentimiento ≠ dirección de precio |

**Distinción crítica:** 84% de accuracy en clasificar sentimiento NO significa 84% en predecir precio.

#### COT Reports

| Métrica | Valor | Fuente |
|---------|-------|--------|
| Poder predictivo en extremos | Estadísticamente significativo | [Bessembinder & Chan 1992](https://ideas.repec.org/a/oup/rfinst/v5y1992i4p637-67.html) |
| Poder predictivo en niveles normales | Débil a nulo | [Babypips COT Guide](https://www.babypips.com/learn/forex/the-cot-trading-strategy) |
| Señales útiles por año | 2-4 (solo en extremos) | Derivado de percentiles 52-week |

### 18.3 Edge compuesto estimado (v3)

```
Donchian breakout win rate (base):     ~45-48% (lower than MACD but with higher R:R — captures tails)
+ Régimen detection filter (ADX+DI):   +5-7% (eliminates 60-70% false positives in non-trending)
+ Macro direction alignment:           +2-3% (rate diff + macro composite filter)
+ Meta-labeling RF (1H):              +5-8% (Lopez de Prado: +15-30% Sharpe, translates to ~5-8% win rate)
+ VRP cross-asset signal:             +1-3% (R²=17% for EUR/USD, Della Corte 2021)
+ Month-end flow overlay:             +0-1% (structural, small but consistent)
+ LLM classification (not debate):    +0-2% (CB tone deltas as data source)
- Transaction costs:                  -2-3% drag anual (higher for Strategy C: -3-5%)
                                       ─────────
Win rate estimado neto (portfolio):    ~52-57% (with 30% haircut applied: ~48-53%)
Con risk:reward de 1:2:                Profit factor ~1.3-1.7 (haircutted: ~1.1-1.4)
```

**Key v3 insight:** Donchian has LOWER base win rate than MACD (~45% vs ~53%) but HIGHER payoff ratio (captures full tails, not just momentum). Combined with meta-labeling and VRP, the risk-adjusted return is higher.

### 18.4 Expectativas realistas

| Métrica | Optimista (top 10%) | Realista (mediana) | Pesimista (bottom 50%) |
|---------|--------------------|--------------------|----------------------|
| **Win rate** | 58-62% | 50-55% | 42-48% |
| **Return anual bruto** | 10-20% | 3-8% | Negativo |
| **Return anual neto (con costes)** | 7-15% | 0-5% | -5% a -15% |
| **Max drawdown** | 10-15% | 20-30% | 30-50%+ |
| **Sharpe ratio (neto)** | 0.8-1.5 | 0.3-0.7 | Negativo |
| **Probabilidad de ser rentable a 1 año** | ~25-30% | — | — |

**Fuentes:** [QuantStart: Sharpe Ratio](https://www.quantstart.com/articles/Sharpe-Ratio-for-Algorithmic-Trading-Performance-Measurement/), [Bailey & Lopez de Prado: Deflated Sharpe](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551), [Maven Securities: Alpha Decay](https://mavensecurities.com/alpha-decay-what-does-it-look-like-and-what-does-it-mean-for-systematic-traders/)

### 18.5 Costes de transacción

| Condición | Spread | Slippage | Coste total/trade |
|-----------|--------|----------|-------------------|
| Normal (London-NY overlap) | 0.1-0.3 pips | 0.1-0.5 pips | ~0.5-1 pip |
| Off-hours (Asian session) | 0.5-1.5 pips | 0.3-1 pip | ~1-2.5 pips |
| Durante noticias (NFP, ECB) | 3-20 pips | 5-50 pips | ~10-70 pips |

```
75 trades/año × 1.5 pips coste medio = 112.5 pips/año de drag
Umbral mínimo: el sistema debe generar >150 pips/año solo para cubrir costes.
```

**Fuente:** [ResearchGate: Impact of Transaction Costs](https://www.researchgate.net/publication/384458498_The_impact_of_transactions_costs_and_slippage_on_algorithmic_trading_performance)

### 18.6 Edge decay

| Tipo de estrategia | Vida útil típica | Fuente |
|---|---|---|
| HFT | Días a semanas | [Maven Securities](https://mavensecurities.com/alpha-decay-what-does-it-look-like-and-what-does-it-mean-for-systematic-traders/) |
| Momentum algos | 3-6 meses | [Maven Securities](https://mavensecurities.com/alpha-decay-what-does-it-look-like-and-what-does-it-mean-for-systematic-traders/) |
| **Swing systems (nosotros)** | **6-18 meses** | [Medium: Alpha Decay](https://turmanaube.medium.com/the-truth-about-automated-forex-strategies-alpha-decay-and-the-hunt-for-the-edge-d7782f4a3acd) |
| Macro/fundamental | 1-3 años | [MicroAlphas](https://microalphas.com/signal-decay-patterns/) |

**Hsu, Taylor & Wang (2016):** 21,000+ reglas técnicas, 30 monedas, 45 años → profitabilidad en declive secular ([SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2765673)).

**Implicación:** Recalibración trimestral del HMM y re-evaluación semestral de pesos de componentes obligatoria.

### 18.7 LLMs en trading — evidencia actual

- **StockBench (2025):** "Most LLM agents struggle to outperform the simple buy-and-hold baseline." Sesgo alcista sistemático ([arXiv:2510.02209](https://arxiv.org/abs/2510.02209))
- **Zero evidencia publicada** de LLM-based forex trading generando retornos consistentes con dinero real
- **Por esto el LLM nunca invierte señales** — solo modula confianza ±20%

### 18.8 Dónde está nuestro edge potencial (v3)

| Factor | Justificación |
|--------|---------------|
| **Portfolio de 3 estrategias no correlacionadas** | Barbell (trend + mean-reversion + event) con correlación -0.05. Sharpe +24% vs single strategy. |
| **Donchian + meta-labeling (trained RF)** | Structural breakout + systematic entry filter. No es la señal de retail. |
| **Variance Risk Premium** | R² = 17% para EUR/USD (Della Corte 2021). Cross-asset signal que nadie en retail implementa. |
| **FOMC-RoBERTa local** | CB classification gratis, 10-30ms, sin dovish bias. Alimenta engine determinista. |
| **Month-end rebalancing flows** | Structural flows predecibles. Conocido en macro HF, inexistente en retail. |
| **6-layer position sizing + CPPI** | Complejidad en sizing, no en señales. CPPI graduated evita cliff effect. |
| **Disciplina de ejecución** | Eliminación del factor #1 de pérdidas retail: decisiones emocionales |
| **Gold-standard backtesting** | DSR ≥ 0.95, PBO < 0.50, 30% haircut. Nos dice si debemos continuar o parar. |
| **SHAP feature importance** | Descubre qué inputs realmente importan. Reduce overfitting. Free. |

---

## 19. Validation Protocol

### 19.1 Significancia estadística requerida

| Win rate real | Trades necesarios (95% confianza) | Tiempo a 75 trades/año |
|---------------|----------------------------------|----------------------|
| 60% | ~100 trades | **1.3 años** |
| 57% | ~196 trades | **2.6 años** |
| 55% | ~400 trades | **5.3 años** |
| 53% | ~1,100 trades | **14.7 años** |

**Fuentes:** [Statistical Significance in Backtesting](https://medium.com/@trading.dude/how-many-trades-are-enough-a-guide-to-statistical-significance-in-backtesting-093c2eac6f05), [Deflated Sharpe Ratio](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551)

### 19.2 Métodos de validación acelerada

1. **Walk-Forward Analysis (WFA):** 10 años de datos, 6-8 ventanas. Optimizar en in-sample, testear en OOS. Profitable en >70% de ventanas = señal de edge. ([QuantInsti](https://blog.quantinsti.com/walk-forward-optimization-introduction/))
2. **Monte Carlo Permutation Test:** Shufflear orden de trades 1,000+ veces. Sharpe por encima del percentil 95 = evidencia de edge (p < 0.05). ([Build Alpha](https://www.buildalpha.com/monte-carlo-simulation/))
3. **Deflated Sharpe Ratio:** Corregir por configuraciones probadas. 30 variantes con mejor Sharpe 1.2 → DSR ~0.6. ([Bailey & Lopez de Prado](https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf))

### 19.3 Phase 1: Backtest (Semanas 1-4)

| Test | Criterio de paso | Criterio de fallo |
|------|-----------------|-------------------|
| Walk-Forward Analysis (8 ventanas, 2015-2025) | Profitable en ≥6/8 ventanas OOS | Profitable en <5/8 ventanas |
| Sharpe Ratio (OOS, post-costes) | ≥ 0.5 | < 0.3 |
| Deflated Sharpe Ratio | ≥ 0.3 (con 30 trials max) | < 0.2 |
| Max Drawdown | < 25% | > 35% |
| Profit Factor | ≥ 1.3 | < 1.1 |
| Min trades en backtest | > 300 | < 200 |
| Monte Carlo p-value | < 0.05 | > 0.10 |

**Si falla Phase 1:** STOP. Rediseñar la estrategia o abandonar el proyecto.

### 19.4 Phase 2: Paper Trading (Meses 1-6)

| Test | Criterio de paso | Criterio de fallo |
|------|-----------------|-------------------|
| Sharpe ratio (6 meses, ≥35 trades) | > 0.0 | < -0.5 |
| Resultado dentro del 80% del backtest | Sí | Desviación > 50% |
| Max drawdown | < 20% | > 30% |
| Win rate | > 48% | < 42% |
| Todas las reglas de risk ejecutadas | 100% | Cualquier violación |

**Si falla Phase 2:** STOP. Investigar por qué difiere del backtest.

### 19.5 Phase 3: Paper Trading extendido (Meses 7-12)

| Test | Criterio de paso | Criterio de fallo |
|------|-----------------|-------------------|
| Sharpe ratio (12 meses, ≥70 trades) | > 0.3 | < 0.0 |
| Resultado acumulado | Positivo | Negativo |
| Drawdown máximo | < 25% | > 35% |
| Coste LLM mensual | < $50 | > $100 sin mejora |

**Solo si pasa Phase 3** considerar dinero real, y solo con **micro-lotes** (mínimo capital posible).

### 19.6 Criterio de parada temprana

Si después de 6 meses de paper trading (>35 trades), el sistema tiene Sharpe < 0.0, hay >80% de probabilidad de que el edge real sea insuficiente. **En ese caso, detener el proyecto de trading y mantener solo como herramienta de análisis.**

---

## 20. Success Metrics

### Phase 2 (Backtest)
- [ ] Sharpe > 0.5 on 2015-2025 OOS data (adjusted from 1.0 — see section 18.4)
- [ ] Max drawdown < 25%
- [ ] Win rate > 48%
- [ ] At least 50 trades/year generated
- [ ] Walk-Forward profitable in ≥6/8 windows
- [ ] Monte Carlo p-value < 0.05

### Phase 4 (Paper Trading)
- [ ] 100% signal delivery reliability (no missed cycles)
- [ ] All trades have complete audit trail
- [ ] Risk rules never violated
- [ ] Average signal generation time < 60 seconds
- [ ] Sharpe > 0.0 after 6 months

### Phase 5 (Evaluation)
- [ ] Paper trading results within 80% of backtest Sharpe
- [ ] LLM modulation improves outcomes vs deterministic-only
- [ ] Memory recall provides relevant past situations >50% of the time
- [ ] Total API costs < $50/month
- [ ] 12-month paper Sharpe > 0.3

---

## 21. References

### Academic Papers

1. Xiao et al. (2024). "TradingAgents: Multi-Agents LLM Financial Trading Framework." arXiv:2412.20138
2. Yu et al. (2024). "FinCon: A Synthesized LLM Multi-Agent System with Conceptual Verbal Reinforcement." NeurIPS 2024. arXiv:2407.06567
3. Li et al. (2025). "HedgeAgents: A Balanced-aware Multi-agent Financial Trading System." The Web Conference 2025. arXiv:2502.13165
4. Papadakis et al. (2025). "ATLAS: Adaptive Trading with LLM AgentS." arXiv:2510.15949
5. Engel & Hamilton (1990). "Long Swings in the Dollar." American Economic Review 80(4).
6. Meese & Rogoff (1983). "Empirical Exchange Rate Models of the Seventies." Journal of International Economics.
7. Hsu, Taylor & Wang (2016). "Technical Trading: Is it Still Beating the Foreign Exchange Market?" Journal of International Economics.
8. Brunnermeier et al. (2008). "Carry Trades and Currency Crashes." NBER Macroeconomics Annual.
9. Chio (2022). "A comparative study of the MACD-base trading strategies." arXiv:2206.12282.
10. Yazdi & Lashkari (2013). "Technical analysis of Forex by MACD Indicator." ResearchGate.
11. Bessembinder & Chan (1992). "Time-Varying Risk Premia and Forecastable Returns." JFE.
12. Ding et al. (2024). "EUR/USD Exchange Rate Forecasting Based on Information Fusion with LLMs and Deep Learning." arXiv:2408.13214.
13. Guyard & Deriaz (2024). "Predicting Foreign Exchange EUR/USD Direction Using Machine Learning." ACM MLMI 2024.
14. Ding et al. (2024). "Large Language Model Agent in Financial Trading: A Survey." arXiv:2408.06361.
15. Charles University (2024). "Forex Market Regime Estimation via Hidden Markov Models." Thesis.
16. Su (2023). "Analysis of the Bollinger Band Mean Regression Trading Strategy." Atlantis Press.

### v2 Papers (first extreme evaluation)

17. Krohn, Mueller & Whelan (2024). "Foreign Exchange Fixings and Returns around the Clock." *Journal of Finance* 79(1).
18. Breedon & Ranaldo (2013). "Intraday Patterns in FX Returns and Order Flow." *Journal of Money, Credit and Banking*.
19. Conrad & Lamla (2010). "High-Frequency EUR-USD Response to ECB Communication." *JMCB* 42(7).
20. Moskowitz, Ooi & Pedersen (2012). "Time Series Momentum." *Journal of Financial Economics*.
21. Lopez de Prado (2018). *Advances in Financial Machine Learning*. Wiley. (meta-labeling, CPCV)
22. Fortes & Le Guenedal (2021). "Tracking ECB's Communication." SSRN:3791244.
23. BIS Working Paper 1215. "CB-LMs: Language Models for Central Banking."
24. ECB Working Paper 3063. "Enhancing GDP Nowcasts with ChatGPT Text Sentiment."
25. Andersen, Bollerslev, Diebold & Vega (2003). "Micro Effects of Macro Announcements." *AER* 93(1).
26. Yamada & Ito (2022). "Price Discovery and Liquidity Recovery." *Journal of Int'l Money and Finance*.
27. Hansen & McMahon (2016). "Shocking Language." *Journal of International Economics*.
28. Mantion et al. (2024). "ChatGPT Dovish Bias in FOMC Classification." SSRN:4769112.
29. Della Corte, Kozhan & Neuberger (2021). "Cross-Section of Currency Volatility Premia." *JFE*.
30. Hurst, Ooi & Pedersen (2017). "A Century of Evidence on Trend-Following." AQR Working Paper.
31. Clenow (2019). *Trading Evolved*. Multi-strategy portfolio construction.
32. Burnside et al. (2008). "Do Peso Problems Explain Returns to the Carry Trade?" *NBER*.
33. Ben-David & Hirshleifer (2018). "Uninformative Feedback in Retail Forex." *NBER* WP 22146.
34. Ito & Hashimoto (2006). "Intra-Day Seasonality in FX Markets." *Journal of Japanese & Int'l Economies*.
35. IMF WP 2025/109. "From Text to Quantified Insights: LLM Analysis of Central Bank Communication."

### v3 Papers (second extreme evaluation)

36. Della Corte, Kozhan & Neuberger (2021). "The Cross-Section of Currency Volatility Premia." *JFE*. VRP for FX, R² up to 17%.
37. Ornelas (BCB WP 454). "FX Options and the Volatility Risk Premium." Central Bank of Brazil.
38. Londono & Zhou (2017). "Variance Risk Premiums and the Forward Premium Puzzle." *JFE*.
39. Black & Perold (1992). "Theory of Constant Proportion Portfolio Insurance." *Journal of Economic Dynamics and Control*. CPPI original paper.
40. Cappe (2009). "Online EM Algorithm for Latent Data Models." *JRSS-B*. Online HMM algorithm.
41. Harvey, Liu & Zhu (2016). "…and the Cross-Section of Expected Returns." *Review of Financial Studies*. Multiple testing problem, >50% of strategies fail OOS.
42. Bailey, Borwein, Lopez de Prado & Zhu (2017). "The Probability of Backtest Overfitting." *Journal of Computational Finance*. CSCV and PBO methodology.
43. Preis, Moat & Stanley (2013). "Quantifying Trading Behavior Using Google Trends." *Scientific Reports*.
44. Wilder (1978). *New Concepts in Technical Trading Systems*. ADX, DI+, DI- original work.
45. Bollinger (2001). *Bollinger on Bollinger Bands*. BB Width for volatility regime.
46. Thorp (2008). "The Kelly Criterion in Blackjack, Sports Betting and the Stock Market." In *Handbook of Asset and Liability Management*.

### Tools & Libraries (v3)

47. FOMC-RoBERTa: `gtfintechlab/FOMC-RoBERTa` — Pre-trained for FOMC statement classification.
48. Fin-E5: Financial-specific sentence embeddings for similarity search.
49. FAISS: Facebook AI Similarity Search — free, local, fast vector search.
50. ALFRED: Archival FRED — `alfred.stlouisfed.org` — macro data with historical vintages.
51. Dukascopy: Free historical tick data — `dukascopy.com/swiss/english/marketwatch/historical/`.
52. SHAP: `shap` Python library — Shapley values for feature importance.

### API Documentation

- OANDA v20 REST API: https://developer.oanda.com/rest-live-v20/introduction/
- FRED API: https://fred.stlouisfed.org/docs/api/fred/
- ECB Data API: https://data.ecb.europa.eu/help/api/data
- Finnhub API: https://finnhub.io/docs/api
- CFTC Socrata API: https://dev.socrata.com/foundry/publicreporting.cftc.gov/6dca-aqww
- Nasdaq Data Link: https://data.nasdaq.com/
- Myfxbook API: https://www.myfxbook.com/api
- Massive.com: https://massive.com/docs/rest/forex/overview
