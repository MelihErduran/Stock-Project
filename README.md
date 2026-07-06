# SignalOS

SignalOS is an AI market-intelligence and paper-trading signal system that combines chart/volume signals, market news, Fed/macro events, company fundamentals, and risk controls into explainable, auditable research alerts.

## Prerequisites

- Docker
- Node.js 20+
- Python 3.14+ (latest stable; Homebrew recommended on macOS)
- [GitHub CLI](https://cli.github.com/) (`gh`) for repo management

## Quick start

```bash
./signal start
```

That starts Postgres (Docker), runs migrations, and launches the API and web app. Stop with `./signal stop`. Check `./signal status` anytime.

For TradingView webhook testing:

```bash
./signal tunnel        # start ngrok + print webhook URL (secret from apps/api/.env)
./signal test-webhook  # send a test alert
```

### Manual setup

### 1. Environment

```bash
cp .env.example .env
cp .env.example apps/api/.env
cp .env.example apps/web/.env.local
```

### 2. Start Postgres

```bash
docker compose up -d
```

### 3. API setup

```bash
cd apps/api
python3 -m venv .venv
source .venv/bin/activate
python --version   # expect Python 3.14.x
pip install -e .
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> **macOS Homebrew note:** If `pip` fails with a `pyexpat` / `libexpat` error, ensure your shell loads Homebrew expat:
> `export DYLD_LIBRARY_PATH="/opt/homebrew/opt/expat/lib:$DYLD_LIBRARY_PATH"`
> This is already set in `~/.zshrc` for this machine.

> **Postgres port:** Docker Postgres runs on **5433** because port 5432 may already be used by a local Postgres install.

### 4. Frontend setup (new terminal)

```bash
cd apps/web
npm install
npm run dev
```

### 5. Verify

- API health: `curl http://localhost:8000/health` → `{"status":"ok"}`
- Frontend: open [http://localhost:3000](http://localhost:3000)

## Project structure

```text
stock-project/
  apps/
    api/          # FastAPI backend
    web/          # Next.js frontend
  tradingview/    # Pine Script indicator
  docs/           # TradingView alert docs
  docker-compose.yml
  .env.example
```

## Day 1 status

- [x] FastAPI app with `/health` endpoint
- [x] Next.js app with API health check
- [x] Docker Postgres
- [x] Alembic migrations

## Day 2 status

- [x] `watchlist_items` and `signals` database tables
- [x] Mock seed data (6 watchlist tickers, 8 signals)
- [x] `GET /watchlist` and `GET /signals` API endpoints
- [x] Dashboard shell with watchlist sidebar and signal cards

### Verify Day 2

```bash
./signal start
curl http://localhost:8000/signals
curl http://localhost:8000/watchlist
```

Open [http://localhost:3000](http://localhost:3000) — you should see fake signals on the dashboard.

## Day 3 status

- [x] `POST /webhooks/tradingview` endpoint
- [x] Payload validation (Pydantic schema)
- [x] Secret validation via `X-Webhook-Secret` header
- [x] Stores technical signals in `signals` table with `source: tradingview`

### Verify Day 3

```bash
# 1. Send a fake webhook
curl -X POST http://localhost:8000/webhooks/tradingview \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Secret: dev-secret-change-me" \
  -d '{
    "symbol": "NVDA",
    "signal_type": "buy",
    "title": "RSI bullish crossover",
    "summary": "Mock TradingView alert from curl",
    "confidence": 85
  }'

# 2. Confirm it appears in the API (newest first)
curl http://localhost:8000/signals
```

Expected:
- `201` response: `{"id":"<uuid>","status":"created"}`
- New signal at top of `GET /signals` with `"source": "tradingview"`
- Card visible on [http://localhost:3000](http://localhost:3000) after refresh

Error cases:
- Missing `X-Webhook-Secret` header → `401 Missing webhook secret`
- Wrong secret → `401 Invalid webhook secret`
- Invalid `signal_type` → `422` validation error

## Day 4 status

- [x] EMA, RSI, MACD, and relative-volume signals in Pine Script
- [x] Chart markers for each signal type
- [x] JSON alert strings matching webhook schema
- [x] Webhook auth supports `?secret=` query param (TradingView compatible)
- [x] Alert payload format documented in [docs/tradingview-alerts.md](docs/tradingview-alerts.md)

### Verify Day 4

1. Add [`tradingview/signalos.pine`](tradingview/signalos.pine) to a TradingView chart — confirm markers appear.
2. Follow [docs/tradingview-alerts.md](docs/tradingview-alerts.md) to set up a webhook alert with ngrok.
3. Or test query-param auth locally:

```bash
curl -X POST "http://localhost:8000/webhooks/tradingview?secret=dev-secret-change-me" \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "NVDA",
    "signal_type": "buy",
    "title": "EMA bullish crossover",
    "summary": "EMA(9) crossed above EMA(21)",
    "confidence": 75
  }'
```
