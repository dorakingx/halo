# PrecisionPatch experiment design (protocol draft v0.1 — NOT locked)

Status: proposal for decision `PP-DESIGN-01` (revised after the independent review of 2026-12-02, `docs/review-2026-12-02.md`). Nothing here is locked until the participant approves it; the
lock records the date, the git commit and the sha256 of this file and of `configs/protocol_v0.yaml`.

## 1. Question, hypotheses, competitors

**Question.** With the same input domains, the same protected output grammar, the same independent verifier
and the same candidate budget, does supervised post-training on verified numerical rewrites increase the rate
of *effective accuracy improvements* on expression families held out from the additional training?

- **H1 (primary).** SFT + common environment has a higher effective-improvement rate than Base + common
  environment on the held-out test groups (paired by task).
- **H2 (secondary).** At equal quality, SFT needs fewer candidates / verifier calls / wall time.

Competing explanations that must be ruled out or reported:

| Competitor | How the design separates it |
|---|---|
| The protected grammar alone explains the gain | Base and SFT share the grammar; separate ablation Base with/without protection (exploratory) |
| A simple rule search is enough | rule beam search over the same rewrite space is a baseline with its own cost |
| Herbie is better in quality and cost | guard-fixed per-branch Herbie and Herbie native as reference series |
| Memorised templates | group-level split by expression skeleton and source problem; per-group results |
| Verifier bias creates the gap | certification rate and numerically-checked rate reported next to the primary metric; Herbie outputs that the rule set cannot certify are not counted as errors |

Claims allowed if successful: "SFT increased the certified-improvement rate on held-out FPBench/Herbie
expression groups under protocol v0.x". Claims not allowed even if successful: "beats Herbie" (unless both
quality and cost show it), "mathematically correct for all inputs" beyond the certified rule chains, "repairs
production code safely", "unseen by the base model" (public benchmarks may be in pre-training data).

## 2. Units, splits and data

- Independent unit: the **group** (union of tasks sharing an expression skeleton or a source problem name),
  not the task, not the input point.
- Public pool (proposal v1, `data/pool_v1_proposal.json`, sha256 `a90803a1…`): FPBench `408c85c0` + Herbie
  `bench/` `884621aa`, **up to 3 variables** (the spec's "1–2 in principle" is widened because ≤2 variables leaves
  only 27 held-out groups; see PP-DESIGN-01). Every FPCore form has an eligibility status in the manifest.
- Groups (spec v0.2): union of tasks with the same canonical skeleton (commutativity of `+`/`*`, variable
  renaming, constants abstracted) or the same source-function name stem (`, A`/`, B` variants). `scripts/check_split.py`
  verifies that no skeleton, name stem or exact semantic key spans two splits.
- **Fixable headroom (pre-candidate, original only):** original probe mean minus the *constant floor* (error of the
  exact function evaluated with the binary64 values of the constants, which no candidate can remove) ≥ 1.0 bit.
- **Split:** groups containing a headroom task, ordered by sha256(`precisionpatch-split-v1`:group), get exact counts
  test 60 % / dev 15 % / rest train → **test 40 groups (54 tasks), dev 10 (10), train 17 (35)**; groups without
  headroom go to train as "keep" examples (197 tasks). **All 36 tasks touched by any design-phase run are pinned to
  train with their groups** (the rule set was tuned on some of them).
- Test groups are never used for teacher generation, prompt choice, reward tuning, checkpoint selection or
  threshold tuning. The only test-split computation so far is the original program's error for eligibility.
- Training data: verified rewrites (certified) and explicit "keep" answers on train-split tasks plus
  generated families (`generator_family_id`, seed, parameters recorded). Generated families are built from
  rule templates over train-split skeletons only; no test skeleton is used as a template.
- Contamination check before training: `scripts/check_split.py` on the pool, plus the same skeleton / name-stem /
  exact-key check between every generated training task and every dev/test task (to be run on the teacher set).
  Generated families are built from train skeletons only.

## 3. Methods compared (same cohort, verifier, selector)

| Method | Budget | Notes |
|---|---|---|
| Original | — | effective improvement is 0 by definition |
| Rule beam search | beam 8, depth 4, ≤ 4000 expansions per branch, top-8 | certified by construction |
| Herbie guard-fixed, per branch | 60 s per task split over its branches (Herbie's `--timeout` is per input), seed 1, defaults | outputs matched to branches by `:name`; literals equal to a table constant, an integer in [-16,16] or a ratio p/q of such integers map into the contract; other literals, `fma` or new branches = `outside_contract` (not an error); the as-is output is also scored as a reference series |
| Herbie native | 60 s, defaults | reference series; may add branches; scored on the same audit |
| Base + protected grammar + common selector | k = 1 greedy and k = 8 (1 greedy + 7 at T = 0.7, top-p 0.95), ≤ 384 new tokens | Qwen3-4B-Instruct-2507 (non-thinking) |
| SFT + same environment | identical decoding and budget | primary comparison |
| SFT + RL | only if approved later | — |

Selection (all protected methods): generate within budget → verify → choose on probe only (certified, no new
non-finite outputs, probe mean improves by ≥ max(0.1 bit, 10 %), p95 not worse; lowest probe mean, then fewest
nodes) or abstain → score the choice once on the audit. `oracle-best@k` (best audit among certified
candidates) is reported as an upper bound only.

## 4. Metrics and decision rules

- Primary: **effective-improvement rate** = (# eligible test tasks whose deployed candidate is certified, has no
  new non-finite outputs, lowers the audit mean by ≥ max(0.1 bit, 10 % of the original mean) and does not raise
  the audit p95) / (# eligible test tasks). Syntax errors, rejections, keeps, timeouts all count as failures.
- Primary contrast: paired difference SFT − Base on the same tasks, k = 8; group-level bootstrap (10 000
  resamples of groups) 95 % CI; per-group table.
- **Co-primary diagnostics (reported next to the primary metric, same denominator):** parse-valid rate,
  certified rate, numerically-checked-only improvement rate. If SFT's gain comes with a much higher parse-valid
  or certified rate than Base but no gain on numerically-checked improvements, the result is read as "learned the
  contract/verifier vocabulary", not as numerical skill (competitor Hc4).
- **Format control:** a Base variant with two fixed train-split worked examples in the prompt (few-shot) is run
  on dev in the pilot; if it closes most of the SFT–Base gap, the contrast is reported against it too.
- Rule beam search is the in-vocabulary reference: an SFT gain that does not exceed it is reported as such.
- Secondary cohort (not in the primary metric): inputs where the original is non-finite but the reference is
  finite, to credit overflow-avoiding rewrites (Herbie's strength).
- Secondary: k = 1 rate; certification rate; numerically-checked-only improvement rate; abstention rate;
  out-of-contract rate; mean/p95 bits; candidates and verifier calls to first effective improvement (with
  budget-exhausted cases); wall / CPU / GPU time per task; quality–cost curve.
- Internal continuation guide (not a success criterion): dev rate +10 percentage points, or clearly lower
  cost at equal quality.
- Interpretation: positive = CI lower bound > 0; null = CI includes 0 → report as a negative/null result with
  the per-group breakdown; contradictory (SFT better on rate but worse on p95 / non-finite) → reported as such.

## 5. Seeds and repeats

Deterministic parts (oracle, verifier, rule search) are run once. Sampling seeds: 3 per method (0, 1, 2) for
the k = 8 setting. Training seeds: 3 if the budget allows, otherwise 1 with the result labelled exploratory.

## 6. Risks

| Risk | Early indicator | Mitigation |
|---|---|---|
| No GPU credits in time | HF/Modal credits not active by Dec 4 | approve a paid fallback or shrink to 1 seed |
| Base already saturates (rules easy) | dev Base rate ≥ 60 % | report; focus on cost (H2) |
| Too few eligible test groups | < 30 groups after headroom filter | add a generated-family test split, labelled separately |
| Verifier too narrow | many `numerically_checked` among true rewrites | report both rates; extend rules only on train/dev evidence |
| Herbie unavailable locally | install fails | run Herbie on a Linux machine; mark `not-run` meanwhile |
