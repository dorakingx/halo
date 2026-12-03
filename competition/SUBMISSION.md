# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-hf
- Model: Qwen/Qwen3-4B-Instruct-2507
- Category (optimization tracks): not applicable
- Reference row (optimization tracks): not applicable
- Best-use tracks: none
- Team lead: @dorakingx
- Branch of the public fork that holds the final code: precisionpatch

## What changed and why

PrecisionPatch post-trains Qwen/Qwen3-4B-Instruct-2507 with Halo's `scripts/training/sft.py` (LoRA r 64, recipe
`simulation/configs/sft_qwen3_4b_lora_teacher_v1.yaml`) to rewrite floating-point programs that lose accuracy. The model
may edit only branch bodies; guards, constants and domains stay fixed. Every answer goes through one independent
verifier: it counts only if sound rewrite rules with interval-checked side conditions prove it equal to the original
and it lowers the error against the correctly rounded result on 4,096 audit inputs. The training answers come from
rule search and Herbie, never from an LLM, and use train-split programs only. Halo itself is unchanged; all project
code is under `simulation/`.

## Result

Effective-improvement rate on 54 held-out test tasks (40 groups), as a fraction of tasks, k=8 candidates: base model
0.0, released adapter (training seed 0) 0.130. 1x H200, bf16, 1 greedy + 7 sampled answers (temperature 0.7, top-p
0.95), at most 384 new tokens, sampling seeds 0, 1, 2 (3 repeats), 256 probe and 4,096 audit inputs per task.

- k=8, released adapter (training seed 0): 0.0 → 0.130
- k=8, training seed 1: 0.0 → 0.105; training seed 2: 0.0 → 0.105
- k=8, mean of 3 training seeds, the pre-registered primary: 0.0 → 0.113 (SFT minus Base, 95% group-bootstrap CI
  0.029 to 0.218)
- k=1, greedy only, mean of 3 training seeds: 0.0 → 0.093
- Against the base model with two worked examples in the prompt: 0.019 → 0.113
- Against rule beam search over the same rules, no LLM: 0.167 → 0.113 (SFT is lower)
- Against Herbie 2.3 restricted to the same contract: 0.074 → 0.113

## How to reproduce

```bash
python simulation/scripts/eval_model.py --model doraking/precisionpatch-qwen3-4b-lora --split test --sampling-seed 0
```

One GPU, measured on H200, about 6 minutes after the model download (1.3 minutes for the base model once the inputs are cached). `--model Qwen/Qwen3-4B-Instruct-2507` scores the
base model with the same command. Training: `python scripts/training/sft.py
simulation/configs/sft_qwen3_4b_lora_teacher_v1.yaml --seed=0 --report_to=none` (training data:
doraking/precisionpatch-data).

## What it builds on

- FPBench benchmark suite, https://github.com/FPBench/FPBench, commit 408c85c0: source programs
- Herbie benchmark suite and Herbie 2.3, https://github.com/herbie-fp/herbie, commit 884621aa: source programs, a
  baseline and 1 teacher row
- Qwen/Qwen3-4B-Instruct-2507: base model

## Limits

The fine-tuned model does not beat a plain rule beam search over the same rewrite rules (0.113 against 0.167, the
interval contains 0); it solves 7 tasks, the search 9, 5 of them shared. Herbie improves more programs numerically, but
mostly with new constants, fma or Taylor approximations outside the contract. The benchmarks are public, so held out
means held out from our training, not unseen by the base model. Programs have at most 3 variables, and certification
covers only the 57 built-in rules.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @dorakingx, 2026-12-02
