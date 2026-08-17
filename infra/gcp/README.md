# Google Cloud deployment (XPRIZE minimum eligibility)

Deploy Signal OS to **Cloud Run + Cloud Scheduler + Postgres** so AI agents run in production on Google Cloud.

## Quick path

```bash
# 1. Install gcloud: https://cloud.google.com/sdk/docs/install
gcloud auth login
gcloud config set project YOUR_PROJECT_ID

# 2. Configure secrets
cd infra/gcp
cp env.example .env
# Edit .env — DATABASE_URL, SESSION_SECRET, CRON_SECRET, GEMINI_API_KEY, Stripe keys

# 3. Enable APIs, IAM, and deploy
chmod +x *.sh
./setup-apis.sh
./setup-iam.sh
./deploy.sh

# 4. After deploy prints API_URL / WEB_URL, update .env and redeploy API if CORS changed
./setup-scheduler.sh

# 5. Verify
API_URL=https://... WEB_URL=https://... ./verify-deployment.sh
```

**Done when:** `WEB_URL/v3/demo` loads, `API_URL/health` returns ok, one Scheduler job succeeds (check Cloud Logging).

## Architecture (minimum)

| Component | GCP product | Role |
|-----------|-------------|------|
| API | Cloud Run | FastAPI + Stripe webhooks + cron HTTP endpoints |
| Web | Cloud Run | Next.js (`/v3/demo`, onboarding, dashboard) |
| Jobs | Cloud Scheduler | POST to `/internal/cron/*` (replaces crontab) |
| Database | Cloud SQL Postgres **or** Neon/Supabase | Same schema as local |
| Logs | Cloud Logging | Worker + Gemini call evidence |

Optional: long-running **worker** Cloud Run service with `python -m app.cli worker`. For eligibility, Scheduler hitting `/internal/cron/worker?max_jobs=20` every minute is enough.

## Database options

**Fastest:** [Neon](https://neon.tech) or Supabase — paste connection string as `DATABASE_URL` in `.env`. Use `postgresql+psycopg://...` format.

**Fully on GCP:** Create Cloud SQL Postgres, set `CLOUD_SQL_INSTANCE=project:region:instance` in `.env`, and use Cloud SQL Auth Proxy socket in `DATABASE_URL`:

```text
postgresql+psycopg://USER:PASS@/signalos?host=/cloudsql/PROJECT:REGION:INSTANCE
```

Run migrations automatically on API container start (`RUN_MIGRATIONS=true`).

## Cron HTTP endpoints

Cloud Scheduler calls these with header `X-Cron-Secret: $CRON_SECRET`:

| Endpoint | Schedule (ET) | Action |
|----------|---------------|--------|
| `POST /internal/cron/broker-sync-enqueue` | 05:00 weekdays | Enqueue broker sync jobs |
| `POST /internal/cron/nightly-enqueue` | 05:30 weekdays | Enqueue nightly evaluations |
| `POST /internal/cron/worker?max_jobs=20` | Every minute | Process job queue |
| `POST /internal/cron/digest-hourly` | :05 each hour | Send morning digests |

Local equivalent: `./signal nightly-enqueue`, `./signal worker --max-jobs 20`, etc. (see [v3-ops.md](../docs/v3-ops.md)).

## Stripe webhook (production)

After deploy, register in Stripe Dashboard (live mode):

- URL: `https://YOUR-API-URL/webhooks/stripe`
- Events: `checkout.session.completed`, `customer.subscription.updated`, `customer.subscription.deleted`

Set `STRIPE_WEBHOOK_SECRET` on Cloud Run and redeploy. See [hackathon-submission/stripe-live-setup.md](../docs/hackathon-submission/stripe-live-setup.md).

## Environment variables

| Variable | Required | Notes |
|----------|----------|-------|
| `DATABASE_URL` | yes | Postgres connection |
| `SESSION_SECRET` | yes | 32+ random chars |
| `CRON_SECRET` | yes | Protects `/internal/cron/*` |
| `GEMINI_API_KEY` | yes | Live agent evaluations |
| `CORS_ORIGINS` | yes in prod | Web Cloud Run URL |
| `APP_BASE_URL` | yes | Web URL for emails/Stripe return |
| `STRIPE_*` | for revenue | Live keys + price IDs |

Generate cron secret:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

## Evidence for judges

- **Cloud Logging:** Cloud Run → Logs → filter `cron worker` or `portfolio_evaluator`
- **DB:** Admin API `GET /admin/evidence/production-run` (latest completed eval with AI biases)
- **UI:** `/v3/admin/evidence` (admin login)

See [hackathon-submission/ai-production-evidence.md](../docs/hackathon-submission/ai-production-evidence.md).

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `/ready` 503 | Check `DATABASE_URL`, Cloud SQL connection, migrations |
| CORS errors from web | Set `CORS_ORIGINS` to exact web URL, redeploy API |
| Cron 401 | Match `CRON_SECRET` on Cloud Run and Scheduler job headers |
| Evaluations fail | Confirm `GEMINI_API_KEY`; paid plan for `live_agents=True` |
| `gcloud builds submit` PERMISSION_DENIED | Run `./setup-iam.sh` |
| `44759222735-compute@...` storage.objects.get denied | Run `./setup-iam.sh` (grants Cloud Build + compute SA bucket access) |
| Build fails pushing to Artifact Registry | Run `./setup-iam.sh` (grants compute SA `artifactregistry.writer`) |
| Container failed to start on PORT=8000 | Check Cloud Run logs; often bad `DATABASE_URL` (password with `=` needs `--env-vars-file`) or Supabase SSL |
