#!/usr/bin/env bash
# Run a Container Apps job and wait for it: migrate (every deploy) or seed (demo data, by hand).
#   bash infra/scripts/run-job.sh migrate|seed [image]
# With an image, the job is switched to it first, so migrations match the code about to go live.
set -euo pipefail

RG="${AZURE_RESOURCE_GROUP:-rg-smartcare-demo}"
TIMEOUT="${JOB_TIMEOUT:-600}"

case "${1:-}" in
  migrate) key=migrateJobName ;;
  seed) key=seedJobName ;;
  *)
    echo "Usage: $0 migrate|seed [image]" >&2
    exit 2
    ;;
esac

JOB="$(az deployment group show -g "$RG" -n main --query "properties.outputs.$key.value" -o tsv)"
if [ -n "${2:-}" ]; then
  az containerapp job update -g "$RG" -n "$JOB" --image "$2" --output none
fi

EXECUTION="$(az containerapp job start -g "$RG" -n "$JOB" --query name -o tsv)"
echo "Started $JOB ($EXECUTION)"

status=""
deadline=$((SECONDS + TIMEOUT))
while [ "$SECONDS" -lt "$deadline" ]; do
  status="$(az containerapp job execution show -g "$RG" -n "$JOB" \
    --job-execution-name "$EXECUTION" --query properties.status -o tsv)"
  case "$status" in
    Succeeded)
      echo "$JOB: Succeeded"
      exit 0
      ;;
    Failed | Stopped | Degraded) break ;;
  esac
  sleep 10
done

echo "$JOB: ${status:-no status} after ${SECONDS}s" >&2
az containerapp job logs show -g "$RG" -n "$JOB" --execution "$EXECUTION" --container job \
  --tail 50 2>/dev/null || echo "(Full logs: Log Analytics, table ContainerAppConsoleLogs_CL)" >&2
exit 1
