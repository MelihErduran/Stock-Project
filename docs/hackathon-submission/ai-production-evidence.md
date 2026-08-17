# Production AI evidence

Prove agents ran **in production on Google Cloud** and made real decisions (bias, headline, risk flags)—not localhost, not manual DB edits.

## What to capture

1. **Cloud Logging** — worker + Gemini evaluation lines
2. **Database** — `evaluation_jobs`, `position_evaluations`, `portfolio_snapshots`
3. **Admin UI** — `/v3/admin/evidence` and production-run API

## Step 1 — Ensure live agents

Paid plan (`personal` or `investor`) sets `live_agents=True` in entitlements. Free tier uses fallback agents only—not sufficient for “AI in production” claim.

Complete one [live Stripe checkout](stripe-live-setup.md) or upgrade test user in staging only if narrative discloses it (prefer real payment).

## Step 2 — Trigger an evaluation

**Option A — Nightly (automatic)**  
Wait for Cloud Scheduler → `nightly-enqueue` → `worker` jobs. Check Cloud Logging next morning.

**Option B — Manual refresh (faster)**  
Log in on public URL → dashboard → **Refresh portfolio** (if quota allows).

**Option C — Cron (admin)**  
```bash
curl -X POST "$API_URL/internal/cron/nightly-enqueue" -H "X-Cron-Secret: $CRON_SECRET"
curl -X POST "$API_URL/internal/cron/worker?max_jobs=5" -H "X-Cron-Secret: $CRON_SECRET"
```

## Step 3 — Cloud Logging screenshots

1. GCP Console → **Logging** → Logs Explorer
2. Filter:
   ```
   resource.type="cloud_run_revision"
   resource.labels.service_name="signalos-api"
   (textPayload:"portfolio_evaluator" OR textPayload:"cron worker" OR textPayload:"gemini")
   ```
3. Screenshot lines showing:
   - Job claimed / finished
   - Agent or fusion step (timestamp visible)

## Step 4 — Database screenshots

Run against production Postgres (read-only):

```sql
SELECT id, portfolio_id, trigger, status, finished_at
FROM evaluation_jobs
WHERE status = 'done'
ORDER BY finished_at DESC
LIMIT 5;

SELECT symbol, status, bias_1d, card_summary, evaluated_at
FROM position_evaluations
WHERE portfolio_snapshot_id = '<snapshot_id>'
ORDER BY symbol
LIMIT 10;

SELECT id, snapshot_date, status, portfolio_verdict
FROM portfolio_snapshots
WHERE status IN ('done', 'partial')
ORDER BY snapshot_date DESC
LIMIT 3;
```

Redact emails if shown in joins.

## Step 5 — Admin API (structured evidence)

As admin:

```bash
curl -s "$API_URL/admin/evidence/production-run" -H "Cookie: session=..." | jq
```

Returns latest completed job with sample positions (`bias_1d`, `card_summary`).

Also open `/v3/admin/evidence` in browser and screenshot metric cards.

## Step 6 — Video segment

Include **~10 seconds** of logs or evidence page in the 3-minute video (see [video-script.md](video-script.md)).

## Done when

- [ ] Timestamped run where `evaluation_jobs.status = done`
- [ ] `position_evaluations` rows with non-null `bias_1d` / `card_summary` from live pipeline
- [ ] Cloud Logging screenshot from Cloud Run (not local terminal)
- [ ] Evidence referenced in Devpost upload or video
