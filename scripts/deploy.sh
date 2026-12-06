#!/usr/bin/env bash
# Deploy VIZENT API + web to Cloud Run (source-based; no local Docker required).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID}"
REGION="${GCP_REGION:-asia-south1}"
API_SERVICE="${API_SERVICE:-vizent-api}"
WEB_SERVICE="${WEB_SERVICE:-vizent-web}"

export PATH="${HOME}/google-cloud-sdk/bin:${PATH}"

gcloud config set project "${PROJECT_ID}"

echo "==> Deploying ${API_SERVICE}"
gcloud run deploy "${API_SERVICE}" \
  --source "${ROOT}/backend" \
  --region "${REGION}" \
  --allow-unauthenticated \
  --set-env-vars "GCP_PROJECT_ID=${PROJECT_ID},GCP_REGION=${REGION},DEMO_MODE=true,FRONTEND_ORIGIN=https://placeholder.invalid" \
  --quiet

API_URL="$(gcloud run services describe "${API_SERVICE}" --region "${REGION}" --format='value(status.url)')"
echo "API_URL=${API_URL}"

echo "==> Deploying ${WEB_SERVICE}"
gcloud run deploy "${WEB_SERVICE}" \
  --source "${ROOT}/frontend" \
  --region "${REGION}" \
  --allow-unauthenticated \
  --set-build-env-vars "NEXT_PUBLIC_API_URL=${API_URL}" \
  --set-env-vars "NEXT_PUBLIC_API_URL=${API_URL}" \
  --quiet

WEB_URL="$(gcloud run services describe "${WEB_SERVICE}" --region "${REGION}" --format='value(status.url)')"

# Lock CORS to real frontend origin
gcloud run services update "${API_SERVICE}" \
  --region "${REGION}" \
  --update-env-vars "FRONTEND_ORIGIN=${WEB_URL}" \
  --quiet

echo ""
echo "Phase 0 deploy complete"
echo "  Web: ${WEB_URL}"
echo "  API: ${API_URL}"
echo "  Health: ${API_URL}/health"
