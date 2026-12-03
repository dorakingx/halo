# PrecisionPatch

**Teach a small LLM to propose floating-point accuracy fixes for numerical expressions that an independent
verifier can certify, and measure whether post-training with Halo helps on expression families held out from
training.**

Status (2026-12-02): design phase. The evaluator, verifier and baselines below run; **no model has been
trained and no result about SFT exists yet.** Competition context: White Circle Halo Competition, planned
track `ft-hf`, base model `Qwen/Qwen3-4B-Instruct-2507`. See `docs/status.md`.

```
 task (FPCore subset)            candidate generator                 independent verifier            score
 ┌──────────────────────┐        ┌─────────────────────┐   text      ┌─────────────────────────┐    ┌──────────────┐
 │ guards  (fixed)      │──────▶ │ Base / SFT LLM      │ ──────────▶ │ 1 grammar + protection  │──▶ │ probe: select│
 │ constants (by ID)    │ prompt │ rule beam search    │  {b0: ...}  │ 2 rule-chain certificate│    │ audit: score │
 │ branch bodies (edit) │        │ Herbie (per branch) │             │   or exact disproof     │    │ (bits = log2 │
 │ input box per branch │        └─────────────────────┘             │ 3 binary64 vs certified │    │  (1+ULP))    │
 └──────────────────────┘                                            │   RN-even reference     │    └──────────────┘
                                                                     └─────────────────────────┘
```

- The model may only replace branch bodies; guards, branch IDs, constants and input domains cannot change.
- The reference is the correctly rounded value of the original real expression at the exactly lifted binary64
  input (arb ball arithmetic, 128 → 4096 bits; only certified roundings enter the primary metric).
- A candidate is `certified` only if a chain of sound rewrite rules derives it from the original on the
  branch's input box; it is `rejected` when exact evaluation proves a different value or a domain break.

## Quick start (verified commands)

```bash
cd simulation
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m pytest -q                                   # known-answer tests (semantics, verifier, rules)
.venv/bin/python scripts/build_pool.py --out data/pool_v0.json  # needs data/external (see data/README.md)
.venv/bin/python scripts/headroom_scan.py 64 > /tmp/scan.jsonl  # original-program statistics only
.venv/bin/python scripts/pilot.py --run-id my-pilot --n-tasks 2 --splits train,dev --min-headroom 1.0 \
    --methods original,rules,herbie                             # Herbie: racket -l herbie (2.3) on PATH
```

The LLM method (`--methods ...,llm`) additionally needs `pip install -e ".[llm]"` and downloads the model.

Competition eval (inside the Halo image, no install; uses the mpmath interval backend there):

```bash
python simulation/scripts/eval_model.py --model Qwen/Qwen3-4B-Instruct-2507 --split dev --sampling-seed 0 [--adapter <lora>]
```

Learning pilot on any Hopper/Blackwell Linux host (e.g. an NVIDIA Brev VM), from the repository root:

```bash
bash simulation/infra/gpu_pilot.sh pilot-sft-001 /path/to/large/scratch   # SFT seed 0 + 7 dev evaluations
```

(`simulation/infra/modal_pilot.py` runs the same steps on Modal, which needs a payment method on the workspace.)
The GPU commands above were not yet run end to end: see `docs/status.md`.

## Layout

| Path | Content |
|---|---|
| `src/precisionpatch/` | `expr` (grammar, AST), `evaluate` (binary64 + arb oracle), `rules` (sound rewrites, certifier), `task` (cohorts), `verify` (records, metrics, selector), `baselines` (rule search, Herbie), `llm` (prompt, parser, HF backend), `pool` (sources, groups, split) |
| `tests/` | known correct / wrong rewrites, rounding, ULP metric, guard handling, rule soundness |
| `configs/protocol_v0.yaml` | protocol draft (not locked) |
| `data/` | pool manifest and how to rebuild it |
| `runs/` | one folder per run (config, records, summary); failures are kept |
| `docs/` | semantics spec, experiment design draft, competition conditions, status and decisions |

## Comparisons (planned)

Original · rule beam search · Herbie guard-fixed per branch · Herbie native (reference series) · Base +
protected grammar + common selector · SFT + the same environment. Base and SFT share prompt, decoding,
candidate budget, verifier and selector.

## Limits

Expressions with 1–2 (proposed: 3) variables, `+ - * / sqrt log exp log1p expm1 fabs`, guards comparing one
variable with a constant. Certification covers only the implemented rule set; correct rewrites outside it are
reported as `numerically_checked`. Public benchmarks may be in the base model's pre-training data.

License: Apache-2.0 for this directory (code separate from Halo).
