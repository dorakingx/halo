#!/usr/bin/env bash
# HF Job entry for the main experiment: copy simulation/ from the bucket into /workspace, then run one phase.
set -euo pipefail
SRC=$(cd "$(dirname "$0")/.." && pwd)
rm -rf /workspace/simulation
cp -r "$SRC" /workspace/simulation
cd /workspace
exec bash simulation/infra/in_image_main.sh "$@"
