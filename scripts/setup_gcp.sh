#!/usr/bin/env bash
# Enable APIs and create Firestore + GCS for VIZENT Phase 0.
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID}"
REGION="${GCP_REGION:-asia-south1}"
BUCKET="${GCS_BUCKET:-${PROJECT_ID}-vizent-invoices}"

export PATH="${HOME}/google-cloud-sdk/bin:${PATH}"

gcloud config set project "${PROJECT_ID}"

echo "==> Enabling APIs"
gcloud services enable \
  run.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  firestore.googleapis.com \
  firebase.googleapis.com \
  identitytoolkit.googleapis.com \
  secretmanager.googleapis.com \
  storage.googleapis.com \
  --project "${PROJECT_ID}"

echo "==> Firestore (native) — skips if already exists"
gcloud firestore databases create --location="${REGION}" --project="${PROJECT_ID}" 2>/dev/null \
  || echo "Firestore already present or create skipped"

echo "==> GCS bucket ${BUCKET}"
gcloud storage buckets describe "gs://${BUCKET}" >/dev/null 2>&1 \
  || gcloud storage buckets create "gs://${BUCKET}" --location="${REGION}" --uniform-bucket-level-access

echo "==> Gemini API key secret (create empty placeholder if missing)"
if ! gcloud secrets describe GEMINI_API_KEY --project="${PROJECT_ID}" >/dev/null 2>&1; then
  echo -n "REPLACE_ME" | gcloud secrets create GEMINI_API_KEY --data-file=- --project="${PROJECT_ID}"
  echo "Created secret GEMINI_API_KEY — update with: echo -n YOUR_KEY | gcloud secrets versions add GEMINI_API_KEY --data-file=-"
else
  echo "Secret GEMINI_API_KEY already exists"
fi

echo "GCP setup done for ${PROJECT_ID}"
