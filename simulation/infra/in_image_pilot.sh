#!/usr/bin/env bash
# Pilot steps to run INSIDE the Halo image (an HF Job, or `whitehalo shell`), from the Halo checkout at /workspace
# with this project's simulation/ directory present. Phases: sft | eval | all.
#   bash simulation/infra/in_image_pilot.sh <phase> <run-id> <persistent-root>
# Outputs: <root>/runs/<run-id>/ (logs, eval summaries, timings), adapter in <root>/checkpoints/.
set -euo pipefail

PHASE=${1:?phase: sft|eval|eval-sft|all}
RUN_ID=${2:?run id}
ROOT=${3:?persistent root (e.g. a mounted bucket)}
STEP_TIMEOUT=2700
CONFIG=simulation/configs/sft_qwen3_4b_lora_teacher_v1.yaml
ADAPTER="$ROOT/checkpoints/pp-sft-teacher_v1-seed0"
OUT="$ROOT/runs/$RUN_ID"
mkdir -p "$OUT" "$ROOT/checkpoints" "$ROOT/pp-cohorts"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PP_NUMERIC_BACKEND=mpmath PP_CACHE_DIR="$ROOT/pp-cohorts"
export HF_HOME=${HF_HOME:-/tmp/hf}

log() { printf '[%s] %s\n' "$(date -u +%FT%TZ)" "$*" | tee -a "$OUT/steps.log"; }
{
  echo "phase: $PHASE"; echo "started_utc: $(date -u +%FT%TZ)"; echo "halo_commit_in_image: $(git -C /workspace rev-parse HEAD 2>/dev/null || echo n/a)"
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader | sed 's/^/gpu: /'
  echo "cpus: $(nproc)"; python -c 'import torch, transformers, peft, mpmath; print("torch", torch.__version__, "transformers", transformers.__version__, "peft", peft.__version__, "mpmath", mpmath.__version__)'
} >> "$OUT/host-$PHASE.txt"

( while true; do echo "$(date +%s) $(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)"; sleep 5; done ) >> "$OUT/vram_trace.txt" &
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

if [ "$PHASE" = sft ] || [ "$PHASE" = all ]; then
  step sft python scripts/training/sft.py "$CONFIG" --output_dir="$ADAPTER" --report_to=none \
    || { log "SFT failed"; exit 1; }
  ls -la "$ADAPTER" > "$OUT/adapter_files.txt" 2>&1 || true
  cp "$ADAPTER"/adapter_config.json "$OUT/" 2>/dev/null || true
fi

# Halo saves the LoRA adapter under <output_dir>/checkpoint-<step>/: use the last one that holds an adapter
resolve_adapter() {
  if [ -f "$ADAPTER/adapter_config.json" ]; then echo "$ADAPTER"; return; fi
  ls -d "$ADAPTER"/checkpoint-* 2>/dev/null | sort -t- -k2 -n | while read -r d; do
    [ -f "$d/adapter_config.json" ] && echo "$d"; done | tail -1
}
EVAL=(python simulation/scripts/eval_model.py --split dev --k 8 --cache-dir "$ROOT/pp-cohorts")
if [ "$PHASE" = eval ] || [ "$PHASE" = all ]; then
  for s in 0 1 2; do step "base-zero-s$s" "${EVAL[@]}" --sampling-seed "$s" --out "$OUT/base-zero-s$s.json" || log "base s$s failed"; done
  step base-fewshot-s0 "${EVAL[@]}" --sampling-seed 0 --prompt-style fewshot --out "$OUT/base-fewshot-s0.json" || log "fewshot failed"
fi
if [ "$PHASE" = eval ] || [ "$PHASE" = eval-sft ] || [ "$PHASE" = all ]; then
  AD=$(resolve_adapter)
  if [ -n "$AD" ]; then
    log "adapter: $AD"
    for s in 0 1 2; do step "sft-zero-s$s" "${EVAL[@]}" --sampling-seed "$s" --adapter "$AD" --out "$OUT/sft-zero-s$s.json" || log "sft s$s failed"; done
  else
    log "no adapter under $ADAPTER: SFT evaluations skipped"
  fi
fi
echo "finished_utc: $(date -u +%FT%TZ)" >> "$OUT/host-$PHASE.txt"
log "phase $PHASE done"
