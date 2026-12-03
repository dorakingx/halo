#!/usr/bin/env bash
# PP-DESIGN-01 learning pilot on Hugging Face Jobs (1x H200, Halo image hopper-1.3.0), paid from HF credits
# (Jobs run for any account with a positive credit balance; no PRO plan or card). Run from the repository root
# after `hf auth login` with a token that can write repos and run jobs.
#   bash simulation/infra/hfjobs_pilot.sh <run-id> [sft|eval|all]
# Code and data reach the job through a PRIVATE bucket <user>/precisionpatch-runs; results are synced back to
# simulation/runs/<run-id>/. Each job is capped at 45 min (configs/protocol_lock.json).
set -euo pipefail

RUN_ID=${1:?usage: hfjobs_pilot.sh <run-id> [sft|eval|eval-sft|all]}
PHASE=${2:-all}
IMAGE=public.ecr.aws/whitecircle/halo:hopper-1.3.0
FLAVOR=h200
USER_NS=$(hf auth whoami --format json | python3 -c 'import json,sys; d = json.load(sys.stdin); print(d.get("user") or d.get("name"))')
BUCKET="$USER_NS/precisionpatch-runs"

[ -f AGENTS.md ] && [ -d simulation ] || { echo "run from the repository root" >&2; exit 1; }

# 1) private bucket (create once; refuse to continue if it exists but is public)
hf buckets create "$BUCKET" --private --exist-ok >/dev/null
hf buckets info "$BUCKET" --format json | python3 -c 'import json,sys; sys.exit(0 if json.load(sys.stdin).get("private") else 1)' \
  || { echo "bucket $BUCKET is not private: stopping" >&2; exit 1; }

# 2) stage only what the job needs (no venv, no external sources, no local runs)
STAGE=$(mktemp -d)
rsync -a --exclude .venv --exclude data/external --exclude runs --exclude __pycache__ --exclude .pytest_cache \
  simulation/ "$STAGE/simulation/"
hf buckets sync "$STAGE/simulation" "hf://buckets/$BUCKET/code/$RUN_ID/simulation"
rm -rf "$STAGE"

ENTRY="/mnt/pp/code/$RUN_ID/simulation/infra/hf_job_entry.sh"
run_phase() {  # the job command is a plain script path: flags such as bash -c do not survive `hf jobs run`
  hf jobs run --flavor "$FLAVOR" --timeout 50m -v "hf://buckets/$BUCKET:/mnt/pp" \
    -e HF_HOME=/tmp/hf "$IMAGE" bash "$ENTRY" "$1" "$RUN_ID" /mnt/pp 2>&1 | tee -a "simulation/runs/$RUN_ID.hfjobs.log"
  # hf jobs run returns 0 even when the job fails: read the job's own verdict from the bucket
  hf buckets cp "hf://buckets/$BUCKET/runs/$RUN_ID/steps.log" - 2>/dev/null | tail -3 || true
}
mkdir -p simulation/runs
case "$PHASE" in
  sft) run_phase sft ;;
  eval) run_phase eval ;;
  eval-sft) run_phase eval-sft ;;
  all) run_phase sft && run_phase eval ;;
  *) echo "phase must be sft, eval, eval-sft or all" >&2; exit 1 ;;
esac

# 3) bring results back (adapter weights stay in the bucket)
hf buckets sync "hf://buckets/$BUCKET/runs/$RUN_ID" "simulation/runs/$RUN_ID"
echo "results in simulation/runs/$RUN_ID"
