# Implementation Plan: APEX Multi-Agent EUR/USD Trading Platform

**Branch**: `003-revamp-platform` | **Date**: 2026-03-04 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/003-revamp-platform/spec.md`

## Summary

Build a multi-strategy regime-aware portfolio trading platform for EUR/USD with 3 concurrent strategies (trend-following, mean-reversion, event-driven), hybrid deterministic + LLM architecture, 6-layer position sizing, and gold-standard backtesting. The system uses a CLI interface, executes on OANDA paper trading, and enforces CPPI graduated drawdown control. All quantitative logic is deterministic; LLMs serve only as structured data sources (CB classification, sentiment, similarity search) with max ±15% confidence modulation.

## Technical Context

**Language/Version**: Python 3.12+
**Primary Dependencies**: LangGraph, SQLAlchemy 2.x, oandapyV20, pandas-ta, hmmlearn, scikit-learn, shap, transformers (FOMC-RoBERTa, FinBERT), sentence-transformers (Fin-E5), faiss-cpu, rank-bm25, APScheduler, click (CLI)
**Storage**: PostgreSQL 16+ (standard, not TimescaleDB — volume doesn't justify it)
**Testing**: pytest + pytest-cov, ruff (lint + format), mypy --strict
**Target Platform**: Linux/macOS server (Docker + docker-compose)
**Project Type**: CLI application with background scheduler
**Performance Goals**: Signal generation < 20s (scheduled), < 15s (event-driven). CB classification < 30s.
**Constraints**: Max 1.5% capital risk per trade. Aggregate open risk ≤ 3%. LLM cost < $50/month. No global mutable state. Structured JSON logging.
**Scale/Scope**: Single user, single pair (EUR/USD), 3 strategies, ~190-280 trades/year, paper trading only.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | Status | Evidence |
|---|-----------|--------|----------|
| I | Hybrid Architecture (Deterministic + LLM) | PASS | All indicators, regime detection, position sizing, risk rules are deterministic. LLMs only classify/embed/modulate ±15%. FR-014 enforces this. |
| II | Portfolio-First Design | PASS | 3 independent strategies with own risk budgets. Cross-strategy coordination (correlation breaker, portfolio vol) is a separate Risk layer. Constitution Principle II satisfied. |
| III | Test-First Development (NON-NEGOTIABLE) | PASS | TDD ceremony enforced per task. ≥80% coverage. pytest + fixtures for all API integrations. Backtest-style tests for strategies. |
| IV | Clean Code & Single Responsibility | PASS | Functions < 50 lines, classes < 300, files < 500. Unidirectional deps: data → signals → strategies → risk → execution. Type hints mandatory. |
| V | Expert Agent Domains | PASS | 7 domains mapped: Data (src/data/, src/clients/), Signal (src/signals/, src/regime/, src/meta_labeling/), Strategy (src/strategies/), Risk (src/risk/), LLM (src/llm/, src/memory/), Execution (src/execution/), Backtest (src/backtest/). Interfaces in src/interfaces/. |
| VI | Data Integrity & Bias Prevention | PASS | Dukascopy for price, ALFRED for macro (vintage-correct). Online HMM (Cappe 2009). Transaction costs: normal 1 pip, off-hours 2.5, event 10-30. 30% haircut. DSR/PBO/MC validation. |
| VII | Observability & Audit Trail | PASS | FR-013: every signal persisted with all inputs/scores. Every LLM call logged (model, hash, tokens, latency, cost). JSON structured logging. Regime/CPPI/correlation events emit distinct logs. |
| VIII | Configuration Over Code | PASS | YAML for strategy params with academic sources documented. .env for secrets. No hardcoded tunable parameters. |
| IX | Incremental Delivery & Phased Rollout | PASS | 6-phase rollout from PRD v3. Phase 1 (Data) before Phase 2 (Strategy A). Strategies parallelizable after Phase 1. Paper trading only after statistical validation passes. |
| X | Security & Secrets Management | PASS | API keys in .env (gitignored). OANDA practice isolated from future live. Parameterized DB connections. No secrets in code. |

**Gate result: ALL PASS. Proceed to Phase 0.**

## Project Structure

### Documentation (this feature)

```text
specs/003-revamp-platform/
├── spec.md              # Feature specification (done)
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
│   ├── oanda_client.md
│   ├── signal_engine.md
│   └── cli_interface.md
├── checklists/
│   └── requirements.md  # Spec quality checklist (done)
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
src/
├── __init__.py
├── config/                    # YAML configs, .env loading
│   ├── __init__.py
│   ├── settings.py            # Pydantic settings from YAML + env
│   └── strategies/            # Per-strategy YAML configs
│       ├── strategy_a.yaml
│       ├── strategy_b.yaml
│       └── strategy_c.yaml
├── interfaces/                # Python Protocols (inter-agent contracts)
│   ├── __init__.py
│   ├── data.py                # DataProvider, IndicatorCalculator
│   ├── signals.py             # RegimeDetector, SignalGenerator
│   ├── strategies.py          # Strategy protocol
│   ├── risk.py                # PositionSizer, RiskManager
│   ├── llm.py                 # CBClassifier, SentimentAnalyzer, SimilarityFinder
│   ├── execution.py           # OrderExecutor, TradeTracker
│   └── backtest.py            # BacktestRunner, StatisticalValidator
├── data/                      # Data Agent domain
│   ├── __init__.py
│   ├── models.py              # SQLAlchemy ORM models
│   ├── repository.py          # DB access layer
│   ├── indicators.py          # Deterministic indicator calculations
│   ├── surprise.py            # Economic surprise calculator
│   ├── cross_asset.py         # VRP, month-end flows, EM stress
│   └── migrations/            # Alembic migrations
├── clients/                   # Data Agent domain — external API clients
│   ├── __init__.py
│   ├── oanda.py               # OANDA v20 API client
│   ├── fred.py                # FRED/ALFRED API client
│   ├── finnhub.py             # Finnhub calendar/news client
│   ├── dukascopy.py           # Dukascopy historical data loader
│   ├── cme.py                 # CME/Nasdaq Data Link options data
│   ├── ecb.py                 # ECB SDW API client (rates, yields, HICP)
│   ├── cot.py                 # CFTC COT report client via Socrata API
│   └── myfxbook.py            # Myfxbook retail sentiment client
├── signals/                   # Signal Agent domain
│   ├── __init__.py
│   └── generator.py           # Signal generation orchestrator
├── regime/                    # Signal Agent domain
│   ├── __init__.py
│   ├── adx_detector.py        # ADX + DI + BB Width (primary)
│   └── hmm_detector.py        # Online HMM (secondary)
├── meta_labeling/             # Signal Agent domain
│   ├── __init__.py
│   ├── labeler.py             # Triple-barrier labeling
│   ├── model.py               # Random Forest training/prediction
│   └── shap_analysis.py       # SHAP feature importance
├── strategies/                # Strategy Agent domain
│   ├── __init__.py
│   ├── base.py                # Base Strategy protocol implementation
│   ├── trend_following.py     # Strategy A: Donchian + ADX + macro + COT
│   ├── mean_reversion.py      # Strategy B: BB + RSI + Stoch + macro
│   └── event_driven.py        # Strategy C: surprise + CB + similarity
├── risk/                      # Risk Agent domain
│   ├── __init__.py
│   ├── position_sizer.py      # 6-layer position sizing
│   ├── cppi.py                # CPPI graduated drawdown control
│   ├── correlation.py         # Correlation circuit breaker + PCA
│   └── portfolio.py           # Portfolio state management
├── llm/                       # LLM Agent domain
│   ├── __init__.py
│   ├── cb_classifier.py       # FOMC-RoBERTa wrapper
│   ├── sentiment.py           # FinBERT wrapper
│   ├── similarity.py          # Fin-E5 + FAISS wrapper
│   ├── self_consistency.py    # Self-consistency classification
│   ├── confidence.py          # Confidence modulation (±15%)
│   └── orchestrator.py        # LangGraph workflow
├── memory/                    # LLM Agent domain
│   ├── __init__.py
│   ├── bm25_store.py          # BM25 text memory (reflections)
│   └── faiss_store.py         # FAISS vector memory (patterns)
├── execution/                 # Execution Agent domain
│   ├── __init__.py
│   ├── order_manager.py       # Order placement + retry logic
│   ├── trade_tracker.py       # Trade lifecycle management
│   └── reflection.py          # Post-trade reflection trigger
├── backtest/                  # Backtest Agent domain
│   ├── __init__.py
│   ├── engine.py              # Backtest engine (walk-forward)
│   ├── validation.py          # DSR, PBO, Monte Carlo
│   ├── cost_model.py          # Transaction cost model
│   └── reporting.py           # Backtest result reports
├── cli/                       # CLI interface
│   ├── __init__.py
│   ├── app.py                 # Click CLI entry point
│   ├── commands/              # CLI command groups
│   │   ├── run.py             # Start scheduled/event loops
│   │   ├── signal.py          # View/approve/reject signals
│   │   ├── trade.py           # View open/closed trades
│   │   ├── backtest.py        # Run backtest commands
│   │   └── status.py          # Portfolio status, risk metrics
│   └── formatters.py          # Signal card, trade card formatters
└── scheduler/                 # Scheduling infrastructure
    ├── __init__.py
    └── jobs.py                # APScheduler job definitions

tests/
├── conftest.py                # Shared fixtures
├── fixtures/                  # Recorded API responses, historical data snapshots
│   ├── oanda/
│   ├── fred/
│   ├── finnhub/
│   └── historical/           # Data snapshots for backtest-style tests
├── unit/
│   ├── test_indicators.py
│   ├── test_regime.py
│   ├── test_strategies.py
│   ├── test_position_sizer.py
│   ├── test_cppi.py
│   ├── test_correlation.py
│   ├── test_surprise.py
│   ├── test_cross_asset.py
│   ├── test_cb_classifier.py
│   ├── test_self_consistency.py
│   └── test_cost_model.py
├── integration/
│   ├── test_oanda_client.py
│   ├── test_fred_client.py
│   ├── test_data_pipeline.py
│   └── test_signal_pipeline.py
└── backtest/
    ├── test_strategy_a.py
    ├── test_strategy_b.py
    ├── test_strategy_c.py
    └── test_validation.py

config/
├── default.yaml               # Default strategy parameters (with academic sources)
├── logging.yaml               # Structured JSON logging config
└── docker-compose.yaml        # PostgreSQL + app services

alembic/                       # Database migrations
├── alembic.ini
├── env.py
└── versions/
```

**Structure Decision**: Single-project CLI application organized by expert agent domain (Constitution Principle V). Each domain owns its directories. Inter-agent communication through Python Protocols in `src/interfaces/`. No web frontend — CLI only per clarification Q1.

## Complexity Tracking

> No constitution violations detected. Table empty.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| — | — | — |
