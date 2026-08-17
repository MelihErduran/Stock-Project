#!/usr/bin/env bash
# Create Cloud Scheduler jobs that POST to Signal OS cron HTTP endpoints.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/.env" ]]; then
  # shellcheck disable=SC1091
  source "$SCRIPT_DIR/.env"
fi

: "${GCP_PROJECT:?Set GCP_PROJECT in infra/gcp/.env}"
: "${GCP_REGION:=us-central1}"
: "${API_URL:?Set API_URL in infra/gcp/.env (output from deploy.sh)}"
: "${CRON_SECRET:?Set CRON_SECRET in infra/gcp/.env}"

SCHEDULER_LOCATION="${GCP_REGION}"
# Cloud Scheduler uses a fixed set of regions; fall back if needed
if [[ "$SCHEDULER_LOCATION" == "us-central1" ]]; then
  SCHEDULER_LOCATION="us-central1"
fi

JOB_PREFIX="signalos"
AUTH_HEADER="X-Cron-Secret: $CRON_SECRET"

create_job() {
  local name="$1"
  local schedule="$2"
  local path="$3"
  local description="$4"

  if gcloud scheduler jobs describe "$name" \
    --location="$SCHEDULER_LOCATION" \
    --project="$GCP_PROJECT" >/dev/null 2>&1; then
    gcloud scheduler jobs update http "$name" \
      --location="$SCHEDULER_LOCATION" \
      --project="$GCP_PROJECT" \
      --schedule="$schedule" \
      --uri="${API_URL}${path}" \
      --http-method=POST \
      --headers="$AUTH_HEADER" \
      --time-zone="America/New_York" \
      --description="$description"
  else
    gcloud scheduler jobs create http "$name" \
      --location="$SCHEDULER_LOCATION" \
      --project="$GCP_PROJECT" \
      --schedule="$schedule" \
      --uri="${API_URL}${path}" \
      --http-method=POST \
      --headers="$AUTH_HEADER" \
      --time-zone="America/New_York" \
      --description="$description"
  fi
  echo "scheduler: $name → ${API_URL}${path} ($schedule ET)"
}

create_job "${JOB_PREFIX}-broker-sync" "0 5 * * 1-5" \
  "/internal/cron/broker-sync-enqueue" "Daily broker sync enqueue (05:00 ET weekdays)"

create_job "${JOB_PREFIX}-nightly-enqueue" "30 5 * * 1-5" \
  "/internal/cron/nightly-enqueue" "Nightly portfolio evaluation enqueue (05:30 ET weekdays)"

create_job "${JOB_PREFIX}-worker" "* * * * *" \
  "/internal/cron/worker?max_jobs=20" "Process evaluation job queue (every minute)"

create_job "${JOB_PREFIX}-digest-hourly" "5 * * * *" \
  "/internal/cron/digest-hourly" "Morning digest hourly pass (:05 past each hour)"

echo "Cloud Scheduler jobs configured."
