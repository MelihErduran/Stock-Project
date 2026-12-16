# SignalOS

[![CI](https://github.com/MelihErduran/Stock-Project/actions/workflows/ci.yml/badge.svg)](https://github.com/MelihErduran/Stock-Project/actions/workflows/ci.yml)

**A multi-agent AI research platform that turns a stock portfolio into an explainable daily brief.**

Upload your holdings or link a brokerage account, and a pipeline of specialist LLM agents evaluates every position overnight. Each one gets a directional bias and confidence at 1, 5, and 20 trading days, the evidence behind it, and what changed since yesterday.

![SignalOS portfolio summary showing total value, an attention verdict, risk flags, sector exposure, and bias distribution](docs/images/demo-portfolio.png)

<sub>The built-in demo portfolio, which uses sample data.</sub>

**Stack:** Python 3.14 · FastAPI · PostgreSQL · SQLAlchemy / Alembic · Google ADK (Gemini) · xAI Grok · Next.js 16 · React 19 · TypeScript · Tailwind CSS 4 · Docker · Google Cloud Run · GitHub Actions

## Features

- **Multi-agent analysis:** technical, news, macro, fundamentals, and risk agents feed a fusion agent, and a portfolio agent summarizes the whole book.
- **Day-over-day changes:** positions are ranked by an attention score built from bias changes, new risk flags, and large price moves.
- **Portfolio import:** CSV upload, manual entry, or read-only Robinhood sync through SnapTrade.
- **Delivery:** web dashboard, morning email digest in the user's time zone, and PDF export.
- **Backtesting:** replays historical daily bars through the same agents and compares results with SPY and QQQ.
- **Subscriptions:** Stripe billing with plan limits enforced on the server.

## Architecture

```mermaid
flowchart TB
    H[Holdings<br/>CSV · manual · broker sync] --> API[FastAPI]
    SCH[Scheduler] --> API
    API --> OUT[Dashboard<br/>email digest · PDF]
    API <--> DB[(PostgreSQL<br/>data + job queue)]
    DB <--> W[Evaluation worker]
    MD[Market data<br/>yfinance · Finnhub] --> W
    W --> Pipeline

    subgraph Pipeline[Agent pipeline]
        direction LR
        S[Technical · News<br/>Macro · Fundamentals] --> R[Risk] --> F[Fusion<br/>1d · 5d · 20d] --> P[Portfolio<br/>summary]
    end
```

The specialist agents run once per position, then fusion runs three times over their shared output with different weights. Short horizons lean on price action and news, while longer ones lean on fundamentals. These are the default weights:

| Horizon | Technical | News | Macro | Fundamentals | Risk penalty |
|---------|-----------|------|-------|--------------|--------------|
| 1 day   | 0.45 | 0.25 | 0.15 | 0.05 | 0.20 |
| 5 days  | 0.30 | 0.20 | 0.15 | 0.15 | 0.20 |
| 20 days | 0.15 | 0.10 | 0.20 | 0.35 | 0.20 |

## Engineering highlights

- **Postgres as the job queue.** Workers claim jobs with `FOR UPDATE SKIP LOCKED`. Idempotency keys prevent duplicate nightly runs, and stale jobs are retried up to a limit. See [`evaluation_worker.py`](apps/api/app/services/evaluation_worker.py).
- **Typed agent outputs.** Every LLM response is validated against a Pydantic schema, and the same agents run on Gemini or Grok. See [`llm_runner.py`](apps/agents/agents/llm_runner.py).
- **No silent fallbacks.** If a model call fails during a portfolio evaluation, that position is marked as failed instead of being filled in with a heuristic. The other positions still complete.
- **Guardrails on generated text.** Agent output is scanned for advice language such as "buy" or "price target", rewritten, and logged for review. See [`compliance.py`](apps/api/app/services/compliance.py).
- **Cost control.** Results are cached by symbol, date, model, prompt version, and weight preset. Editing one position re-evaluates only that position.
- **Security.** Stripe and SnapTrade webhooks are verified with HMAC signatures, broker secrets are encrypted at rest, and sessions use HTTP-only cookies.

## Getting started

You need Docker, Node.js 20+, and Python 3.14+.

```bash
git clone https://github.com/MelihErduran/Stock-Project.git
cd Stock-Project
./signal start
```

This creates the `.env` files, starts Postgres on port 5433, installs dependencies, runs migrations, and launches both apps. Stop them with `./signal stop`.

- **Demo:** <http://localhost:3000/v3/demo> (no account or API keys needed)
- **API docs:** <http://localhost:8000/docs>

To evaluate your own portfolio, edit `apps/api/.env`, restart, and sign up with the admin email:

```bash
GEMINI_API_KEY=...            # or LLM_PROVIDER=grok with XAI_API_KEY
FINNHUB_API_KEY=...           # optional: live news, macro, and fundamentals
ADMIN_EMAILS=you@example.com  # unlocks live agents without a paid plan
```

Email, Stripe, and broker sync are optional. The [operations guide](docs/v3-ops.md) covers their setup.

### Backtesting

```bash
./signal backtest run --symbols NVDA,AAPL,MSFT --from 2023-01-01 --to 2025-06-01 --fallback
```

`--fallback` uses deterministic agents, so it needs no LLM key and gives reproducible agent output. The date range is split 80/20 into in-sample and out-of-sample periods. See [docs/backtesting.md](docs/backtesting.md).

## Testing

The Python packages have more than 250 pytest tests, and Playwright covers the public pages.

```bash
(cd apps/api && .venv/bin/python -m pytest)
(cd apps/agents && ../api/.venv/bin/python -m pytest)
(cd apps/backtest && ../api/.venv/bin/python -m pytest)
(cd apps/web && npm run lint && npx tsc --noEmit && npm run build)
```

GitHub Actions runs the API tests and migrations against Postgres, the web lint, type check, and build, and the Playwright smoke tests.

## Project structure

```text
apps/
  agents/     LLM agents, prompts, and fusion logic
  api/        FastAPI backend, job worker, and migrations
  backtest/   Historical replay and weight tuning
  pine/       TradingView indicator that sends webhook alerts
  web/        Next.js frontend
docs/         Design specs and guides
infra/gcp/    Cloud Run and Cloud Scheduler deployment scripts
```

## Documentation

- [Product and technical spec](docs/spec-v3.md)
- [Operations guide](docs/v3-ops.md)
- [Google Cloud deployment](infra/gcp/README.md)
- [Broker sync design](docs/robinhood-integration.md)
- [Risk rules](docs/agents/risk-rules.md)
- [Roadmap](docs/post-mvp-roadmap.md)

## Limitations

Market data comes from yfinance, which is fine for a prototype but has gaps and rate limits. Backtests use daily bars only, and their results should not be read as expected returns.

## Disclaimer

SignalOS is a research and education project originally built for the Gemini XPRIZE hackathon. It does not place trades, and nothing it produces is financial advice.
