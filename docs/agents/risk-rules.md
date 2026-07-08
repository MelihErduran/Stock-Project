# SignalOS risk rules — Day 9

Day 9 centralizes override logic in the Risk Agent per spec §14.6 and feeds Fusion v4 per §14.7.

## Rules

| Trigger | Effect |
|---------|--------|
| FOMC within 24h (`macro.regime_label == event_risk_high`) | confidence cap **0.55**, high penalty, **watch only** |
| Earnings within 48h (`fundamentals.earnings_risk_flag`) | confidence cap **0.60**, penalty increase |
| Relative volume &lt; 1.0 | penalty increase |
| High agent disagreement | penalty increase |
| Weak/missing news or fundamentals | `needs_human_review`, penalty increase |
| Elevated ATR (&gt; 15) | penalty increase |

## Watch-only override

`no_trade_flag=true` when:

- FOMC event risk is high, or
- risk penalty ≥ 70, or
- earnings risk plus another material risk factor

Fusion v4 then sets:

- `signal_label = high_risk_no_trade`
- `recommended_mode = watch_only`

Dashboard maps this to signal type **watch** and title **High risk — watch only**.

## Fusion v4 formula

```text
base = 0.30*technical + 0.20*news + 0.15*fundamentals + 0.15*macro
final_score = clamp(round(base - 0.20*risk_penalty), -100, 100)
```

## Dev tip: force watch only (FOMC)

Send a webhook with `bar_time` within 24h of seeded FOMC (`2026-07-30`):

```bash
SECRET="$(grep -E '^TRADINGVIEW_WEBHOOK_SECRET=' apps/api/.env | cut -d= -f2- | tr -d "\"'" | head -1)"

curl -fsS -X POST "http://localhost:8000/webhooks/tradingview?secret=${SECRET}" \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "NVDA",
    "timeframe": "1D",
    "signal": "bullish",
    "technical_score": 78,
    "trend_score": 1,
    "momentum_score": 1,
    "volume_score": 1,
    "relative_volume": 2.4,
    "atr": 12.5,
    "bar_time": "2026-07-29T12:00:00Z"
  }'
```

## Dev tip: earnings + low volume watch only

Use earnings-risk `bar_time` near `2026-08-26` for NVDA and set `"relative_volume": 0.8`.

## Deferred

- Backtested threshold tuning
- Sector-specific risk weighting
- Day 10 agent vote table UI
