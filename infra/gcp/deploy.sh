#!/usr/bin/env bash
# Deploy Signal OS API + web to Google Cloud Run (minimum XPRIZE eligibility).
#
# Prerequisites:
#   - gcloud CLI authenticated: gcloud auth login && gcloud config set project $GCP_PROJECT
#   - APIs enabled (run once): ./setup-apis.sh
#   - infra/gcp/.env filled from env.example (DATABASE_URL, secrets, etc.)
#
# Usage:
#   cd infra/gcp && cp env.example .env && $EDITOR .env
#   ./deploy.sh
#   ./setup-scheduler.sh   # after API_URL is known

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"

if [[ -f "$SCRIPT_DIR/.env" ]]; then
  # shellcheck disable=SC1091
  source "$SCRIPT_DIR/.env"
fi

: "${GCP_PROJECT:?Set GCP_PROJECT in infra/gcp/.env}"
: "${GCP_REGION:=us-central1}"
: "${ARTIFACT_REPO:=signalos}"
: "${API_SERVICE:=signalos-api}"
: "${WEB_SERVICE:=signalos-web}"
: "${DATABASE_URL:?Set DATABASE_URL in infra/gcp/.env}"
: "${SESSION_SECRET:?Set SESSION_SECRET in infra/gcp/.env}"
: "${CRON_SECRET:?Set CRON_SECRET in infra/gcp/.env}"
: "${GEMINI_API_KEY:?Set GEMINI_API_KEY in infra/gcp/.env}"

IMAGE="$GCP_REGION-docker.pkg.dev/$GCP_PROJECT/$ARTIFACT_REPO/signalos-api:latest"
WEB_IMAGE="$GCP_REGION-docker.pkg.dev/$GCP_PROJECT/$ARTIFACT_REPO/signalos-web:latest"

log() { printf 'deploy: %s\n' "$*"; }

yaml_escape() {
  local value="$1"
  value="${value//\\/\\\\}"
  value="${value//\"/\\\"}"
  printf '%s' "$value"
}

write_env_vars_file() {
  local path="$1"
  local cors="$2"
  local app_base="$3"
  {
    printf 'DATABASE_URL: "%s"\n' "$(yaml_escape "$DATABASE_URL")"
    printf 'ENVIRONMENT: "production"\n'
    printf 'SESSION_SECRET: "%s"\n' "$(yaml_escape "$SESSION_SECRET")"
    printf 'CRON_SECRET: "%s"\n' "$(yaml_escape "$CRON_SECRET")"
    printf 'GEMINI_API_KEY: "%s"\n' "$(yaml_escape "$GEMINI_API_KEY")"
    printf 'APP_BASE_URL: "%s"\n' "$(yaml_escape "$app_base")"
    printf 'CORS_ORIGINS: "%s"\n' "$(yaml_escape "$cors")"
    printf 'RUN_MIGRATIONS: "true"\n'
    [[ -n "${STRIPE_SECRET_KEY:-}" ]] && \
      printf 'STRIPE_SECRET_KEY: "%s"\n' "$(yaml_escape "$STRIPE_SECRET_KEY")"
    [[ -n "${STRIPE_WEBHOOK_SECRET:-}" ]] && \
      printf 'STRIPE_WEBHOOK_SECRET: "%s"\n' "$(yaml_escape "$STRIPE_WEBHOOK_SECRET")"
    [[ -n "${STRIPE_PRICE_PERSONAL:-}" ]] && \
      printf 'STRIPE_PRICE_PERSONAL: "%s"\n' "$(yaml_escape "$STRIPE_PRICE_PERSONAL")"
    [[ -n "${STRIPE_PRICE_INVESTOR:-}" ]] && \
      printf 'STRIPE_PRICE_INVESTOR: "%s"\n' "$(yaml_escape "$STRIPE_PRICE_INVESTOR")"
    [[ -n "${ADMIN_EMAILS:-}" ]] && \
      printf 'ADMIN_EMAILS: "%s"\n' "$(yaml_escape "$ADMIN_EMAILS")"
    [[ -n "${FINNHUB_API_KEY:-}" ]] && \
      printf 'FINNHUB_API_KEY: "%s"\n' "$(yaml_escape "$FINNHUB_API_KEY")"
  } > "$path"
}

log "Ensuring Artifact Registry repo exists"
gcloud artifacts repositories describe "$ARTIFACT_REPO" \
  --location="$GCP_REGION" \
  --project="$GCP_PROJECT" 2>/dev/null \
  || gcloud artifacts repositories create "$ARTIFACT_REPO" \
    --repository-format=docker \
    --location="$GCP_REGION" \
    --project="$GCP_PROJECT"

log "Building API image"
gcloud builds submit "$ROOT_DIR" \
  --project="$GCP_PROJECT" \
  --config="$SCRIPT_DIR/cloudbuild-api.yaml" \
  --substitutions="_IMAGE=$IMAGE"

CORS="${CORS_ORIGINS:-${WEB_URL:-http://localhost:3000}}"
APP_BASE="${APP_BASE_URL:-${WEB_URL:-http://localhost:3000}}"

ENV_FILE="$(mktemp)"
trap 'rm -f "$ENV_FILE"' EXIT
write_env_vars_file "$ENV_FILE" "$CORS" "$APP_BASE"
log "Wrote Cloud Run env vars file ($(wc -l < "$ENV_FILE" | tr -d ' ') keys)"

DEPLOY_ARGS=(
  --image="$IMAGE"
  --project="$GCP_PROJECT"
  --region="$GCP_REGION"
  --platform=managed
  --allow-unauthenticated
  --port=8000
  --memory=1Gi
  --cpu=1
  --timeout=900
  --min-instances=0
  --max-instances=3
  --env-vars-file="$ENV_FILE"
)

if [[ -n "${CLOUD_SQL_INSTANCE:-}" ]]; then
  DEPLOY_ARGS+=(--add-cloudsql-instances="$CLOUD_SQL_INSTANCE")
fi

log "Deploying API to Cloud Run ($API_SERVICE)"
gcloud run deploy "$API_SERVICE" "${DEPLOY_ARGS[@]}"

API_URL="$(gcloud run services describe "$API_SERVICE" \
  --project="$GCP_PROJECT" \
  --region="$GCP_REGION" \
  --format='value(status.url)')"
log "API URL: $API_URL"

# Deploy web by default (demo/onboarding). Set SKIP_WEB=true to API-only.
if [[ "${SKIP_WEB:-false}" != "true" ]]; then
  log "Delegating web deploy to deploy-web.sh"
  "$SCRIPT_DIR/deploy-web.sh"
else
  log "Skipping web deploy (SKIP_WEB=true)."
fi

log "Health check"
curl -fsS "$API_URL/health" | head -c 200
echo
log "Done. Next: ./setup-scheduler.sh and Stripe webhook → $API_URL/webhooks/stripe"
