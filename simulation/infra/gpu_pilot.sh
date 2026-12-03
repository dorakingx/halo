#!/usr/bin/env bash
# PP-DESIGN-01 learning pilot on any x86_64 Linux host with one Hopper/Blackwell GPU (e.g. an NVIDIA Brev VM).
# Same steps as infra/modal_pilot.py: one Halo LoRA SFT (seed 0), then the dev comparison Base vs SFT (k=8,
# sampling seeds 0-2) and a few-shot Base control, all through the competition eval command inside the Halo image.
# Caps (configs/protocol_lock.json): each step <= 45 min; stop the instance afterwards.
#
# Usage, from the repository root on the GPU host:
#   bash simulation/infra/gpu_pilot.sh <run-id> [scratch-dir]
# Results land in simulation/runs/<run-id>/ (copy them back and commit).
set -euo pipefail

RUN_ID=${1:?usage: gpu_pilot.sh <run-id> [scratch-dir]}
D=${2:-${HALO_SCRATCH:-$HOME/halo-scratch}}
mkdir -p "$D" && D=$(realpath "$D")  # whitehalo mounts the scratch at its real path and points HF_HOME/TMPDIR there
STEP_TIMEOUT=2700
CONFIG=simulation/configs/sft_qwen3_4b_lora_teacher_v1.yaml
ADAPTER="$D/checkpoints/pp-sft-teacher_v1-seed0"
OUT="simulation/runs/$RUN_ID"

[ -f AGENTS.md ] && [ -d simulation ] || { echo "run from the repository root" >&2; exit 1; }
[ ! -e "$OUT" ] || { echo "$OUT exists; choose a new run id" >&2; exit 1; }
mkdir -p "$OUT" "$D"/{checkpoints,pp-cohorts}

log() { printf '[%s] %s\n' "$(date -u +%FT%TZ)" "$*" | tee -a "$OUT/steps.log"; }

# --- host facts (no secrets) ---
{
  echo "run_id: $RUN_ID"; echo "started_utc: $(date -u +%FT%TZ)"
  echo "commit: $(git rev-parse HEAD)"; echo "dirty: $(git status --porcelain | wc -l)"
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader | sed 's/^/gpu: /'
  echo "cpus: $(nproc)"; echo "scratch_free: $(df -h "$D" | awk 'NR==2{print $4}')"
} > "$OUT/host.txt"

# --- Halo runtime: whitehalo pinned to the release the competition branch starts from ---
python3 -m pip install --quiet --user 'whitehalo==1.3.0'
export PATH="$HOME/.local/bin:$PATH"
whitehalo doctor | tee "$OUT/doctor.txt"
whitehalo setup

# GPU memory sampler for the whole run (peak MiB per step is taken from this trace)
( while true; do echo "$(date +%s) $(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)"; sleep 5; done ) > "$OUT/vram_trace.txt" &
SAMPLER=$!
trap 'kill $SAMPLER 2>/dev/null || true' EXIT

step() {  # step <name> <command...> : run inside the Halo image with the checkout at /workspace
  local name=$1; shift
  local t0; t0=$(date +%s)
  log "start $name"
  set +e
  timeout "$STEP_TIMEOUT" whitehalo shell --scratch "$D" \
    --env PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True --env PP_NUMERIC_BACKEND=mpmath \
    --env PP_CACHE_DIR="$D/pp-cohorts" -- "$@" > "$OUT/$name.log" 2>&1
  local rc=$?
  set -e
  log "end $name rc=$rc wall_s=$(( $(date +%s) - t0 ))"
  return $rc
}

EVAL=(python simulation/scripts/eval_model.py --split dev --k 8 --cache-dir "$D/pp-cohorts")

step sft python scripts/training/sft.py "$CONFIG" --output_dir="$ADAPTER" --report_to=none \
  || { log "SFT failed: stop (see $OUT/sft.log)"; exit 1; }
for s in 0 1 2; do
  step "base-zero-s$s" "${EVAL[@]}" --sampling-seed "$s" --out "$OUT/base-zero-s$s.json" || log "base s$s failed"
done
step base-fewshot-s0 "${EVAL[@]}" --sampling-seed 0 --prompt-style fewshot --out "$OUT/base-fewshot-s0.json" || log "fewshot failed"
for s in 0 1 2; do
  step "sft-zero-s$s" "${EVAL[@]}" --sampling-seed "$s" --adapter "$ADAPTER" --out "$OUT/sft-zero-s$s.json" || log "sft s$s failed"
done
cp "$ADAPTER"/adapter_config.json "$OUT/" 2>/dev/null || true
echo "finished_utc: $(date -u +%FT%TZ)" >> "$OUT/host.txt"
log "done; copy $OUT back, then STOP the instance"
