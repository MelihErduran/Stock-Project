# SignalOS MVP technical indicators

SignalOS Day 5 uses five indicators from the Pine technical layer ([`apps/pine/signalos_technical_layer.pine`](../../apps/pine/signalos_technical_layer.pine)). Each maps to a component score in the TradingView webhook payload.

## Selected indicators

| Indicator | Role | Component |
|-----------|------|-----------|
| **EMA (fast/slow)** | Trend direction | `trend_score` (-1, 0, +1) |
| **RSI + MACD** | Momentum confirmation | `momentum_score` (-1, 0, +1) |
| **Relative volume** | Participation on the move | `volume_score` (-1, 0, +1) |
| **ATR (14)** | Volatility context for invalidation | `atr` field |
| **Composite** | Weighted blend from Pine | `technical_score` (0–100) + `signal` |

## Why these five

1. **EMA** — Simple, widely understood trend filter; aligns with retail chart literacy.
2. **RSI + MACD** — Momentum pair reduces single-indicator false positives; both are standard on TradingView.
3. **Relative volume** — Confirms whether price moves have participation; core to the product thesis (volume + chart).
4. **ATR** — Gives the Technical Agent and Fusion Agent volatility context for risk notes and invalidation language without requiring live price feeds in Day 5.
5. **Composite score in Pine** — Keeps webhook payload stable; agents interpret and normalize to the -100..+100 contract.

## Deferred for later days

- Supertrend, Bollinger Bands, VWAP — useful extensions once News/Macro/Risk agents add cross-checks.
- Intraday multi-timeframe fusion — after signal detail and paper-trade flows exist.

## References

- [docs/tradingview-alerts.md](../tradingview-alerts.md) — webhook JSON schema
- [docs/spec.md](../spec.md) §14.2 — Technical Agent specification
