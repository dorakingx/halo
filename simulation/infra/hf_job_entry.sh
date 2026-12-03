#!/usr/bin/env bash
# Entry point of an HF Job: put this project's simulation/ (from the mounted bucket) into the image's Halo checkout
# at /workspace and run one pilot phase there. Called as a plain script path (no shell flags reach the job).
#   bash <code-dir>/simulation/infra/hf_job_entry.sh <phase> <run-id> <persistent-root>
set -euo pipefail
SRC=$(cd "$(dirname "$0")/.." && pwd)   # <code-dir>/simulation in the bucket
rm -rf /workspace/simulation
cp -r "$SRC" /workspace/simulation
cd /workspace
exec bash simulation/infra/in_image_pilot.sh "$@"
