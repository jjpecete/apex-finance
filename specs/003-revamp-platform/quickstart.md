# Quickstart: APEX EUR/USD Trading Platform

**Branch**: `003-revamp-platform` | **Date**: 2026-03-04 | **Spec**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

## Prerequisites

- **Python 3.12+**
- **Docker & docker-compose** (for PostgreSQL 16+)
- **OANDA practice account** (API key + account ID) -- [create one here](https://www.oanda.com/apply/demo)
- **FRED API key** -- [register here](https://fred.stlouisfed.org/docs/api/api_key.html)
- **Finnhub API key** -- [register here](https://finnhub.io/register)
- **~2 GB disk space** for ML models (FOMC-RoBERTa, FinBERT, Fin-E5 -- downloaded on first run via `transformers` / `sentence-transformers`)

## Setup

### 1. Clone and install

```bash
git clone <repo>
cd apex
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Environment variables

Create a `.env` file in the project root:

```env
OANDA_API_KEY=your-practice-api-key
OANDA_ACCOUNT_ID=your-practice-account-id
DATABASE_URL=postgresql://apex:apex@localhost:5432/apex
FRED_API_KEY=your-fred-api-key
FINNHUB_API_KEY=your-finnhub-api-key
```

### 3. Start PostgreSQL

```bash
docker-compose up -d postgres
```

### 4. Run database migrations

```bash
alembic upgrade head
```

### 5. Download ML models (first time only)

```bash
apex setup models
```

This downloads FOMC-RoBERTa, FinBERT, and Fin-E5 (~2 GB total). Subsequent runs use the local cache.

## Running

| Command | Description |
|---------|-------------|
| `apex run` | Start scheduler (4H scheduled + event-driven cycles) |
| `apex run --once` | Run a single analysis cycle and exit |
| `apex signal list` | View pending signals |
| `apex signal approve <id>` | Approve a signal for execution |
| `apex status` | Show portfolio status and risk metrics |

## Development

```bash
# Run tests
pytest

# Run tests with coverage
pytest --cov=src --cov-report=term-missing

# Lint
ruff check src/ tests/

# Type check
mypy --strict src/

# Format
ruff format src/ tests/
```

## Backtest

```bash
# 1. Download Dukascopy historical data
apex backtest download --start 2010 --end 2025

# 2. Run strategy backtest
apex backtest run --strategy all

# 3. Run statistical validation (DSR, PBO, Monte Carlo)
apex backtest validate
```

## Project Structure

Seven expert agent domains under `src/`, with inter-agent contracts defined as Python Protocols in `src/interfaces/`:

```
src/
├── config/          # YAML configs, .env loading, Pydantic settings
├── interfaces/      # Python Protocols (data, signals, strategies, risk, llm, execution, backtest)
├── data/            # Data Agent: ORM models, repository, indicators, surprise, cross-asset
├── clients/         # Data Agent: OANDA, FRED/ALFRED, Finnhub, Dukascopy, CME clients
├── signals/         # Signal Agent: signal generation orchestrator
├── regime/          # Signal Agent: ADX + HMM regime detection
├── meta_labeling/   # Signal Agent: triple-barrier labeling, Random Forest, SHAP
├── strategies/      # Strategy Agent: trend-following (A), mean-reversion (B), event-driven (C)
├── risk/            # Risk Agent: 6-layer position sizing, CPPI, correlation breaker
├── llm/             # LLM Agent: FOMC-RoBERTa, FinBERT, Fin-E5/FAISS, confidence modulation
├── memory/          # LLM Agent: BM25 text memory, FAISS vector memory
├── execution/       # Execution Agent: order management, trade tracking, post-trade reflection
├── backtest/        # Backtest Agent: walk-forward engine, DSR/PBO/MC validation, cost model
├── cli/             # Click CLI entry point and command groups
└── scheduler/       # APScheduler job definitions

tests/               # unit/, integration/, backtest/ mirrors
config/              # default.yaml, logging.yaml, docker-compose.yaml
alembic/             # Database migration versions
```

See [plan.md](./plan.md) for the full file-level breakdown.
