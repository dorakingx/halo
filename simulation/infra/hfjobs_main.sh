#!/usr/bin/env bash
# PP-MAIN-01 main experiment on HF Jobs (1x H200 per job, Halo hopper-1.3.0, HF credits; private bucket).
# Jobs, in order: SFT train seeds 0,1,2; Base/few-shot Base on test; SFT (3 train x 3 sampling seeds) on test.
# Run from the repository root after `hf auth login`:
#   bash simulation/infra/hfjobs_main.sh <run-id>
set -euo pipefail
RUN_ID=${1:?usage: hfjobs_main.sh <run-id>}
IMAGE=public.ecr.aws/whitecircle/halo:hopper-1.3.0
FLAVOR=h200
USER_NS=$(hf auth whoami --format json | python3 -c 'import json,sys; d = json.load(sys.stdin); print(d.get("user") or d.get("name"))')
BUCKET="$USER_NS/precisionpatch-runs"
[ -f AGENTS.md ] && [ -d simulation ] || { echo "run from the repository root" >&2; exit 1; }

hf buckets create "$BUCKET" --private --exist-ok >/dev/null
hf buckets info "$BUCKET" --format json | python3 -c 'import json,sys; sys.exit(0 if json.load(sys.stdin).get("private") else 1)' \
  || { echo "bucket $BUCKET is not private: stopping" >&2; exit 1; }
STAGE=$(mktemp -d)
rsync -a --exclude .venv --exclude data/external --exclude runs --exclude __pycache__ --exclude .pytest_cache \
  simulation/ "$STAGE/simulation/"
hf buckets sync "$STAGE/simulation" "hf://buckets/$BUCKET/code/$RUN_ID/simulation"
rm -rf "$STAGE"

ENTRY="/mnt/pp/code/$RUN_ID/simulation/infra/hf_job_entry_main.sh"
job() {  # job <args for in_image_main.sh except run-id/root>
  hf jobs run --flavor "$FLAVOR" --timeout 50m -v "hf://buckets/$BUCKET:/mnt/pp" -e HF_HOME=/tmp/hf \
    "$IMAGE" bash "$ENTRY" "$@" "$RUN_ID" /mnt/pp 2>&1 | tee -a "simulation/runs/$RUN_ID.hfjobs.log"
}
mkdir -p simulation/runs
job sft 0
job sft 1
job sft 2
job eval-base
job eval-sft
hf buckets sync "hf://buckets/$BUCKET/runs/$RUN_ID" "simulation/runs/$RUN_ID"
echo "results in simulation/runs/$RUN_ID"
