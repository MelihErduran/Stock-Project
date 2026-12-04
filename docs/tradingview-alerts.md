# TradingView Alert Setup

SignalOS receives technical signals from TradingView via webhook. The Pine Script indicator lives at [`apps/pine/signalos_technical_layer.pine`](../apps/pine/signalos_technical_layer.pine).

## 1. Add the indicator to your chart

1. Open [TradingView](https://www.tradingview.com/) and load a chart (e.g. NVDA).
2. Open **Pine Editor** (bottom panel).
3. Paste the contents of `apps/pine/signalos_technical_layer.pine`.
4. Click **Add to chart**.

You should see the indicator listed as **SignalOS Technical Layer**. When conditions trigger, markers appear on the chart:

| Signal | Buy marker | Sell marker |
|--------|-----------|-------------|
| EMA | Blue triangle up | Blue triangle down |
| RSI | Orange circle below bar | Orange circle above bar |
| MACD | Purple diamond below bar | Purple diamond above bar |
| Relative volume | Green square below bar | Green square above bar |

The script computes composite `technical_score`, component scores, and ATR each bar. When any indicator fires, one spec-shaped JSON alert is sent.

## 2. Expose your local API (development)

TradingView cannot reach `localhost`. Use the built-in tunnel helper:

```bash
./signal tunnel
```

That prints a full URL like:

```
https://abc123.ngrok-free.app/webhooks/tradingview?secret=your-secret-from-env
```

Other useful commands:

```bash
./signal webhook        # show current webhook URL again
./signal test-webhook   # send a test alert through the tunnel
./signal status         # check api, web, and ngrok
```

## 3. Create a TradingView alert

1. Click **Alert** → **Create Alert**.
2. **Condition:** SignalOS Technical Layer → **Any alert() function call**.
3. Enable **Webhook URL**:

```
https://<your-ngrok-host>/webhooks/tradingview?secret=YOUR_SECRET
```

4. **Message:** `{{message}}`
5. **Trigger:** Once Per Bar Close.
6. Click **Create**.

## 4. JSON payload schema (App Spec §13.2)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | yes | Ticker, max 16 chars |
| `timeframe` | string | yes | Chart interval, e.g. `1D`, `15` |
| `signal` | string | yes | `bullish`, `bearish`, or `neutral` |
| `technical_score` | integer | yes | 0–100 composite score |
| `trend_score` | integer | yes | -1, 0, or 1 |
| `momentum_score` | integer | yes | -1, 0, or 1 |
| `volume_score` | integer | yes | -1, 0, or 1 |
| `relative_volume` | number | yes | Volume vs SMA ratio |
| `atr` | number | no | ATR value |
| `bar_time` | string | yes | ISO 8601 bar close time |

The webhook secret is **not** in the JSON body. Pass it via `?secret=` on the webhook URL or `X-Webhook-Secret` header.

## 5. Example payload

```json
{
  "symbol": "NVDA",
  "timeframe": "1D",
  "signal": "bullish",
  "technical_score": 78,
  "trend_score": 1,
  "momentum_score": 1,
  "volume_score": 1,
  "relative_volume": 2.4,
  "atr": 12.5,
  "bar_time": "2026-07-06T20:00:00Z"
}
```

## 6. Test locally with curl

```bash
curl -X POST "http://localhost:8000/webhooks/tradingview?secret=dev-secret-change-me" \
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
    "bar_time": "2026-07-06T20:00:00Z"
  }'
```

Expected: `202` with `{"id":"<uuid>","status":"accepted"}`.

Then check:

```bash
curl http://localhost:8000/admin/technical-signals
curl http://localhost:8000/signals
```

- Admin receipts: [http://localhost:3000/admin](http://localhost:3000/admin)
- Dashboard cards: [http://localhost:3000](http://localhost:3000) (may take a second for background processing)

Or run: `./signal test-webhook`

## 7. Troubleshooting

| Problem | Likely cause | Fix |
|---------|-------------|-----|
| `401` | Secret mismatch | Match `?secret=` to `TRADINGVIEW_WEBHOOK_SECRET` in `apps/api/.env` |
| `503` | Secret not set on the API | Set `TRADINGVIEW_WEBHOOK_SECRET` in `apps/api/.env` and restart the API |
| `422` | Invalid JSON or scores | `signal` must be bullish/bearish/neutral; component scores -1/0/1 |
| `202` but no dashboard card | Background task delay | Wait 1–2s and refresh; check `.signal/api.log` |
| TradingView never arrives | localhost unreachable | Use `./signal tunnel` |
| No markers | Conditions not met | Scroll back in history or use shorter timeframe |
