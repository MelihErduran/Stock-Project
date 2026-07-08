# SignalOS email notifications — Day 12

Day 12 sends a **per-signal email alert** when fusion completes and logs every attempt in the `alerts` table.

Implementation: [`apps/api/app/services/email_alerts.py`](../../apps/api/app/services/email_alerts.py)

## Flow

1. TradingView webhook → orchestrator creates `signal_run`
2. After commit, `send_signal_alert()` runs
3. Email sent via SMTP to founder
4. Row written to `alerts` with `sent`, `failed`, or `skipped`

Signal persistence is **never** rolled back if email fails.

## Environment variables

Add to `apps/api/.env`:

```env
APP_BASE_URL=http://localhost:3000
ALERT_EMAIL_TO=your-email@example.com
ALERT_EMAIL_FROM=alerts@yourdomain.com
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_USE_TLS=true
```

| Variable | Purpose |
|----------|---------|
| `ALERT_EMAIL_TO` | Founder / recipient inbox |
| `ALERT_EMAIL_FROM` | From address (must be allowed by SMTP provider) |
| `SMTP_HOST` / `SMTP_PORT` | Mail server |
| `SMTP_USER` / `SMTP_PASSWORD` | Auth credentials |
| `SMTP_USE_TLS` | `true` for STARTTLS (Gmail, most providers) |
| `APP_BASE_URL` | Link back to signal detail in email body |

If SMTP is not configured, alerts are logged as **`skipped`** (dev-friendly).

## Gmail setup (example)

1. Enable 2FA on your Google account
2. Create an [App Password](https://myaccount.google.com/apppasswords)
3. Set `SMTP_USER` to your Gmail address and `SMTP_PASSWORD` to the app password
4. Use `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USE_TLS=true`

## Email format

**Subject:** `{SYMBOL} — {label} — {confidence}%`

Example: `NVDA — Cautious bullish signal — 72%`

**Body includes:**
- Symbol, signal label, confidence, final score
- Risk level and recommended mode
- Why it fired (`explanation`)
- Watch-only warning when applicable
- Invalidation condition
- Link to `/signals/{id}`
- Compliance footer (not personalized advice)

## Alert log

| Where | What |
|-------|------|
| Postgres `alerts` table | Full audit trail |
| `GET /admin/alerts` | Last 50 rows (API) |
| `/admin` page | Alert log table in UI |

Statuses: `pending`, `sent`, `failed`, `skipped`

## Verify (founder receives real alert)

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
- Email arrives at `ALERT_EMAIL_TO`
- Admin alert log shows row with status **`sent`**

## Tests

```bash
cd apps/api && .venv/bin/python -m pytest tests/test_email_alerts.py -q
```

## Related spec

- §17 Notification specification (Option A: Email)
- Day 12 deliverables: email alert + notification log
- Integration test step 7: notification sends after fusion
