# Quickstart: APEX Command Center Dashboard

## Prerequisites

- Node.js 20+ and npm/pnpm
- APEX backend running on `http://localhost:8000` (with data)
- Python 3.12+ with `uv` (for backend additions)

## Setup

```bash
# 1. Backend should already be running
uv run uvicorn src.api.app:create_app --factory --host 0.0.0.0 --port 8000

# 2. Initialize frontend
cd frontend
npm install          # or pnpm install
npm run dev          # starts Vite dev server on http://localhost:5173
```

## Verify Integration

```bash
# Backend health check
curl http://localhost:8000/api/health

# Frontend should load at http://localhost:5173
# It will connect to the backend at http://localhost:8000
```

## Scenario 1: View Dashboard Overview (US1)

1. Open `http://localhost:5173` in browser
2. Verify portfolio card shows: balance $100,000, NAV, drawdown 0%
3. Verify regime badge shows current regime (e.g., UNCERTAIN)
4. Verify signals panel shows list (may be empty)

## Scenario 2: View Charts (US2)

1. Navigate to chart section
2. Verify EUR/USD candlestick chart renders
3. Toggle H1/H4/D timeframes
4. Enable Bollinger Bands, RSI, MACD indicators

## Scenario 3: View Macro & Calendar (US3)

1. View macro panel: Fed 3.64%, ECB 2.00%, diff 1.64%
2. View calendar: events for current week with impact levels
3. Filter calendar to "High" impact only
4. View news feed with sentiment scores

## Scenario 4: Trigger Pipeline (US5)

1. Click "Run Pipeline" button
2. Verify loading state shows
3. After ~10s, verify results appear (signals count, duration)
4. View pipeline flow panel showing all 7 stages

## Scenario 5: View LLM Intelligence (US6)

1. After pipeline runs, check LLM panel
2. Verify FinBERT headline breakdown (if headlines available)
3. Verify self-consistency status
4. Verify confidence modulation details (if signal was generated)

## Development Workflow

```bash
# Run frontend tests
cd frontend
npm run test         # Vitest

# Run backend tests (for new endpoints)
cd ..
uv run pytest tests/unit/test_api_llm.py tests/unit/test_api_pipeline.py -v

# Type check frontend
cd frontend
npm run typecheck    # tsc --noEmit

# Lint frontend
npm run lint         # eslint

# Build for production
npm run build        # outputs to frontend/dist/
```

## Environment Variables

```bash
# frontend/.env
VITE_API_BASE_URL=http://localhost:8000   # Backend URL
VITE_POLLING_INTERVAL_FAST=10000          # Portfolio/signals (ms)
VITE_POLLING_INTERVAL_MEDIUM=30000        # Regime/indicators (ms)
VITE_POLLING_INTERVAL_SLOW=60000          # Macro/news/sentiment (ms)
```
