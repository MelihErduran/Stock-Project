# Robinhood account linking (read-only) via SnapTrade

> Status: implemented. Supersedes the "Broker linking (Plaid / SnapTrade)" row in [post-mvp-roadmap.md](post-mvp-roadmap.md) and §8.3 of [spec-v3.md](spec-v3.md).

## Context

Signal OS today only ingests positions by CSV upload or manual entry ([csv_positions.py](../apps/api/app/services/csv_positions.py), [bulk_positions.py](../apps/api/app/services/bulk_positions.py)). That is the single biggest onboarding friction point: a user with 20 holdings has to hand-transcribe ticker, share count, and cost basis before they see any value. [post-mvp-roadmap.md](post-mvp-roadmap.md) already names broker linking (Plaid / SnapTrade) as the intended fix, and [spec-v3.md](spec-v3.md) §8.3 defers it to post-MVP.

This change lets a user securely link their Robinhood account so their real holdings — **ticker, share count, price paid, and date bought** — flow into a portfolio automatically and refresh every day. Scope is strictly read-only: no order placement, no transfers, no write access of any kind.

**Why an aggregator:** Robinhood publishes no developer API. The only way to get read access without storing the user's Robinhood password and MFA seed is through an aggregator that holds a read-only OAuth relationship with Robinhood. SnapTrade is that layer here — the user authenticates on Robinhood's own screens, SnapTrade returns an opaque `userSecret`, and Signal OS never sees a credential. SnapTrade's Robinhood integration is read-only by construction; trading is not offered on it.

**Cost:** free for the first 5 connections, then $1.50 per connected user per month.

---

## Decisions taken

| Question | Decision |
|---|---|
| Provider | SnapTrade, `connectionType: "read"`, `broker: "ROBINHOOD"` |
| Purchase detail | Full per-buy history in a new `broker_lots` table, rolled up into `positions` for the eval pipeline |
| Symbol coverage | Any US-listed equity or ETF. Crypto and options excluded. |
| Portfolio model | Each linked account gets its own broker-owned portfolio, synced in `replace` mode |

---

## On "any ticker they want" — nothing structural blocks it

The 132-symbol allowlist is the *only* hard gate, and it is the wrong kind of gate:

- **Format regex is already permissive.** `SYMBOL_PATTERN` in [auth.py](../apps/api/app/services/auth.py) is `^[A-Z][A-Z0-9.\-]{0,15}$` — `BRK.B`, `RDS-A`, and 16-char tickers all pass today.
- **`require_known_symbol`** ([universe.py](../apps/api/app/services/universe.py)) is the blocker. It is a static text file, not a capability check.
- **Price data is the real boundary.** [daily_bar.py](../apps/api/app/services/daily_bar.py) uses yfinance, which covers essentially all US-listed equities and ETFs. If yfinance has bars, the position is evaluable.
- **Sector metadata already degrades gracefully** — [sector_metadata.py](../apps/api/app/services/sector_metadata.py) falls back to a seed file on Finnhub error.
- **One bad ticker does not cascade.** [portfolio_evaluator.py](../apps/api/app/services/portfolio_evaluator.py) already marks the snapshot `partial` when individual positions fail.
- **Cost is already capped** by per-plan position limits in [entitlements.py](../apps/api/app/services/entitlements.py).

**So: replace the static allowlist with a live resolvability check.** Add `resolve_symbol()` to [universe.py](../apps/api/app/services/universe.py):

1. `validate_symbol()` for format.
2. Fast path: in `universe_symbol_set()` → accept.
3. Otherwise attempt `fetch_latest_daily_bar(symbol)`; accept if bars exist. Memoize results in a process-level TTL cache so this is one yfinance call per new ticker, not per request.
4. Otherwise reject with `no market data for {symbol}` (a much better message than `Unknown symbol`).

Swap `require_known_symbol` → `resolve_symbol` in `parse_position_rows` and `PositionCreate`. Keep `search_symbols` / `GET /universe/symbols` on the curated 132 list — that is autocomplete UX, not validation, and should stay curated.

This benefits manual and CSV entry too, not just the broker sync.

---

## Backend

### Dependencies & config

Add `snaptrade-python-sdk` and `cryptography` to [apps/api/pyproject.toml](../apps/api/pyproject.toml).

> The codebase convention is hand-rolled httpx (see [stripe_billing.py](../apps/api/app/services/stripe_billing.py)). Deviating here deliberately: SnapTrade requires per-request HMAC signing over a canonical `(content, path, query)` payload, which is easy to get subtly wrong and produces opaque 401s. The SDK owns that. Everything else stays in-house.

New fields in [config.py](../apps/api/app/config.py) `Settings` + [.env.example](../.env.example):

```
SNAPTRADE_CLIENT_ID=
SNAPTRADE_CONSUMER_KEY=
SNAPTRADE_WEBHOOK_SECRET=
BROKER_ENCRYPTION_KEY=          # Fernet key, generate with Fernet.generate_key()
```

New `app/services/crypto.py` — a Fernet wrapper (`encrypt_secret` / `decrypt_secret`) keyed off `BROKER_ENCRYPTION_KEY`. This is the codebase's first encryption-at-rest primitive; there is no existing precedent to follow. Fail loudly at import time if the key is missing while a broker connection exists.

### Data model

One Alembic migration, `n4o5p6q7r8s9_broker_connections.py`, `down_revision = "m3n4o5p6q7r8"` (hand-numbered slugs, matching the existing chain). Register both models in [app/models/\_\_init\_\_.py](../apps/api/app/models/__init__.py) or Alembic autogenerate will miss them.

**`broker_connections`** (`app/models/broker_connection.py`)

```
id                        uuid pk
user_id                   uuid fk users cascade
provider                  text not null default 'snaptrade'
broker_slug               text not null default 'ROBINHOOD'
snaptrade_user_id         text not null            -- stable, = str(user.id)
snaptrade_user_secret_enc text not null            -- Fernet-encrypted, never logged
brokerage_authorization_id text                    -- SnapTrade connection id
snaptrade_account_id      text
account_name              text
portfolio_id              uuid fk portfolios null  -- the dedicated synced portfolio
status                    text not null            -- pending|active|broken|disconnected
last_synced_at            timestamptz
last_sync_error           text
created_at / updated_at
unique (user_id, snaptrade_account_id)
```

**`broker_lots`** (`app/models/broker_lot.py`) — this is what actually answers "when and at what price"

```
id                     uuid pk
broker_connection_id   uuid fk broker_connections cascade
portfolio_id           uuid fk portfolios cascade
symbol                 text not null
trade_date             date not null
price                  numeric(20,4) not null
units                  numeric(20,8) not null
snaptrade_activity_id  text not null       -- dedupe key
created_at
unique (broker_connection_id, snaptrade_activity_id)
index (portfolio_id, symbol, trade_date)
```

**`positions` modification:** add `source text not null default 'manual'` (`manual` | `robinhood`). Drives the read-only rendering in the holdings editor. Existing rows default correctly, so this is a safe additive migration.

### SnapTrade client — `app/services/snaptrade.py`

Thin wrapper over the SDK, one function per operation, so tests can mock a single seam:

- `register_user(user)` → `{userId, userSecret}`; encrypt and persist
- `connection_portal_url(connection, redirect_uri)` → `loginSnapTradeUser(broker="ROBINHOOD", connectionType="read", customRedirect=..., connectionPortalVersion="v4", immediateRedirect=True)`
- `list_accounts(connection)`
- `list_positions(connection, account_id)` → `symbol`, `units`, `average_purchase_price`
- `list_activities(connection, account_id, start_date, end_date)` → `trade_date`, `price`, `units`, `type`
- `delete_user(connection)` for disconnect

`connectionType: "read"` is the enforcement point for "no trading" — it is passed at portal-creation time, so trading endpoints are unavailable to the connection regardless of what our code later calls.

### Sync — `app/services/broker_sync.py`

`sync_connection(db, connection)`:

1. **Fetch positions.** Keep only equity/ETF security types (SnapTrade exposes a type code on the symbol object). **Skip the `option_positions` array entirely, and skip crypto types** — this is where the "no crypto" rule is enforced. Drop rows with `units <= 0` (`positions` has a `shares > 0` check constraint).
2. **Fetch activities** since `last_synced_at`, or full history on first sync. Keep `type == "BUY"`. Upsert into `broker_lots`, deduped on `snaptrade_activity_id`.
3. **Roll up to positions rows.** `cost_basis_per_share` = SnapTrade's `average_purchase_price`, falling back to the units-weighted average of known lots if absent. `acquired_date` = earliest BUY `trade_date` for that symbol.
4. **Apply** via `parse_position_rows` → `apply_bulk_positions(mode="replace")` ([bulk_positions.py](../apps/api/app/services/bulk_positions.py)). Reusing this gets validation, rejection reporting, and delete-on-removal for free. Set `source='robinhood'` on the resulting rows.
5. Update `last_synced_at` / `status` / `last_sync_error`.
6. `enqueue_position_change_reeval(...)` so the brief reflects the new holdings.

Sells are not written to `broker_lots` in this pass — position quantities already come from the positions endpoint, so a sold-down holding shrinks correctly. Realized-P&L history is out of scope.

### Routes — `app/routes/brokers.py`, prefix `/v3/brokers`

```
POST   /v3/brokers/robinhood/link          -> {portal_url}; registers SnapTrade user if absent, creates pending connection
GET    /v3/brokers/connections             -> status, account name, last_synced_at, position count
POST   /v3/brokers/connections/{id}/sync   -> 202, enqueues a broker_sync job
DELETE /v3/brokers/connections/{id}        -> SnapTrade delete + mark disconnected (keeps the portfolio and its history)
GET    /v3/portfolios/{id}/positions/{pid}/lots -> purchase history for the detail page
```

Register the router in [main.py](../apps/api/app/main.py) — it is not auto-discovered.

**Webhook** `POST /webhooks/snaptrade` in [routes/webhooks.py](../apps/api/app/routes/webhooks.py). Verify the `Signature` header (HMAC-SHA256 of the raw body with the consumer key) using `hmac.compare_digest` — mirror the Stripe verification already in [stripe_billing.py](../apps/api/app/services/stripe_billing.py). Handle:

- `CONNECTION_ADDED` → create the dedicated portfolio (`"Robinhood — {account_name}"`), mark `active`, enqueue first sync
- `ACCOUNT_HOLDINGS_UPDATED`, `ACCOUNT_TRANSACTIONS_UPDATED` → enqueue sync
- `CONNECTION_BROKEN`, `CONNECTION_FAILED` → `status='broken'`, surface a reconnect prompt in the UI
- `CONNECTION_DELETED` → `status='disconnected'`

Webhooks make the connection feel instant; the daily cron is the reliability backstop.

### Daily refresh

The existing job queue handles this with no new infrastructure:

- Add `"broker_sync"` to the `JOB_TRIGGERS` tuple in [models/evaluation_job.py](../apps/api/app/models/evaluation_job.py). `trigger` is a plain `String` column, so **no migration is needed** for this.
- Branch on trigger in [evaluation_worker.py](../apps/api/app/services/evaluation_worker.py) — route `broker_sync` to `sync_connection`, everything else to `process_evaluation_job` as today.
- New `app/services/broker_sync_enqueue.py` with `enqueue_daily_broker_syncs(db)`, idempotency key `broker_sync:{connection_id}:{ET date}` (same pattern as [nightly_enqueue.py](../apps/api/app/services/nightly_enqueue.py)).
- New `broker-sync-enqueue` subcommand in [cli.py](../apps/api/app/cli.py), alongside `nightly-enqueue`.
- Cron line in [v3-ops.md](v3-ops.md) and [.env.example](../.env.example), scheduled **before** the 05:30 nightly enqueue so fresh holdings feed that day's evaluation:

```cron
0 5 * * 1-5   cd /path/to/apps/api && .venv/bin/python -m app.cli broker-sync-enqueue
```

Add a `./signal broker-sync-enqueue` wrapper in the root [signal](../signal) script for parity with the other job commands. The existing `worker` service in [docker-compose.yml](../docker-compose.yml) drains it unchanged.

---

## Frontend

- **[lib/api.ts](../apps/web/src/lib/api.ts)** — `startRobinhoodLink()`, `fetchBrokerConnections()`, `syncBrokerConnection()`, `disconnectBroker()`, `fetchPositionLots()`, following the existing one-named-function-per-endpoint pattern.
- **[types/v3.ts](../apps/web/src/types/v3.ts)** — `BrokerConnection`, `BrokerLot`; add `source` to the position type.
- **[PortfolioSettingsView.tsx](../apps/web/src/components/v3/PortfolioSettingsView.tsx)** — new `<Card as="section">` "Linked accounts" above Holdings: Connect Robinhood button (redirects to the portal URL), connection status, last synced time, Sync now, Disconnect. Reconnect CTA when `status === 'broken'`.
- **Holdings editor** — when `position.source !== 'manual'`, disable inline edit/delete and show a "Synced from Robinhood" badge.
- **New callback page** `apps/web/src/app/v3/brokers/callback/page.tsx` — the `customRedirect` target. Shows a connecting state, polls `GET /v3/brokers/connections` until `active`, then routes to the dashboard. Add `/v3/brokers` to the protected prefixes in [middleware.ts](../apps/web/src/middleware.ts).
- **[PositionDetailView.tsx](../apps/web/src/components/v3/PositionDetailView.tsx)** — a "Purchase history" table (date, shares, price paid) fed by `broker_lots`. This is the feature the user actually asked for; make sure it is visible, not buried.
- **[onboarding/page.tsx](../apps/web/src/app/v3/onboarding/page.tsx)** — add "Connect Robinhood" as a third import option in step 3, ahead of paste-rows and CSV.

### Copy that becomes false and must change

- **[apps/web/src/app/page.tsx](../apps/web/src/app/page.tsx)** — the landing FAQ currently reads *"Do you connect to my brokerage? No. ... There is no brokerage link, no order routing, and no read access to your accounts."* Rewrite to: optional read-only linking via SnapTrade, no credentials stored by Signal OS, no order routing, disconnect any time. Leaving this stale would be a trust problem, not just a copy nit.
- **[spec-v3.md](spec-v3.md)** §3 and §8.3 — no longer "manual/CSV upload only".
- **[post-mvp-roadmap.md](post-mvp-roadmap.md)** — mark broker linking done; note that per-lot cost basis (§8.4) is now partially delivered for synced portfolios.

---

## Tests

Follow the existing style in [apps/api/tests/](../apps/api/tests/) — detached model factories with `MagicMock` sessions and `app.dependency_overrides`, per [conftest.py](../apps/api/tests/conftest.py). No real DB except the gated integration test.

- `tests/test_broker_sync.py` — SnapTrade payload → positions + lots mapping; **crypto and option positions are dropped**; zero-unit positions dropped; weighted-average fallback when `average_purchase_price` is absent; `acquired_date` = earliest BUY; replace-mode removes sold-out symbols; activity dedupe on re-sync.
- `tests/test_broker_routes.py` — link / list / sync / disconnect against a mocked `app.services.snaptrade` module; a user cannot read or mutate another user's connection.
- `tests/test_snaptrade_webhook.py` — good and bad HMAC signatures; event dispatch for each handled type.
- `tests/test_symbol_resolution.py` — off-universe ticker with bars is accepted; ticker with no bars is rejected; curated-universe fast path makes no yfinance call.
- Extend `tests/test_day8_jobs.py` for the `broker_sync` trigger routing.
- Assert the encrypted `userSecret` never appears in any log line or API response body.

---

## Verification

1. **Credentials** — sign up at snaptrade.com (free tier, 5 connections), put `SNAPTRADE_CLIENT_ID` / `SNAPTRADE_CONSUMER_KEY` in `apps/api/.env`; generate `BROKER_ENCRYPTION_KEY` via `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
2. **Migrate** — `cd apps/api && .venv/bin/alembic upgrade head && .venv/bin/alembic heads` (CI asserts a single head).
3. **Unit tests** — `cd apps/api && .venv/bin/python -m pytest -q`.
4. **End-to-end with a real Robinhood account** — `./signal dev`, log in, Settings → Connect Robinhood. Confirm the portal opens on Robinhood's own auth screens, that no credential ever reaches our API (check server logs), and that the redirect lands on `/v3/brokers/callback`.
5. **Verify the actual requirement** — a portfolio appears with real holdings; each position shows correct share count and average cost; the position detail page lists individual purchases with date and price paid; cross-check two or three against the Robinhood app.
6. **Confirm exclusions** — if the test account holds crypto or options, confirm they are absent from the synced portfolio.
7. **Confirm no write access** — verify the SnapTrade dashboard shows the connection as read-only, and grep the codebase for any trade/order endpoint usage (there should be none).
8. **Daily refresh** — `.venv/bin/python -m app.cli broker-sync-enqueue` then `.venv/bin/python -m app.cli worker --once`; confirm `last_synced_at` advances, re-running enqueue the same day is a no-op (idempotency key), and a new buy in Robinhood appears as a new `broker_lots` row on the next sync.
9. **Disconnect** — confirm the SnapTrade connection is deleted, the stored `userSecret` is removed, and the portfolio remains with its history intact.
10. **Web** — `cd apps/web && npm run lint && npx tsc --noEmit && npm run build`.

---

## Explicitly out of scope

No order placement, no cancellation, no transfers or ACH, no options, no crypto, no realized-P&L or tax-lot accounting for sells, and no brokers other than Robinhood. The SnapTrade connection is created with `connectionType: "read"`, so trading is unavailable at the provider level, not merely unimplemented.
