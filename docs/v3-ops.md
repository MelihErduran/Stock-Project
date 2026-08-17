# SignalOS v3 — ops & developer guide

Portfolio-first daily research product (v3) runs **alongside** the classic v1 signal dashboard. Use `/v3/*` routes and `/v3` API prefixes; v1 stays on `/dashboard`, `/signals`, etc.

## Local setup

```bash
cp .env.example .env
cp .env.example apps/api/.env
cp .env.example apps/web/.env.local

./signal start
```

- Web: http://localhost:3000 — landing, `/v3/demo`, `/v3/dashboard`
- API: http://localhost:8000/health (liveness), `/ready` (Postgres)
- Demo (no auth): http://localhost:3000/v3/demo

### CSV holdings format

Header row required:

```csv
symbol,shares,cost_basis_per_share,acquired_date
NVDA,10,120.50,2024-01-15
AAPL,25,180.00,
```

- `acquired_date` is optional (`YYYY-MM-DD`).
- Symbols must be in the known universe (see `apps/api/app/data/universe_symbols.txt`).
- Upload via onboarding or **Settings → Upload CSV** (`merge` or `replace`).

### Parallel routing (v1 + v3)

| Surface | Path |
|---------|------|
| v3 landing | `/` |
| v3 demo | `/v3/demo` |
| v3 onboarding | `/v3/onboarding` |
| v3 dashboard | `/v3/dashboard` |
| v1 dashboard | `/dashboard` |
| v1 onboarding | `/onboarding` |
| Admin evidence (v3 UI) | `/v3/admin/evidence` |
| Admin evidence (API) | `GET /admin/evidence` |

## Evaluation worker & digests

Nightly evaluations (ET calendar) and morning digests:

```bash
# Before nightly eval — refresh broker-linked holdings
cd apps/api && .venv/bin/python -m app.cli broker-sync-enqueue

# After market data settles — enqueue all portfolios (digest-enabled first)
cd apps/api && .venv/bin/python -m app.cli nightly-enqueue

# Process the queue (cron every minute or long-running)
cd apps/api && .venv/bin/python -m app.cli worker --max-jobs 50

# Hourly: send digests when local hour matches portfolio setting
cd apps/api && .venv/bin/python -m app.cli digest-hourly
```

Example crontab (America/New_York):

```cron
0 5 * * 1-5   cd /path/to/apps/api && .venv/bin/python -m app.cli broker-sync-enqueue
30 5 * * 1-5  cd /path/to/apps/api && .venv/bin/python -m app.cli nightly-enqueue
* * * * *     cd /path/to/apps/api && .venv/bin/python -m app.cli worker --max-jobs 20
5 * * * *     cd /path/to/apps/api && .venv/bin/python -m app.cli digest-hourly
```

Or via helper:

```bash
./signal broker-sync-enqueue
./signal worker --max-jobs 20
./signal digest-hourly
```

### Google Cloud (production)

Cloud Scheduler replaces crontab by POSTing to HTTP endpoints (header `X-Cron-Secret`):

| Endpoint | Schedule (ET) |
|----------|---------------|
| `POST /internal/cron/broker-sync-enqueue` | 05:00 weekdays |
| `POST /internal/cron/nightly-enqueue` | 05:30 weekdays |
| `POST /internal/cron/worker?max_jobs=20` | Every minute |
| `POST /internal/cron/digest-hourly` | :05 each hour |

Deploy: [infra/gcp/README.md](../infra/gcp/README.md). Set `CRON_SECRET` and `CORS_ORIGINS` on Cloud Run.

## Docker (optional full stack)

Postgres alone (default `./signal start`):

```bash
docker compose up -d postgres
```

API + worker + web (profile `full`):

```bash
docker compose --profile full up -d --build
```

Health: `curl -fsS http://localhost:8000/ready`

## Provider limitations (prototype)

| Provider | Role | If missing |
|----------|------|------------|
| yfinance | Daily bars / prices | Position shows price unavailable; eval may fail for that symbol |
| Finnhub | News + company profile | Agents fall back to seed/heuristic news |
| Gemini / Grok | Live LLM agents | Free plan always uses fallback agents; paid uses live when API keys set |
| SMTP | Alerts + morning digest | Digests marked `skipped` / failed with clear banner |

**yfinance is prototype-grade** — rate limits and gaps are expected. Cache aggressively; partial snapshot status is normal when some tickers fail.

## Recovery

| Symptom | Action |
|---------|--------|
| `/ready` 503 | Start Postgres; check `DATABASE_URL` |
| Eval stuck `running` | Re-run worker; stale jobs reclaim after ~30m |
| Digest not sent | Plan must allow digest; SMTP configured; snapshot for ET today exists; local hour matches |
| Refresh 429 | Daily quota exhausted — see dashboard remaining count |
| Migration drift | `cd apps/api && .venv/bin/alembic upgrade head` |

## Plans (server-enforced)

- **Free:** 1 portfolio × 10 positions, 1 refresh/day, no digest, fallback agents, balanced preset only
- **Personal ($19):** 3 × 50, 3 refreshes, digest, live agents, weight presets
- **Investor ($39):** 10 × 200, 10 refreshes, priority queue, PDF brief, week-over-week

Payment links: `NEXT_PUBLIC_PAYMENT_LINK_PERSONAL` / `NEXT_PUBLIC_PAYMENT_LINK_INVESTOR` (fallback `NEXT_PUBLIC_PAYMENT_LINK`).

Plan sync: configure `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, and price IDs (`STRIPE_PRICE_PERSONAL` / `STRIPE_PRICE_INVESTOR`). Point Stripe webhooks to `POST /webhooks/stripe`. Users manage/cancel via Customer Portal (`POST /v3/billing/portal`).

Pass `client_reference_id=<user_uuid>` (and optionally `prefilled_email`) on Payment Links so checkout maps to the right account.

## Post-MVP

See [post-mvp-roadmap.md](post-mvp-roadmap.md) for broker link, multi-lot, correlation matrix, and market-data vendor swap.

## Smoke & CI

```bash
# API unit tests
cd apps/api && .venv/bin/python -m pytest -q

# Postgres integration (requires migrated DB)
RUN_POSTGRES_INTEGRATION=1 .venv/bin/python -m pytest -q tests/test_postgres_integration.py

# Web
cd apps/web && npm run lint && npx tsc --noEmit && npm run build

# Playwright public smoke (stack or CI stub)
cd apps/web && npx playwright install chromium
PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000 npm run test:e2e

./signal smoke   # health + ready + landing + demo curl checks
```

GitHub Actions: `.github/workflows/ci.yml` (API+migrations+Postgres smoke, web lint/build, Playwright).

## GTM checklist (spec Day 14)

See [docs/gtm-day14.md](gtm-day14.md) for payment-link test, demo video script, and social screenshot seeds.
