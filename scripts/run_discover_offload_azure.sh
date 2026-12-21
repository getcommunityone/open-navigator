#!/usr/bin/env bash
# End-to-end Discover offload helper (#4687).
# Usage:
#   ./scripts/run_discover_offload_azure.sh --provision       # one-time TF apply + ACR build/push + job TF apply
#   ./scripts/run_discover_offload_azure.sh --run <places.json> [--azure-share 0.5] [--parallelism 4]
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SUB="${AZURE_SUBSCRIPTION_ID:-2478d3f4-1db6-4832-88f8-c13f68d6c818}"
RG="${AZURE_RESOURCE_GROUP:-rg-opennav-services-prod-eastus-001}"
STG="${AZURE_STORAGE_ACCOUNT:-stopennavprodeus001}"
CONTAINER="${AZURE_STORAGE_CONTAINER:-discover-sites}"
ACR="${AZURE_CONTAINER_REGISTRY:-cropennavprodeus001}"
JOB_NAME="${AZURE_DISCOVER_JOB_NAME:-caj-opennav-discover-sites-001}"
IMAGE_TAG="${DISCOVER_OFFLOAD_IMAGE_TAG:-discover-sites-worker:$(date +%Y-%m-%d)}"
PARALLELISM="${DISCOVER_OFFLOAD_PARALLELISM:-4}"
AZURE_SHARE="0.5"
MODE=""
PLACES_JSON=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --provision) MODE="provision"; shift ;;
    --run) MODE="run"; PLACES_JSON="${2:-}"; shift 2 ;;
    --azure-share) AZURE_SHARE="${2:-0.5}"; shift 2 ;;
    --parallelism) PARALLELISM="${2:-4}"; shift 2 ;;
    -h|--help)
      sed -n '2,6p' "$0"
      exit 0
      ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$MODE" ]]; then
  echo "Pass --provision or --run <places.json>" >&2
  exit 2
fi

az account set --subscription "$SUB"

if [[ "$MODE" == "provision" ]]; then
  echo "=== 1/3 Creating discover-sites container + managed identity ==="
  (cd "$REPO_ROOT/infra/azure/services" && terraform init -input=false && terraform apply -auto-approve)

  echo "=== 2/3 Building & pushing $ACR.azurecr.io/$IMAGE_TAG ==="
  az acr login --name "$ACR"
  docker build -f "$REPO_ROOT/Dockerfile.discover-worker" -t "$ACR.azurecr.io/$IMAGE_TAG" "$REPO_ROOT"
  docker push "$ACR.azurecr.io/$IMAGE_TAG"

  echo "=== 3/3 Creating Container Apps Job $JOB_NAME (parallelism=$PARALLELISM) ==="
  (
    cd "$REPO_ROOT/infra/azure/services" && \
    terraform apply -auto-approve \
      -var "discover_offload_image=$IMAGE_TAG" \
      -var "discover_offload_parallelism=$PARALLELISM"
  )
  echo "Done. Next: $0 --run /path/to/discover_places.json"
  exit 0
fi

if [[ ! -f "$PLACES_JSON" ]]; then
  echo "Places file not found: $PLACES_JSON" >&2
  exit 2
fi

BATCH="batch-$(date -u +%Y%m%d-%H%M%S)"
TODO="/tmp/${BATCH}_todo.jsonl"
DONE="/tmp/${BATCH}_done.jsonl"

echo "=== Exporting Azure batch $BATCH (azure_share=$AZURE_SHARE) ==="
python -m scrapers.youtube.discover_offload export \
  --input "$PLACES_JSON" \
  --out "$TODO" \
  --azure-share "$AZURE_SHARE"

echo "=== Uploading todo/$BATCH.jsonl to $STG/$CONTAINER ==="
az storage blob upload \
  --account-name "$STG" \
  --container-name "$CONTAINER" \
  --name "todo/${BATCH}.jsonl" \
  --file "$TODO" \
  --auth-mode login \
  --overwrite

echo "=== Starting Azure job $JOB_NAME ==="
az containerapp job start --name "$JOB_NAME" --resource-group "$RG"

echo "=== Running local Discover in parallel (skipping hosts leased in $TODO) ==="
python "$REPO_ROOT/packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py" \
  --load \
  --offload-todo "$TODO"

echo "=== When Azure finishes, download & import: ==="
echo "az storage blob download --account-name $STG --container-name $CONTAINER --name done/${BATCH}.jsonl --file $DONE --auth-mode login"
echo "python -m scrapers.youtube.discover_offload import --input $DONE --apply"
