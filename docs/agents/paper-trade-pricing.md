# SignalOS paper trade pricing — Day 11

Day 11 paper trades use **automatic entry and exit prices** so users can open and close positions without typing quotes. The model is implemented in [`apps/api/app/services/price_model.py`](../../apps/api/app/services/price_model.py) and wired through [`apps/api/app/services/paper_trades.py`](../../apps/api/app/services/paper_trades.py).

## Why GBM (not literal Black-Scholes)

**Black-Scholes** prices *options* on an underlying that follows geometric Brownian motion (GBM). For spot **equity** paper trades we simulate the underlying directly with GBM — the same stochastic process assumption that Black-Scholes builds on.

```text
dS = μ·S·dt + σ·S·dW
```

Discrete exit simulation:

```text
S_exit = S_entry · exp((μ − ½σ²)·T + σ·√T·Z)
```

| Symbol | Meaning |
|--------|---------|
| `S_entry` | Resolved entry price |
| `S_exit` | Model exit price at close |
| `μ` | Annualized drift from `final_score` |
| `σ` | Annualized volatility from ATR |
| `T` | Holding period in trading years (min 1 day) |
| `Z` | Standard normal shock (deterministic per trade) |

## Entry price resolution

On `POST /paper-trades`, entry is resolved in order:

1. **`technical_signals.price`** — from TradingView webhook field `price`
2. **Symbol reference table** — demo spot for seeded watchlist tickers
3. **`ATR × 10`** — rough proxy when only volatility is known
4. **Fail** — `400` if none of the above apply (unknown symbol, no data)

### Reference prices (demo)

| Symbol | Reference |
|--------|-----------|
| NVDA | 125.50 |
| AAPL | 190.25 |
| TSLA | 248.00 |
| MSFT | 420.10 |
| AMZN | 178.40 |

## Exit price (GBM simulation)

On `PATCH /paper-trades/{id}/close` with no `exit_price`, the API:

1. Loads the linked `signal_run` for `final_score`
2. Loads linked `technical_signal` for `atr` (if any)
3. Computes `σ` from `ATR / price`, annualized with √252, clamped to **12%–90%**
4. Computes `μ` from `final_score`: `(score / 100) × 0.20` → **±20%** annual drift
5. Uses elapsed time since entry as `T` (minimum **1 trading day**)
6. Draws `Z` deterministically from `sha256(trade_id)` so the same trade gets a stable shock

Open trades expose a preview as `estimated_exit_price` (what close would use *right now*).

## P/L calculation

| Direction | P/L % |
|-----------|-------|
| Long | `(exit − entry) / entry × 100` |
| Short | `(entry − exit) / entry × 100` |

Direction is derived from `signal_label`: bearish labels → short, otherwise long.

## API surface

| Endpoint | Pricing behavior |
|----------|------------------|
| `POST /paper-trades` | Auto entry; optional manual `entry_price` override |
| `GET /paper-trades` | Open rows include `estimated_exit_price`, `pricing_model: "gbm"` |
| `PATCH /paper-trades/{id}/close` | Auto exit when `exit_price` omitted |
| `GET /signals/{id}` | `derived_entry_price` + paper trade with model preview |

## UI

- Signal detail: **Open paper trade** (no price input)
- Open trade: shows **Model exit (GBM)** preview
- Close: **Close at model price** (no exit input)
- `/paper-trades`: same one-click close on open rows

Watch-only signals (`high_risk_no_trade` / `watch_only`) cannot open paper trades.

## Dev tip: full flow with webhook price

```bash
SECRET="$(grep -E '^TRADINGVIEW_WEBHOOK_SECRET=' apps/api/.env | cut -d= -f2- | tr -d "\"'" | head -1)"
curl -fsS -X POST "http://localhost:8000/webhooks/tradingview?secret=${SECRET}" \
  -H "Content-Type: application/json" \
  -d '{"symbol":"NVDA","timeframe":"1D","signal":"bullish","technical_score":78,"trend_score":1,"momentum_score":1,"volume_score":1,"relative_volume":2.4,"atr":12.5,"price":125.50,"bar_time":"2026-07-06T12:00:00Z"}'
```

Then open `/signals/<id>` → **Open paper trade** → **Close at model price** → check P/L on `/paper-trades`.

## Limitations (MVP)

- Reference prices are static demo values, not live market data.
- GBM is a research simulation, not a forecast or execution price.
- Deterministic `Z` keeps demos reproducible; production could use live quotes or stochastic draws per close.
- Manual `entry_price` / `exit_price` overrides remain supported in the API for testing.

## Related spec

- §11.6 Paper trade schema
- §13.6 Paper trade endpoints
- Day 11 deliverables: open, track entry, show open trades, close manually (UI uses model close)
