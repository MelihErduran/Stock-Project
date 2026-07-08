# SignalOS evidence dashboard — Day 13

Hackathon submission page showing AI operations and business traction metrics.

Implementation: [`apps/api/app/services/evidence.py`](../../apps/api/app/services/evidence.py)  
UI: [`apps/web/src/app/evidence/page.tsx`](../../apps/web/src/app/evidence/page.tsx)

## Metrics

### Operations (from live database)

| Metric | Definition |
|--------|------------|
| Agent runs today / total | `signal_runs` count (one pipeline run per webhook) |
| Signals generated | Same as agent runs (one fused signal per run) |
| Alerts sent | `alerts` where `status = sent` |
| Agent outputs | Total rows in `agent_outputs` |
| Risk blocks | `signal_runs` with `high_risk_no_trade` |
| News analyzed | Sum of `sources` array lengths on `news_agent` rows |
| Agent runs by day | Last 7 days grouped by date |

### Business (manual + feedback table)

| Metric | Definition |
|--------|------------|
| Active users | `evidence_settings.active_users` (founder-editable) |
| Revenue total | `evidence_settings.revenue_total` USD (founder-editable) |
| Testimonials | Count of rows in `feedback` |

## API

| Endpoint | Purpose |
|----------|---------|
| `GET /admin/evidence` | Full evidence payload for dashboard |
| `PATCH /admin/evidence/settings` | Update `active_users`, `revenue_total` |
| `GET /admin/feedback` | List testimonials |
| `POST /admin/feedback` | Add testimonial |

## Updating business metrics

On `/evidence`, use **Update business metrics** to enter:
- Active beta users
- Total revenue (manual entry for hackathon; Stripe optional later)

Use **Add testimonial** to store quotes for screenshot evidence.

## Screenshot checklist

Open `http://localhost:3000/evidence` and capture:

1. Operations grid (agent runs, signals, alerts)
2. Business evidence (users, revenue, testimonial count)
3. At least one testimonial quote
4. Optional: agent runs by day strip

Keep `/admin` for operational logs (webhooks, email alert status).

## Verify

```bash
cd apps/api && .venv/bin/alembic upgrade head
./signal stop && ./signal start

# Populate signals (optional)
SECRET="$(grep -E '^TRADINGVIEW_WEBHOOK_SECRET=' apps/api/.env | cut -d= -f2- | tr -d "\"'" | head -1)"
curl -fsS -X POST "http://localhost:8000/webhooks/tradingview?secret=${SECRET}" \
  -H "Content-Type: application/json" \
  -d '{"symbol":"NVDA","timeframe":"1D","signal":"bullish","technical_score":78,"trend_score":1,"momentum_score":1,"volume_score":1,"relative_volume":2.4,"atr":12.5,"price":125.50,"bar_time":"2026-07-06T12:00:00Z"}'

open http://localhost:3000/evidence
```

Set users/revenue on the page, add a testimonial, then screenshot for submission.

## Related spec

- §13.7 `GET /admin/evidence`
- Page 5: AI operations / evidence dashboard
- Day 13 acceptance: founder can screenshot evidence
