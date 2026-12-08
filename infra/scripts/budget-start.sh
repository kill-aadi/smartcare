#!/usr/bin/env bash
# Print the budget's start date (yyyy-MM-dd): the existing budget's, because Azure won't change it
# after creation, or the first of this month for a new budget.
set -euo pipefail
RG="${AZURE_RESOURCE_GROUP:-rg-smartcare-demo}"
start="$(az consumption budget show --budget-name budget-smartcare-demo -g "$RG" \
  --query timePeriod.start -o tsv 2>/dev/null | cut -c1-10 || true)"
echo "${start:-$(date -u +%Y-%m-01)}"
