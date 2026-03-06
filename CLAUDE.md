# APEX Development Guidelines

Auto-generated from feature plans. Last updated: 2026-03-04

## Active Technologies
- Python 3.12+ + FastAPI ≥0.135.0, uvicorn ≥0.34.0, twelvedata ≥1.2.28, APScheduler 3.11.x (existing), SQLAlchemy 2.x (existing), Pydantic v2 (existing), httpx (existing) (004-platform-api)
- PostgreSQL 16+ (existing, via SQLAlchemy ORM + Alembic migrations) (004-platform-api)
- TypeScript 5.x + React 19 (frontend), Python 3.12+ (backend additions) + React 19, Vite 6, TradingView Lightweight Charts, shadcn/ui, Tailwind CSS 4, TanStack Query, Zustand, Lucide Icons (005-command-center-dashboard)
- N/A (frontend reads from existing PostgreSQL via REST API) (005-command-center-dashboard)

- Python 3.12+ + LangGraph, SQLAlchemy 2.x, oandapyV20, pandas-ta, hmmlearn, scikit-learn, shap, transformers (FOMC-RoBERTa, FinBERT), sentence-transformers (Fin-E5), faiss-cpu, rank-bm25, APScheduler, click (CLI) (003-revamp-platform)
- PostgreSQL 16+ (standard)
- Docker + docker-compose

## Project Structure

```text
src/
├── config/          # YAML configs, .env loading
├── interfaces/      # Python Protocols (inter-agent contracts)
├── data/            # Data Agent: ORM models, repository, indicators
├── clients/         # Data Agent: OANDA, FRED/ALFRED, Finnhub, Dukascopy, CME
├── signals/         # Signal Agent: signal generation orchestrator
├── regime/          # Signal Agent: ADX+DI+BB Width primary, Online HMM secondary
├── meta_labeling/   # Signal Agent: triple-barrier RF, SHAP analysis
├── strategies/      # Strategy Agent: A (trend), B (mean-rev), C (event)
├── risk/            # Risk Agent: 6-layer sizing, CPPI, correlation breaker
├── llm/             # LLM Agent: FOMC-RoBERTa, FinBERT, Fin-E5+FAISS, self-consistency
├── memory/          # LLM Agent: BM25 text + FAISS vectors
├── execution/       # Execution Agent: OANDA orders, trade tracking
├── backtest/        # Backtest Agent: WFA, DSR/PBO/MC validation
├── cli/             # CLI interface (click)
└── scheduler/       # APScheduler jobs
tests/
├── unit/
├── integration/
└── backtest/
config/
alembic/
```

## Commands

```bash
# Testing
pytest
pytest --cov=src --cov-report=term-missing

# Linting & type checking
ruff check src/ tests/
ruff format src/ tests/
mypy --strict src/

# Database
alembic upgrade head

# Run
apex run          # Start scheduler
apex run --once   # Single analysis cycle
apex status       # Portfolio status
```

## Code Style

- Python 3.12+: Type hints mandatory (mypy --strict)
- Functions < 50 lines, classes < 300, files < 500
- No global mutable state, no print(), no * imports, no bare except
- Max 3 levels of nesting
- Self-documenting names: `calculate_vrp_zscore()` not `calc()`
- Deps flow: data → signals → strategies → risk → execution (never reverse)

## Architecture Rules

- **TDD mandatory**: Red → Green → Refactor. Tests BEFORE implementation.
- **7 agent domains** with clear boundaries — communicate via Protocols in `src/interfaces/`
- **Deterministic core**: Same input → same output for all quantitative code
- **LLM ±15% max**: Never inverts signal direction
- **Config over code**: YAML for params (with academic sources), .env for secrets
- **Structured JSON logging**: DEBUG=calculations, INFO=signals/trades, WARNING=risk, ERROR=failures

## Commit Convention

```
type(scope): description
Types: feat, fix, refactor, test, docs, chore, perf
Scopes: data, signals, strategies, risk, llm, execution, backtest, infra
```

## Recent Changes
- 005-command-center-dashboard: Added TypeScript 5.x + React 19 (frontend), Python 3.12+ (backend additions) + React 19, Vite 6, TradingView Lightweight Charts, shadcn/ui, Tailwind CSS 4, TanStack Query, Zustand, Lucide Icons
- 004-platform-api: Added Python 3.12+ + FastAPI ≥0.135.0, uvicorn ≥0.34.0, twelvedata ≥1.2.28, APScheduler 3.11.x (existing), SQLAlchemy 2.x (existing), Pydantic v2 (existing), httpx (existing)

- 003-revamp-platform: Full platform implementation plan generated

<!-- MANUAL ADDITIONS START -->
<!-- MANUAL ADDITIONS END -->
