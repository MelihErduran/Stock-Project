#!/usr/bin/env bash
# Deploy Signal OS web (Next.js) to Cloud Run. Does not rebuild the API.
#
# Usage:
#   cd infra/gcp && ./deploy-web.sh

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
: "${WEB_SERVICE:=signalos-web}"
: "${API_SERVICE:=signalos-api}"

WEB_IMAGE="$GCP_REGION-docker.pkg.dev/$GCP_PROJECT/$ARTIFACT_REPO/signalos-web:latest"

log() { printf 'deploy-web: %s\n' "$*"; }

if [[ -z "${API_URL:-}" ]]; then
  API_URL="$(gcloud run services describe "$API_SERVICE" \
    --project="$GCP_PROJECT" \
    --region="$GCP_REGION" \
    --format='value(status.url)')"
fi
: "${API_URL:?Could not determine API_URL — set it in infra/gcp/.env}"

# Cloud Build substitutions cannot be empty strings.
PAYMENT_LINK="${NEXT_PUBLIC_PAYMENT_LINK:-${NEXT_PUBLIC_PAYMENT_LINK_PERSONAL:-https://buy.stripe.com/placeholder}}"
PAYMENT_PERSONAL="${NEXT_PUBLIC_PAYMENT_LINK_PERSONAL:-$PAYMENT_LINK}"
PAYMENT_INVESTOR="${NEXT_PUBLIC_PAYMENT_LINK_INVESTOR:-$PAYMENT_LINK}"

log "API URL for frontend build: $API_URL"
log "Building web image"
gcloud builds submit "$ROOT_DIR" \
  --project="$GCP_PROJECT" \
  --config="$SCRIPT_DIR/cloudbuild-web.yaml" \
  --substitutions="_IMAGE=$WEB_IMAGE,_NEXT_PUBLIC_API_URL=$API_URL,_NEXT_PUBLIC_PAYMENT_LINK=$PAYMENT_LINK,_NEXT_PUBLIC_PAYMENT_LINK_PERSONAL=$PAYMENT_PERSONAL,_NEXT_PUBLIC_PAYMENT_LINK_INVESTOR=$PAYMENT_INVESTOR"

log "Deploying web to Cloud Run ($WEB_SERVICE)"
gcloud run deploy "$WEB_SERVICE" \
  --image="$WEB_IMAGE" \
  --project="$GCP_PROJECT" \
  --region="$GCP_REGION" \
  --platform=managed \
  --allow-unauthenticated \
  --port=3000 \
  --memory=512Mi \
  --min-instances=0 \
  --max-instances=2

WEB_URL="$(gcloud run services describe "$WEB_SERVICE" \
  --project="$GCP_PROJECT" \
  --region="$GCP_REGION" \
  --format='value(status.url)')"

log "Web URL: $WEB_URL"
log "Demo: ${WEB_URL}/v3/demo"
log "Put these in infra/gcp/.env, then redeploy API once so CORS allows the web origin:"
log "  API_URL=$API_URL"
log "  WEB_URL=$WEB_URL"
log "  APP_BASE_URL=$WEB_URL"
log "  CORS_ORIGINS=$WEB_URL"
