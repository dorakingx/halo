# PrecisionPatch status

- Project code: `precisionpatch` · updated 2026-12-03 · phase: **final submission pushed** (`final_review: true`); only `PP-TRAJ-01` open
- Official cutoff: **Dec 10, 11:59 PM CET = 2026-12-11 07:59 JST** (README of `whitecircle/halo@competition`).
  Internal freeze target: 2026-12-09 JST.
- Repository: private copy `dorakingx/halo-private` (PRIVATE), branch `work` from `competition@cd5d8f79`, pushed and
  verified; halo-competition App installed on that repository only; acknowledgment and track `ft-hf` recorded.
- Dashboard: Sim Lab hub (claude.ai artifact), project `precisionpatch`.

## What exists and was checked

| Item | State | Evidence |
|---|---|---|
| Semantics spec v0.1 (`docs/semantics.md`) | written | — |
| binary64 rounding, ULP metric, correctly rounded transcendentals, oracle classes | pass (77 tests in total) | `pytest -q`, `tests/test_semantics.py` |
| Verifier: known stabilisations certify; `sqrt(x*x)→x`, `x→x*x/x`, approximations rejected; grammar refusals | pass | `tests/test_verifier.py` |
| Rule soundness spot-check (random points, exact arithmetic) | pass | `tests/test_rules.py` (40 seed expressions × 3 boxes) |
| Public pool v0 (≤2 vars): 915 forms → 223 eligible → 214 unique → 197 groups | built | `data/pool_v0.json`, sha256 `39010a8d…` |
| Pool v1 proposal (≤3 vars, fixable headroom ≥ 1 bit, review-fixed grouping, 36 design-phase tasks pinned to train): 301 unique, 67 headroom groups → test 40 (54 tasks) / dev 10 / train 17 | proposed, not locked; leakage check 0 problems | `data/pool_v1_proposal.json`, sha256 `a90803a1…`, `scripts/check_split.py` |
| Rule beam search + guard-fixed Herbie, 12 train/dev tasks | measured (clean commit) | `runs/pilot-rules-herbie-004`, `analysis/pilot_summary_rules_herbie.md` |
| LLM pipeline end to end (prompt → parse → verify → select → audit) | pass (plumbing only, Qwen3-0.6B) | `runs/llm-plumbing-000` |
| Base Qwen3-4B-Instruct-2507 measurement | **not-run** | local Mac ran out of memory (`runs/llm-smoke-000/FAILED.md`); no GPU credits active |
| Herbie native series | not-run (guard-fixed only so far) | — |
| Independent AI review (16 findings) | high/low fixed; M3 and fma-free Herbie open | `docs/review-2026-12-02.md` |

## Measured so far (train/dev only; test split never opened)

| Method (12 tasks, ≥ 1 bit headroom) | effective improvements | time per task |
|---|---|---|
| Original | 0 / 12 | — |
| Rule beam search (verifier 0.4) | 6 / 12 | median < 0.1 s CPU (max 0.2) |
| Herbie 2.3 guard-fixed, in-contract (verifier 0.4) | 4 / 12 | median 3.5 s wall (max 4.6) |
| Herbie output as-is (out of contract: new literals, fma, Taylor) | numerically better on 6 / 8 scorable | same run |

The rule set was extended between pilots 001 (3 / 12), 002 (5 / 12) and 004 (6 / 12) using these same tasks, so
these are tuned numbers, not estimates of held-out performance; all 12 tasks are pinned to train.

## Pilot phase (2026-12-02)

- Teacher set `data/teacher_v1` (1,471 train-only rows; manifest with sha256). Run `teacher-v1`.
- Numeric backends arb / mpmath.iv: 15,488 / 15,488 identical references (`analysis/backend_crosscheck.json`).
- Eval command: `python simulation/scripts/eval_model.py --model Qwen/Qwen3-4B-Instruct-2507 --split dev --sampling-seed 0` (no install in the Halo image).
- SFT: `simulation/configs/sft_qwen3_4b_lora_teacher_v1.yaml`; GPU host (Brev): `bash simulation/infra/gpu_pilot.sh pilot-sft-001 <scratch>`; Modal variant `simulation/infra/modal_pilot.py` (needs a card; refused without one, `runs/pilot-base-000/FAILED.md`).
- Public fork `dorakingx/halo` exists (Halo branches only); Modal account `dorakingx` exists, unused.

## Main result (2026-12-03, pre-registered; `analysis/main_result.md`)

Test: 54 tasks in 40 groups. Effective-improvement rate (k=8): Base 0.000, few-shot Base 0.019,
SFT 0.113 (3 training x 3 sampling seeds), rule search 0.167, in-contract Herbie 0.074.

| contrast (95% group bootstrap, 10,000 resamples) | result |
|---|---|
| SFT − Base (primary, k=8) | +0.113 [+0.029, +0.218] **positive** |
| SFT − Base (k=1) | +0.093 [+0.017, +0.196] positive |
| SFT − few-shot Base | +0.095 [-0.002, +0.206] contains 0 |
| SFT − rule search | -0.053 [-0.167, +0.051] contains 0 |
| SFT − Herbie (in contract) | +0.039 [-0.039, +0.128] contains 0 |

Runs `main-001` (HF Jobs) and `main-001-cpu`; GPU total so far H200 1.1 h = $5.50 of credits ($144.92 left).

## Submission package (2026-12-03, PP-SUB-01 = A; all private)

| Item | Where | State |
|---|---|---|
| Adapter (SFT training seed 0) + card | HF model `doraking/precisionpatch-qwen3-4b-lora` | private |
| Training data, pool, few-shot file + card | HF dataset `doraking/precisionpatch-data` | private |
| Writeup (`docs/writeup.md`, built by `scripts/build_writeup_space.py`) | HF static Space `doraking/precisionpatch` | private; renders |
| Manifest + one-page description | `competition/submission.yaml`, `competition/SUBMISSION.md` | filled; keys and types match the template; `final_review: false` |
| Submission branch | `precisionpatch-final` on the private copy: one commit on `competition@cd5d8f79` with the final tree; goes to the public fork as `precisionpatch` | pushed to private only; the older private branch `precisionpatch` holds a local path and must not be pushed publicly |
| Reproduction | run `sub-repro-001`: manifest eval command from a clean export, 1x H200 | adapter 0.130 (5.9 min), base 0.000 (1.3 min), per task identical to `main-001` |

Published 2026-12-03 (PP-PUB-01 = A): the three Hugging Face repositories are public and open without signing in; branch `precisionpatch` of the public fork `dorakingx/halo` holds commit 680d777b. Then the participant's X post (https://x.com/dorakingxyz/status/2128414171436028183) went into `finetune.post` with `final_review: true` and was pushed to the public fork. Not done: trajectories (PP-TRAJ-01).

## Pilot results (2026-12-03, dev split only; test untouched)

| Method (10 dev tasks, 10 groups, k=8) | effective | parse-valid | certified | numerically improved |
|---|---|---|---|---|
| Base (3 sampling seeds) | 0/10 each | 0.73 | 0.00 | 0.20 |
| Base few-shot (seed 0) | 0/10 | 0.91 | 0.00 | 0.10 |
| SFT seed 0 (3 sampling seeds) | 2/10 each | 0.92 | 0.21 | 0.20 |
| Rule search | 2/10 | — | — | — |
| Herbie in contract | 2/10 | — | — | — |

SFT's two improvements are the same two tasks the rule search and Herbie improve (`analysis/pilot_compare.md`).
Cost: HF Jobs H200 0.27 h = $1.33 of credits ($148.83 left); peak GPU memory 28.2 GB; SFT 88.8 s (42 steps).
Runs: `pilot-sft-004`, `pilot-sft-004-evalsft`, `dev-baselines-001`; launcher failures 001–003 in `docs/failure-registry.md`.

## Blockers that need the participant (design phase; items 1–2 are now done)

1. Run the official setup in a terminal (creates the private copy `dorakingx/halo-private`, the `halo` remote,
   `base_commit`, the GitHub App): from `Developer/Sim`,
   `f=$(mktemp) && curl -fsSL https://raw.githubusercontent.com/whitecircle/halo/competition/competition/setup.sh -o "$f" && bash "$f" --dir precisionpatch`
2. Confirm the AGENTS.md acknowledgment (rules read, cutoff, App installed, submission form) and the track
   `ft-hf`.
3. GPU credits: HF credits not received (billing $0.00); Modal needs a card on file + claim form; NVIDIA Brev
   redemption opens Thursday. The credit claim window is about 3 days from the Dec 1 email.

## Decision history

| Date | ID | Decision |
|---|---|---|
| 2026-12-02 | — | Project adopted (prior to this phase) |
| 2026-12-02 | PP-DESIGN-01 | **A** — "A で進めて"; protocol locked (`configs/protocol_lock.json`) |
| 2026-12-02 | — | "全て自動で実行して" |
| 2026-12-02 | PP-GPU-01 | "Brev（明日開始の見込み）を待ちます" — no card; Modal unused |
| 2026-12-03 | — | HF credits claimed; pilot run on HF Jobs (no card) |
| 2026-12-03 | PP-MAIN-01 | **A** — "A：今すぐ実行" |
| 2026-12-03 | PP-SUB-01 | **A** — "A：提出準備"; package prepared privately |
| 2026-12-03 | PP-PUB-01 | **A** — "そのまま公開して"; model, dataset, Space public; `precisionpatch-final` pushed to `dorakingx/halo` as `precisionpatch` (680d777b) |
| pending | PP-TRAJ-01 | submit agent trajectories or not |

## Resume

```bash
cd ~/Developer/Sim/precisionpatch/simulation && .venv/bin/python -m pytest -q
.venv/bin/python scripts/pilot.py --run-id <new-id> --n-tasks 12 --splits train,dev --min-headroom 1.0 --methods original,rules,herbie
```
