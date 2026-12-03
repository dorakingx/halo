#!/usr/bin/env bash
# PP-MAIN-01 main experiment steps, run INSIDE the Halo image from /workspace with simulation/ present.
#   bash simulation/infra/in_image_main.sh sft <train-seed> <run-id> <root>
#   bash simulation/infra/in_image_main.sh eval-base <run-id> <root>     # Base and few-shot Base on test, 3 sampling seeds
#   bash simulation/infra/in_image_main.sh eval-sft <run-id> <root>      # every trained seed x 3 sampling seeds on test
# Outputs under <root>/runs/<run-id>/; adapters under <root>/checkpoints/main-sft-seed<N>/checkpoint-*/.
set -euo pipefail

PHASE=${1:?phase}
shift
if [ "$PHASE" = sft ]; then TSEED=${1:?train seed}; shift; fi
RUN_ID=${1:?run id}
ROOT=${2:?root}
STEP_TIMEOUT=2700
CONFIG=simulation/configs/sft_qwen3_4b_lora_teacher_v1.yaml
OUT="$ROOT/runs/$RUN_ID"
mkdir -p "$OUT" "$ROOT/checkpoints" "$ROOT/pp-cohorts"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PP_NUMERIC_BACKEND=mpmath PP_CACHE_DIR="$ROOT/pp-cohorts"
export HF_HOME=${HF_HOME:-/tmp/hf}

log() { printf '[%s] %s\n' "$(date -u +%FT%TZ)" "$*" | tee -a "$OUT/steps.log"; }
TAG="$PHASE${TSEED:+-$TSEED}"
{
  echo "phase: $TAG"; echo "started_utc: $(date -u +%FT%TZ)"
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader | sed 's/^/gpu: /'
  echo "cpus: $(nproc)"
} >> "$OUT/host-$TAG.txt"
( while true; do echo "$(date +%s) $(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)"; sleep 5; done ) >> "$OUT/vram_trace-$TAG.txt" &
SAMPLER=$!
trap 'kill $SAMPLER 2>/dev/null || true' EXIT

step() {
  local name=$1; shift
  local t0; t0=$(date +%s)
  log "start $name"
  set +e
  timeout "$STEP_TIMEOUT" "$@" > "$OUT/$name.log" 2>&1
  local rc=$?
  set -e
  log "end $name rc=$rc wall_s=$(( $(date +%s) - t0 ))"
  return $rc
}

last_adapter() {  # last checkpoint dir holding a LoRA adapter (Halo saves under checkpoint-<step>)
  ls -d "$1"/checkpoint-* 2>/dev/null | sort -t- -k2 -n | while read -r d; do
    [ -f "$d/adapter_config.json" ] && echo "$d"; done | tail -1
}

EVAL=(python simulation/scripts/eval_model.py --split test --k 8 --cache-dir "$ROOT/pp-cohorts")
case "$PHASE" in
  sft)
    step "sft-seed$TSEED" python scripts/training/sft.py "$CONFIG" --seed="$TSEED" \
      --output_dir="$ROOT/checkpoints/main-sft-seed$TSEED" --report_to=none ;;
  eval-base)
    for s in 0 1 2; do step "test-base-zero-s$s" "${EVAL[@]}" --sampling-seed "$s" --out "$OUT/test-base-zero-s$s.json" || log "failed"; done
    for s in 0 1 2; do step "test-base-fewshot-s$s" "${EVAL[@]}" --sampling-seed "$s" --prompt-style fewshot --out "$OUT/test-base-fewshot-s$s.json" || log "failed"; done ;;
  eval-sft)
    for t in 0 1 2; do
      AD=$(last_adapter "$ROOT/checkpoints/main-sft-seed$t")
      if [ -z "$AD" ]; then log "no adapter for train seed $t"; continue; fi
      log "train seed $t adapter: $AD"
      for s in 0 1 2; do step "test-sft-t$t-s$s" "${EVAL[@]}" --sampling-seed "$s" --adapter "$AD" --out "$OUT/test-sft-t$t-s$s.json" || log "failed"; done
    done ;;
  *) echo "unknown phase $PHASE" >&2; exit 1 ;;
esac
echo "finished_utc: $(date -u +%FT%TZ)" >> "$OUT/host-$TAG.txt"
log "phase $TAG done"
