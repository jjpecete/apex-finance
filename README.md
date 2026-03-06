<a id="readme-top"></a>

<!-- PROJECT SHIELDS -->
[![Python][python-shield]][python-url]
[![FastAPI][fastapi-shield]][fastapi-url]
[![React][react-shield]][react-url]
[![PostgreSQL][postgres-shield]][postgres-url]
[![License][license-shield]][license-url]
[![LinkedIn][linkedin-shield]][linkedin-url]

<!-- PROJECT LOGO -->
<br />
<div align="center">
  <h1>APEX</h1>
  <p><strong>Multi-Agent EUR/USD Trading Platform</strong></p>
  <p>
    An intelligent trading system built on a multi-agent architecture that combines quantitative analysis, machine learning regime detection, NLP-driven sentiment analysis, and automated execution for EUR/USD forex trading.
  </p>
  <p>
    <a href="#getting-started"><strong>Get Started</strong></a>
    &middot;
    <a href="https://github.com/jjpecete/apex-finance/issues">Report Bug</a>
    &middot;
    <a href="https://github.com/jjpecete/apex-finance/issues">Request Feature</a>
  </p>
</div>

<!-- TABLE OF CONTENTS -->
<details>
  <summary>Table of Contents</summary>
  <ol>
    <li><a href="#about-the-project">About The Project</a></li>
    <li><a href="#architecture">Architecture</a></li>
    <li>
      <a href="#getting-started">Getting Started</a>
      <ul>
        <li><a href="#prerequisites">Prerequisites</a></li>
        <li><a href="#installation">Installation</a></li>
      </ul>
    </li>
    <li><a href="#usage">Usage</a></li>
    <li><a href="#command-center-dashboard">Command Center Dashboard</a></li>
    <li><a href="#roadmap">Roadmap</a></li>
    <li><a href="#contributing">Contributing</a></li>
    <li><a href="#license">License</a></li>
    <li><a href="#contact">Contact</a></li>
    <li><a href="#acknowledgments">Acknowledgments</a></li>
  </ol>
</details>

## About The Project

APEX is an end-to-end algorithmic trading platform designed for EUR/USD forex trading. It orchestrates **7 specialized agents** that work together through a LangGraph-based pipeline — from data ingestion and signal generation to risk management and order execution.

Key capabilities:

- **Multi-agent architecture** — Data, Signal, Strategy, Risk, LLM, Execution, and Backtest agents communicate via typed Protocol interfaces
- **Regime detection** — ADX+DI+Bollinger Band Width primary detector with Online HMM secondary confirmation
- **NLP sentiment analysis** — FOMC-RoBERTa and FinBERT models for central bank and market sentiment, with Fin-E5 + FAISS retrieval-augmented memory
- **Triple-barrier meta-labeling** — Random Forest classifier with SHAP explainability to filter signals
- **6-layer risk management** — Position sizing with CPPI overlay and correlation circuit breakers
- **Walk-forward backtesting** — Deflated Sharpe Ratio, Probability of Backtest Overfitting, and Monte Carlo validation
- **Real-time dashboard** — React 19 Command Center with TradingView charts, live portfolio monitoring, and signal visualization

### Built With

**Backend**

- [Python 3.12+](https://www.python.org/)
- [FastAPI](https://fastapi.tiangolo.com/) — REST API
- [SQLAlchemy 2.x](https://www.sqlalchemy.org/) + [Alembic](https://alembic.sqlalchemy.org/) — ORM & migrations
- [LangGraph](https://github.com/langchain-ai/langgraph) — Agent orchestration
- [APScheduler](https://apscheduler.readthedocs.io/) — Job scheduling
- [scikit-learn](https://scikit-learn.org/) / [hmmlearn](https://hmmlearn.readthedocs.io/) — ML models
- [Transformers](https://huggingface.co/docs/transformers/) — NLP (FOMC-RoBERTa, FinBERT)

**Frontend**

- [React 19](https://react.dev/) + [TypeScript 5.x](https://www.typescriptlang.org/)
- [Vite 6](https://vite.dev/) — Build tool
- [TradingView Lightweight Charts](https://tradingview.github.io/lightweight-charts/) — Financial charting
- [Tailwind CSS 4](https://tailwindcss.com/) + [shadcn/ui](https://ui.shadcn.com/)
- [TanStack Query](https://tanstack.com/query) + [Zustand](https://zustand.docs.pmnd.rs/)

**Infrastructure**

- [PostgreSQL 16+](https://www.postgresql.org/)
- [Docker](https://www.docker.com/)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Command Center (React)                │
│          TradingView Charts · Portfolio · Signals        │
└───────────────────────┬─────────────────────────────────┘
                        │ REST API
┌───────────────────────┴─────────────────────────────────┐
│                    FastAPI Gateway                       │
└───────────────────────┬─────────────────────────────────┘
                        │
    ┌───────────────────┼───────────────────┐
    ▼                   ▼                   ▼
┌────────┐      ┌────────────┐      ┌───────────┐
│  Data  │─────▶│   Signal   │─────▶│ Strategy  │
│ Agent  │      │   Agent    │      │  Agent    │
└────────┘      └────────────┘      └─────┬─────┘
                                          │
              ┌───────────┐         ┌─────▼─────┐
              │    LLM    │────────▶│   Risk    │
              │   Agent   │ ±15%   │  Agent    │
              └───────────┘         └─────┬─────┘
                                          │
                                    ┌─────▼─────┐
                                    │ Execution │
                                    │  Agent    │
                                    └───────────┘
```

Dependencies flow strictly: **Data → Signals → Strategies → Risk → Execution** (never reverse).

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Getting Started

### Prerequisites

- Python 3.12+
- PostgreSQL 16+
- Node.js 20+ (for the frontend)
- [uv](https://docs.astral.sh/uv/) (recommended) or pip

### Installation

1. **Clone the repository**

   ```bash
   git clone https://github.com/jjpecete/apex-finance.git
   cd apex-finance
   ```

2. **Configure environment variables**

   ```bash
   cp .env.example .env
   # Edit .env with your API keys (OANDA, FRED, Finnhub, etc.)
   ```

3. **Install backend dependencies**

   ```bash
   uv sync          # recommended
   # or
   pip install -e ".[dev]"
   ```

4. **Set up the database**

   ```bash
   # Make sure PostgreSQL is running
   alembic upgrade head
   ```

5. **Install frontend dependencies**

   ```bash
   cd frontend
   npm install
   ```

6. **(Optional) Run with Docker**

   ```bash
   docker build -t apex .
   docker run --env-file .env -p 8000:8000 apex
   ```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Usage

### CLI

```bash
apex run          # Start the scheduler (continuous trading)
apex run --once   # Run a single analysis cycle
apex status       # View portfolio status
```

### API Server

```bash
uvicorn src.api.app:create_app --factory --host 0.0.0.0 --port 8000
```

### Frontend Development

```bash
cd frontend
npm run dev       # Start dev server at http://localhost:3000
```

### Testing

```bash
pytest                                   # Run all tests
pytest --cov=src --cov-report=term-missing  # With coverage
```

### Linting & Type Checking

```bash
ruff check src/ tests/      # Lint
ruff format src/ tests/     # Format
mypy --strict src/          # Type check
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Command Center Dashboard

The React-based Command Center provides real-time visibility into the trading system:

- **Live price charts** with TradingView Lightweight Charts
- **Portfolio overview** — P&L, positions, exposure metrics
- **Signal monitor** — Active signals with confidence scores and regime context
- **Risk dashboard** — Position sizing, drawdown tracking, correlation alerts

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Roadmap

- [x] Core multi-agent architecture (Data, Signal, Strategy, Risk, Execution)
- [x] LLM Agent with FOMC-RoBERTa and FinBERT sentiment
- [x] REST API with FastAPI
- [x] Real-time price polling (Twelve Data)
- [x] Command Center Dashboard (React 19)
- [ ] Walk-forward backtesting with validation metrics
- [ ] Advanced portfolio analytics
- [ ] Multi-pair support

See the [open issues](https://github.com/jjpecete/apex-finance/issues) for a full list of proposed features and known issues.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Contributing

Contributions are welcome. If you have a suggestion that would improve APEX, please fork the repo and create a pull request.

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feat/amazing-feature`)
3. Commit your Changes (`git commit -m 'feat: add amazing feature'`)
4. Push to the Branch (`git push origin feat/amazing-feature`)
5. Open a Pull Request

### Commit Convention

```
type(scope): description
Types: feat, fix, refactor, test, docs, chore, perf
Scopes: data, signals, strategies, risk, llm, execution, backtest, infra
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## License

Distributed under the MIT License. See `LICENSE` for more information.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Contact

Javier Pecete - [GitHub](https://github.com/jjpecete)

Project Link: [https://github.com/jjpecete/apex-finance](https://github.com/jjpecete/apex-finance)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Acknowledgments

- [Best-README-Template](https://github.com/othneildrew/Best-README-Template)
- [TradingView Lightweight Charts](https://tradingview.github.io/lightweight-charts/)
- [shadcn/ui](https://ui.shadcn.com/)
- [Shields.io](https://shields.io)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- MARKDOWN LINKS & IMAGES -->
[python-shield]: https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white
[python-url]: https://www.python.org/
[fastapi-shield]: https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white
[fastapi-url]: https://fastapi.tiangolo.com/
[react-shield]: https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black
[react-url]: https://react.dev/
[postgres-shield]: https://img.shields.io/badge/PostgreSQL-16+-4169E1?style=for-the-badge&logo=postgresql&logoColor=white
[postgres-url]: https://www.postgresql.org/
[license-shield]: https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge
[license-url]: https://github.com/jjpecete/apex-finance/blob/main/LICENSE
[linkedin-shield]: https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white
[linkedin-url]: https://linkedin.com/in/jjpecete
