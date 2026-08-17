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
cd ../..
./signal start     # installs agents + api, runs migrations
```

Or manually from repo root:

```bash
export DYLD_LIBRARY_PATH="/opt/homebrew/opt/expat/lib"
apps/api/.venv/bin/python -m pip install -e apps/agents
apps/api/.venv/bin/python -m pip install -e "apps/api[dev]"
cd apps/api && alembic upgrade head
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
    api/          # FastAPI backend (v1 + /v3)
    web/          # Next.js frontend (v3 at / and /v3/*; v1 UI redirects to v3)
    pine/         # TradingView Pine Script
    agents/       # AI agent package
    backtest/     # Historical pipeline backtests
  docs/
    spec-v3.md
    v3-ops.md     # v3 setup, CSV, cron, Stripe, recovery
    hackathon-submission/  # XPRIZE Devpost pack (narrative, P&L, evidence guides)
    post-mvp-roadmap.md
    gtm-day14.md  # payment link, demo video, social seeds
  infra/gcp/      # Cloud Run + Scheduler deploy scripts
  docker-compose.yml
  .github/workflows/ci.yml
  .env.example
```

## SignalOS v3 (portfolio brief)

Daily portfolio evaluator — upload holdings, multi-horizon research cards, morning digest.

- Ops guide: [docs/v3-ops.md](docs/v3-ops.md)
- GTM / Day 14 checklist: [docs/gtm-day14.md](docs/gtm-day14.md)
- Public demo: http://localhost:3000/v3/demo
- Smoke: `./signal smoke` (API health/ready + landing + demo + v1 coexistence)

```bash
./signal nightly-enqueue
./signal worker --max-jobs 20
./signal digest-hourly
```

## Production (Google Cloud — XPRIZE eligibility)

Deploy API + web to **Cloud Run**, cron jobs via **Cloud Scheduler**, Postgres on Cloud SQL or Neon:

```bash
cd infra/gcp && cp env.example .env   # fill DATABASE_URL, secrets
./setup-apis.sh && ./deploy.sh && ./setup-scheduler.sh
```

Public demo path: `https://YOUR-WEB-URL/v3/demo`

Full guide: [infra/gcp/README.md](infra/gcp/README.md)  
Submission checklist: [docs/hackathon-submission/README.md](docs/hackathon-submission/README.md)

Docker full stack (optional): `docker compose --profile full up -d --build`

## Day 1 status

- [x] FastAPI app with `/health` endpoint
- [x] Next.js app with API health check
- [x] Docker Postgres
- [x] Alembic migrations

## Day 2 status

- [x] `watchlist_items` and `signal_runs` database tables (migrated from `signals`)
- [x] Mock seed data (6 watchlist tickers, 8 signal runs)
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
- [x] Spec-shaped payload validation
- [x] Secret validation via header or `?secret=` query param
- [x] Stores raw receipts in `technical_signals`; creates `signal_runs` via orchestrator
- [x] Returns `202 Accepted`
- [x] Admin page at `/admin` for webhook receipts

### Verify Day 3

```bash
./signal test-webhook
curl http://localhost:8000/admin/technical-signals
open http://localhost:3000/admin
```

Expected:
- `202` response: `{"id":"<uuid>","status":"accepted"}`
- Receipt visible on admin page
- Signal card on dashboard after brief background processing

## Day 4 status

- [x] EMA, RSI, MACD, relative-volume, and ATR in Pine Script
- [x] Chart markers per indicator
- [x] Spec JSON alert string (composite scores)
- [x] Pine script at [`apps/pine/signalos_technical_layer.pine`](apps/pine/signalos_technical_layer.pine)
- [x] Documented in [docs/tradingview-alerts.md](docs/tradingview-alerts.md)

### Verify Day 4

1. Add Pine script to TradingView chart — confirm markers.
2. `./signal tunnel` → paste webhook URL into TradingView alert.
3. `./signal test-webhook` or wait for live alert.

## Spec alignment (pre–Day 5)

- [x] Split `technical_signals` (raw webhook) vs `signal_runs` (dashboard)
- [x] Webhook payload matches App Spec §13.2
- [x] Compliance disclaimer on dashboard
- [x] `apps/agents/` scaffold with `AgentOutput` contract

## Day 5 status

- [x] Technical Agent (Google ADK / Gemini with rule-based fallback)
- [x] Fusion Agent v0 (technical-only final score)
- [x] `agent_outputs` table — evidence trail per agent run
- [x] Orchestrator runs agents after webhook, persists `signal_run` + agent outputs
- [x] Indicator rationale in [docs/agents/technical-indicators.md](docs/agents/technical-indicators.md)

### Verify Day 5

```bash
# Optional: enable LLM path (fallback used when unset)
# Add to apps/api/.env:
# GEMINI_API_KEY=your-key
# GEMINI_MODEL=gemini-3.5-flash

./signal start
./signal test-webhook
sleep 2
curl http://localhost:8000/signals   # new NVDA card with agent explanation
```

Expected:
- `202` from webhook
- Dashboard shows a new signal card with fused label (e.g. strong/cautious bullish)
- Two `agent_outputs` rows per signal run (`technical_agent`, `fusion_agent`) in Postgres

Run tests:

```bash
export DYLD_LIBRARY_PATH="/opt/homebrew/opt/expat/lib"
cd apps/agents && ../api/.venv/bin/python -m pytest tests/
cd apps/api && .venv/bin/python -m pytest tests/
```

## Day 6 status

- [x] Finnhub news fetcher with freshness filter
- [x] News Agent (Gemini ADK + rule-based fallback)
- [x] Fusion v1 (technical + news weighted blend)
- [x] Orchestrator persists `technical_agent`, `news_agent`, `fusion_agent` outputs
- [x] `GET /signals/{id}` detail API
- [x] Signal detail page at `/signals/[id]` with News Agent section + source links
- [x] Documented in [docs/agents/news-provider.md](docs/agents/news-provider.md)

### Verify Day 6

```bash
# Add to apps/api/.env:
# FINNHUB_API_KEY=your-finnhub-key
# GEMINI_API_KEY=your-gemini-key

./signal stop && ./signal start
./signal test-webhook
sleep 3
open http://localhost:3000        # click newest signal card
```

Expected:
- Detail page shows **News Agent** summary, score, catalyst, and source links
- `curl http://localhost:8000/signals/<uuid>` returns `agent_outputs` including `news_agent`
- Three agent output rows per webhook signal run in Postgres

## Day 7 status

- [x] Hybrid macro calendar (seeded FOMC/CPI/jobs + optional Finnhub economic calendar)
- [x] Macro/Fed Agent with `regime_label` and `risk_flags`
- [x] Fusion v2 (technical + news + macro weighted blend)
- [x] Orchestrator persists `technical_agent`, `news_agent`, `macro_agent`, `fusion_agent` outputs
- [x] Signal detail page Macro/Fed section with risk warning banner
- [x] Documented in [docs/agents/macro-calendar.md](docs/agents/macro-calendar.md)

### Verify Day 7

```bash
# apps/api/.env should include:
# FINNHUB_API_KEY=your-finnhub-key
# GEMINI_API_KEY=your-gemini-key
# MACRO_LOOKAHEAD_DAYS=14  (optional)

./signal stop && ./signal start
./signal test-webhook
sleep 3
open http://localhost:3000        # click newest signal card
```

Expected:
- Detail page shows **Macro / Fed Agent** with regime badge and upcoming events
- Amber/red **Macro risk warning** banner when CPI/FOMC is near the signal bar time
- `curl http://localhost:8000/signals/<uuid>` returns `agent_outputs` including `macro_agent`
- Four agent output rows per webhook signal run in Postgres

To force a visible warning during dev, use a `bar_time` within 48h of a seeded CPI date (e.g. Jul 13–15, 2026) or within 24h of FOMC (Jul 29–30, 2026). See [docs/agents/macro-calendar.md](docs/agents/macro-calendar.md).

## Day 8 status

- [x] Hybrid fundamentals fetcher (Finnhub metrics/earnings + seeded MVP tickers)
- [x] Fundamentals Agent with `quality_label`, score, and `earnings_risk_flag`
- [x] Fusion v3 (technical + news + macro + fundamentals weighted blend)
- [x] Orchestrator persists `technical_agent`, `news_agent`, `macro_agent`, `fundamentals_agent`, `fusion_agent` outputs
- [x] Signal detail page Fundamentals section with quality badge and earnings warning
- [x] Documented in [docs/agents/fundamentals-provider.md](docs/agents/fundamentals-provider.md)

### Verify Day 8

```bash
# apps/api/.env should include:
# FINNHUB_API_KEY=your-finnhub-key
# GEMINI_API_KEY=your-gemini-key
# EARNINGS_RISK_HOURS=48  (optional)

./signal stop && ./signal start
./signal test-webhook
sleep 3
open http://localhost:3000        # click newest signal card
```

Expected:
- Detail page shows **Fundamentals Agent** with quality badge and key metrics grid
- Amber **Earnings risk warning** banner when earnings are within 48h of signal `bar_time`
- `curl http://localhost:8000/signals/<uuid>` returns `agent_outputs` including `fundamentals_agent`
- Five agent output rows per webhook signal run in Postgres

To force an earnings warning, send a webhook with `bar_time` within 48h of a seeded earnings date (e.g. NVDA `2026-08-26` for Aug 27 earnings). See [docs/agents/fundamentals-provider.md](docs/agents/fundamentals-provider.md).

## Day 9 status

- [x] Risk Agent with `risk_penalty`, `confidence_cap`, and `no_trade_flag`
- [x] Fusion v4 applies spec formula: `base - 0.20 * risk_penalty`
- [x] High-risk scenarios emit `high_risk_no_trade` / `watch_only`
- [x] Orchestrator persists `technical_agent`, `news_agent`, `macro_agent`, `fundamentals_agent`, `risk_agent`, `fusion_agent` outputs
- [x] Signal detail page Risk Agent section + watch-only banner
- [x] Documented in [docs/agents/risk-rules.md](docs/agents/risk-rules.md)

### Verify Day 9

```bash
./signal stop && ./signal start

# FOMC watch-only scenario (bar_time near Jul 30 FOMC seed date)
SECRET="$(grep -E '^TRADINGVIEW_WEBHOOK_SECRET=' apps/api/.env | cut -d= -f2- | tr -d "\"'" | head -1)"
curl -fsS -X POST "http://localhost:8000/webhooks/tradingview?secret=${SECRET}" \
  -H "Content-Type: application/json" \
  -d '{"symbol":"NVDA","timeframe":"1D","signal":"bullish","technical_score":78,"trend_score":1,"momentum_score":1,"volume_score":1,"relative_volume":2.4,"atr":12.5,"bar_time":"2026-07-29T12:00:00Z"}'

sleep 3
open http://localhost:3000
```

Expected:
- Dashboard card shows **High risk — watch only** / `watch`
- Detail page shows red **High risk — watch only** banner and **Risk Agent** section
- Six agent output rows per webhook signal run in Postgres

See [docs/agents/risk-rules.md](docs/agents/risk-rules.md) for earnings + low-volume watch-only test.

## Day 11 status

- [x] `paper_trades` table with open/close lifecycle and P/L percent
- [x] Optional `price` on `technical_signals` for derived entry price
- [x] `POST /paper-trades`, `GET /paper-trades`, `PATCH /paper-trades/{id}/close`
- [x] Signal detail includes paper trade status and derived entry price
- [x] Signal detail paper-trade button + `/paper-trades` page with open/closed trades
- [x] Automatic entry/exit pricing via GBM model (ATR volatility + signal drift)
- [x] Documented in [docs/agents/paper-trade-pricing.md](docs/agents/paper-trade-pricing.md)

### Verify Day 11

```bash
./signal stop && ./signal start

SECRET="$(grep -E '^TRADINGVIEW_WEBHOOK_SECRET=' apps/api/.env | cut -d= -f2- | tr -d "\"'" | head -1)"
curl -fsS -X POST "http://localhost:8000/webhooks/tradingview?secret=${SECRET}" \
  -H "Content-Type: application/json" \
  -d '{"symbol":"NVDA","timeframe":"1D","signal":"bullish","technical_score":78,"trend_score":1,"momentum_score":1,"volume_score":1,"relative_volume":2.4,"atr":12.5,"price":125.50,"bar_time":"2026-07-06T12:00:00Z"}'

sleep 3
open http://localhost:3000
```

Expected:
- Open a signal detail page and click **Open paper trade** — entry price is set automatically (webhook `price` or symbol reference)
- Close with **Close at model price** — exit uses GBM simulation (volatility from ATR, drift from signal score)
- Dashboard shows **Open Paper Trades**
- `/paper-trades` lists open trades; closed trades show realized P/L

See [docs/agents/paper-trade-pricing.md](docs/agents/paper-trade-pricing.md) for the full pricing model.

## Day 12 status

- [x] Per-signal email alert via SMTP when fusion completes
- [x] `alerts` table with sent/failed/skipped audit log
- [x] `GET /admin/alerts` + alert log on `/admin`
- [x] Orchestrator dispatches email after signal commit (failures do not roll back signal)
- [x] Documented in [docs/agents/notifications.md](docs/agents/notifications.md)

### Verify Day 12

Configure SMTP in `apps/api/.env` (see [docs/agents/notifications.md](docs/agents/notifications.md)), then:

```bash
cd apps/api && .venv/bin/alembic upgrade head
./signal stop && ./signal start

SECRET="$(grep -E '^TRADINGVIEW_WEBHOOK_SECRET=' apps/api/.env | cut -d= -f2- | tr -d "\"'" | head -1)"
curl -fsS -X POST "http://localhost:8000/webhooks/tradingview?secret=${SECRET}" \
  -H "Content-Type: application/json" \
  -d '{"symbol":"NVDA","timeframe":"1D","signal":"bullish","technical_score":78,"trend_score":1,"momentum_score":1,"volume_score":1,"relative_volume":2.4,"atr":12.5,"price":125.50,"bar_time":"2026-07-06T12:00:00Z"}'

sleep 3
open http://localhost:3000/admin
```

Expected:
- Founder inbox receives signal email at `ALERT_EMAIL_TO`
- `/admin` alert log shows status **`sent`**

## Day 13 status

- [x] `GET /admin/evidence` with agent runs, signals, alerts, risk blocks, news analyzed
- [x] `evidence_settings` for manual active users + revenue total
- [x] `feedback` table for testimonials
- [x] Screenshot-friendly `/evidence` page with metric cards and edit forms
- [x] Documented in [docs/agents/evidence-dashboard.md](docs/agents/evidence-dashboard.md)

### Verify Day 13

```bash
cd apps/api && .venv/bin/alembic upgrade head
./signal stop && ./signal start
open http://localhost:3000/evidence
```

Expected:
- Operations metrics reflect webhook/signal activity
- Update **Active users** and **Revenue total**, add a testimonial
- Page is suitable for hackathon submission screenshot

## Day 14 status

- [x] Public landing page at `/` with headline, problem, demo preview, pricing, disclaimer
- [x] Email/password auth with session cookie (`/signup`, `/login`, `/auth/me`)
- [x] Onboarding flow (`/onboarding`) — role, plan, watchlist tickers
- [x] Per-user watchlist CRUD (`GET/POST/DELETE /watchlists`)
- [x] Per-user email alerts for watchlist symbols (+ optional admin copy via `ALERT_EMAIL_TO`)
- [x] Demo account: `demo@signalos.app` / `DemoSignal2026!`
- [x] Stripe payment link via `NEXT_PUBLIC_PAYMENT_LINK`
- [x] Admin routes require `admin` role; alert log links to signals

### Verify Day 14

```bash
cd apps/api && .venv/bin/alembic upgrade head
./signal stop && ./signal start

open http://localhost:3000          # landing page
open http://localhost:3000/signup   # or try demo: /login?demo=1
```

End-to-end beta flow:

1. **Sign up** → complete **v3 onboarding** (`/v3/onboarding`) with a portfolio CSV or manual positions
2. Open **v3 Dashboard** (`/v3/dashboard`) — portfolio summary and attention-sorted cards
3. Configure SMTP + Stripe webhook secrets in `apps/api/.env` (see `docs/v3-ops.md`)
4. Investor: PDF brief + week-over-week on portfolio history/settings
5. Admin evidence: `/v3/admin/evidence` (`ADMIN_EMAILS`)

Legacy v1 UI routes (`/dashboard`, `/signals`, …) redirect to v3. v1 API tables remain until a later drop migration (see `docs/post-mvp-roadmap.md`).

Demo account:

- Email: `demo@signalos.app`
- Password: `DemoSignal2026!`
- Pre-loaded watchlist: NVDA, AAPL, TSLA, MSFT, AMZN, SPY

## Backtesting

Historical full-pipeline backtests replay daily bars through all agents and measure 1d/5d/20d forward returns, win rate, and SPY/QQQ alpha. With `GEMINI_API_KEY` and `FINNHUB_API_KEY` in `apps/api/.env`, backtests auto-run live agents (cached on re-run).

```bash
# Auto-live when keys are in apps/api/.env; fallback otherwise
./signal backtest run \
  --symbols NVDA,AAPL,MSFT \
  --from 2023-01-01 \
  --to 2025-06-01 \
  --horizon 5

# Smoke test live agents (5 events)
./signal backtest run \
  --symbols NVDA \
  --from 2024-01-01 --to 2024-06-01 \
  --max-events 5

./signal backtest tune \
  --symbols NVDA,AAPL \
  --grid fusion_technical=0.25,0.30,0.35
```

Reports land in `.signal/backtests/`. See [docs/backtesting.md](docs/backtesting.md).
