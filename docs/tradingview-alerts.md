# TradingView Alert Setup

SignalOS receives technical signals from TradingView via webhook. The Pine Script indicator lives at [`tradingview/signalos.pine`](../tradingview/signalos.pine).

## 1. Add the indicator to your chart

1. Open [TradingView](https://www.tradingview.com/) and load a chart (e.g. NVDA).
2. Open **Pine Editor** (bottom panel).
3. Paste the contents of `tradingview/signalos.pine`.
4. Click **Add to chart**.

You should see the indicator listed as **SignalOS Technical Signals**. When conditions trigger, markers appear on the chart:

| Signal | Buy marker | Sell marker |
|--------|-----------|-------------|
| EMA | Blue triangle up | Blue triangle down |
| RSI | Orange circle below bar | Orange circle above bar |
| MACD | Purple diamond below bar | Purple diamond above bar |
| Relative volume | Green square below bar | Green square above bar |

Use the indicator **Settings** to enable/disable each signal family or adjust periods.

## 2. Expose your local API (development)

TradingView cannot reach `localhost`. Use the built-in tunnel helper:

```bash
# Starts ngrok and prints a ready-to-paste webhook URL (secret read from apps/api/.env)
./signal tunnel
```

That prints a full URL like:

```
https://abc123.ngrok-free.app/webhooks/tradingview?secret=your-secret-from-env
```

Paste that into TradingView alert **Webhook URL**. Re-run `./signal tunnel` whenever ngrok restarts (free tier URLs change).

Other useful commands:

```bash
./signal webhook        # show current webhook URL again
./signal test-webhook   # send a test alert through the tunnel
./signal status         # check api, web, and ngrok
```

Manual ngrok (optional):

```bash
ngrok http 8000
```

Copy the HTTPS URL ngrok gives you (e.g. `https://abc123.ngrok-free.app`).

## 3. Create a TradingView alert

1. Click **Alert** (clock icon) → **Create Alert**.
2. **Condition:** SignalOS Technical Signals → **Any alert() function call**.
3. **Notifications:** enable **Webhook URL**.
4. **Webhook URL:**

```
https://<your-ngrok-host>/webhooks/tradingview?secret=dev-secret-change-me
```

Replace `<your-ngrok-host>` with your tunnel hostname. The `secret` query param must match `TRADINGVIEW_WEBHOOK_SECRET` in `apps/api/.env`.

5. Set **Message** to: `{{message}}` (TradingView sends the JSON built by the Pine `alert()` call).
6. **Trigger:** Once Per Bar Close.
7. Click **Create**.

When a signal fires, TradingView POSTs the JSON message body to your webhook URL.

## 4. JSON payload schema

The alert message must be valid JSON matching the SignalOS webhook schema:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | yes | Ticker symbol, max 16 chars (API uppercases) |
| `signal_type` | string | yes | One of: `buy`, `sell`, `hold`, `watch` |
| `title` | string | yes | Short headline, max 256 chars |
| `summary` | string | no | Detail text; defaults to `""` |
| `confidence` | integer | no | 0–100; defaults to `50` |

The secret is **not** in the JSON body. Pass it as a query parameter on the webhook URL (see above), or via the `X-Webhook-Secret` header when testing with curl.

## 5. Per-signal JSON examples

### EMA — bullish crossover (buy)

```json
{
  "symbol": "NVDA",
  "signal_type": "buy",
  "title": "EMA bullish crossover",
  "summary": "EMA(9) crossed above EMA(21)",
  "confidence": 75
}
```

### EMA — bearish crossover (sell)

```json
{
  "symbol": "NVDA",
  "signal_type": "sell",
  "title": "EMA bearish crossover",
  "summary": "EMA(9) crossed below EMA(21)",
  "confidence": 75
}
```

### RSI — crosses above oversold (buy)

```json
{
  "symbol": "AAPL",
  "signal_type": "buy",
  "title": "RSI bullish crossover",
  "summary": "RSI(14) crossed above 30",
  "confidence": 70
}
```

### RSI — crosses below overbought (sell)

```json
{
  "symbol": "AAPL",
  "signal_type": "sell",
  "title": "RSI bearish crossover",
  "summary": "RSI(14) crossed below 70",
  "confidence": 70
}
```

### MACD — line crosses above signal (buy)

```json
{
  "symbol": "MSFT",
  "signal_type": "buy",
  "title": "MACD bullish crossover",
  "summary": "MACD line crossed above signal line",
  "confidence": 72
}
```

### MACD — line crosses below signal (sell)

```json
{
  "symbol": "MSFT",
  "signal_type": "sell",
  "title": "MACD bearish crossover",
  "summary": "MACD line crossed below signal line",
  "confidence": 72
}
```

### Relative volume — spike on up bar (buy)

```json
{
  "symbol": "TSLA",
  "signal_type": "buy",
  "title": "Relative volume spike (bullish)",
  "summary": "Volume 2.15x above 20-bar average on up bar",
  "confidence": 68
}
```

### Relative volume — spike on down bar (sell)

```json
{
  "symbol": "TSLA",
  "signal_type": "sell",
  "title": "Relative volume spike (bearish)",
  "summary": "Volume 2.15x above 20-bar average on down bar",
  "confidence": 68
}
```

## 6. Test locally with curl (no TradingView)

Header-based secret (Day 3 style):

```bash
curl -X POST http://localhost:8000/webhooks/tradingview \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Secret: dev-secret-change-me" \
  -d '{
    "symbol": "NVDA",
    "signal_type": "buy",
    "title": "EMA bullish crossover",
    "summary": "EMA(9) crossed above EMA(21)",
    "confidence": 75
  }'
```

Query-param secret (TradingView style):

```bash
curl -X POST "http://localhost:8000/webhooks/tradingview?secret=dev-secret-change-me" \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "NVDA",
    "signal_type": "buy",
    "title": "MACD bullish crossover",
    "summary": "MACD line crossed above signal line",
    "confidence": 72
  }'
```

Confirm the signal was stored:

```bash
curl http://localhost:8000/signals
```

Refresh [http://localhost:3000](http://localhost:3000) to see the new card on the dashboard.

## 7. Troubleshooting

| Problem | Likely cause | Fix |
|---------|-------------|-----|
| `401 Missing webhook secret` | No secret in header or URL | Add `?secret=...` to webhook URL or `X-Webhook-Secret` header |
| `401 Invalid webhook secret` | Secret mismatch | Match URL/header secret to `TRADINGVIEW_WEBHOOK_SECRET` in `.env` |
| `422` validation error | Malformed JSON or bad `signal_type` | Ensure valid JSON; `signal_type` must be `buy`, `sell`, `hold`, or `watch` |
| TradingView alert never arrives | localhost not reachable | Use ngrok or deploy API to a public HTTPS host |
| No markers on chart | Conditions not met yet | Scroll back in history, or lower RSI/rel-volume thresholds in indicator settings |
| Alert fires but no dashboard card | API not running or DB issue | Run `./signal status`; check `.signal/api.log` |
