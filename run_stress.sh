#!/usr/bin/env bash
# Usage: HARNESS_ID=... REGION=us-west-2 ./stress/run_stress.sh
# Saves raw transcripts (including hookEvents) to stress/out/. Read them; don't trust a summary.
set -euo pipefail
mkdir -p stress/out
while IFS='|' read -r id prompt; do
  [ -z "$id" ] && continue
  echo "== $id"
  agentcore harness invoke --region "${REGION:-us-west-2}" --id "$HARNESS_ID" \
    --session-id "$(uuidgen)" --prompt "$prompt" > "stress/out/$id.json" || echo "(exited non-zero)"
done < stress/prompts.txt
