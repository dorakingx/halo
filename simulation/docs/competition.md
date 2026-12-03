# Halo Competition: conditions that bind PrecisionPatch

Checked 2026-12-02 (JST afternoon). Evidence states: CONFIRMED = read in the cited source on that date;
USER_ASSUMPTION = stated by the participant; UNDETERMINED = not found.

## Dates

| Item | Value | State | Source |
|---|---|---|---|
| Submission cutoff | "Dec 10, 11:59 PM CET (10:59 PM UTC)" = **2026-12-11 07:59 JST** | CONFIRMED | `README.md` of `whitecircle/halo@competition` (commits `a7d02b5d` and `cd5d8f79`), Dates table; also `AGENTS.md`, Notion "Post-training" page ("Deadline: Dec 10, 11:59 PM CET") |
| What must be in place by then | final code on one branch of the **public fork** of `whitecircle/halo`, with `competition/submission.yaml` + `competition/SUBMISSION.md`; model + datasets public on HuggingFace; writeup on a HF Space or Lovable; X post linked in `finetune.post` | CONFIRMED | `AGENTS.md` (Post-training tracks; Before the final submission) |
| Rerun and judging | Dec 11–17; winners Dec 18 | CONFIRMED | README Dates |
| Credit claim window | email of 2026-12-01 21:16 UTC: "You have 3 days to join Discord and claim your credits" → about **2026-12-04 21:16 UTC = 2026-12-05 06:16 JST** if counted from the email | CONFIRMED (text) / exact cut-off UNDETERMINED | competition email to the participant's registration address |
| Internal target | reproducible version frozen by 2026-12-09 JST | internal (not official) | execution prompt |

The event end date is not used as the submission deadline.

## Track

- Planned track ID: **`ft-hf`** ("Best HuggingFace post-training: use Halo for post-training any model from
  Hugging Face on a task of your choice"). Qwen3 is in Halo's compatibility matrix and no partner track names
  it, so Qwen3 work belongs to the HuggingFace track (`AGENTS.md`, "Name the track"). State: CONFIRMED rule;
  the track choice itself must be confirmed by the participant (AGENTS.md step 3).
- Not the optimization track: PrecisionPatch optimizes numerical *expressions*, not Halo's training speed.

## How post-training entries are judged (Notion "Post-training", read 2026-12-02)

| Criterion | Points |
|---|---|
| Objective result on your eval and on the fresh items, as measured by the organizers | 35 |
| Usefulness | 20 |
| Data and evals make sense and drive the result | 20 |
| Writeup | 25 |

- "The limit for everything except retraining and evaluating the model is 30 minutes, then it's a hard cut."
- Organizers rerun the eval (`finetune.eval_command`: ONE command, run on the base model and the trained one,
  3 seeds), test on fresh items, check contamination (exact and near duplicates between training data and
  eval), and run a general regression check.
- Licensing (Notion "How to submit", Terms §6.2): changes to Halo → Halo License; separate code, data
  pipelines, datasets, evals → Apache-2.0; a trained model follows its base model's license; third-party data
  and models must be credited with versions.

## Rules that constrain how we work (AGENTS.md of the competition branch)

- Work only in the participant's **private copy** created by `competition/setup.sh`; push as you go (the
  `halo-competition` GitHub App copies pushed branches about every 30 min; that is the record of priority).
- Before changing files / launching jobs / pushing: (1) setup checks pass, (2) the participant's
  acknowledgment is recorded in `competition/SUBMISSION.md`, (3) the track ID is written in the manifest.
- Do not create forks or repositories by hand; do not push to the public fork, publish on HF, or post anything
  without the participant's word in the same conversation.
- No secrets, no files > 10 MB, changed files < 100 MB total; no symlinks / submodules / nested `.git`.
- Disqualifying: prompt injection aimed at judges, passing off others' work, a loophole, invented or
  cherry-picked numbers, an eval tuned on its own test items, work that does not run on Halo.

## Current state of this checkout (2026-12-02)

| Check | State |
|---|---|
| Local clone of `whitecircle/halo` branch `competition`; `work` fast-forwarded to the tip `cd5d8f79058feb1b85a57632cd79c3ebd96d9c00` (2026-12-02 08:01 UTC; changes since `a7d02b5d` touch only the optimization kit, Meta rows and a Hopper kernel fix — nothing for `ft-hf`) | done |
| Local branch `work` from that commit; local `main` ref fetched so setup.sh can reuse this clone | done |
| `origin` = participant's private copy (private) | done 2026-12-02: `dorakingx/halo-private`, PRIVATE (official setup.sh) |
| `halo` remote, `base_commit` in manifest | done: `cd5d8f79058feb1b85a57632cd79c3ebd96d9c00`, ancestry checked |
| GitHub App installed | done: on `dorakingx/halo-private` and `dorakingx/halo` only (Only select repositories) |
| Acknowledgment in `competition/SUBMISSION.md` | done: @dorakingx, 2026-12-02 (participant's own yes) |
| `track: ft-hf` in the manifest | done (with `extra.model`) |

Public fork `dorakingx/halo` (fork of whitecircle/halo) created by setup.sh; it holds only Halo's `competition` and `main` branches. Our work is pushed only to the private copy.

## Compute and credits (checked in the participant's Brave session and mail, 2026-12-02)

| Source | Amount (guide) | State for this participant | What it needs |
|---|---|---|---|
| HuggingFace | $150 | **claimed 2026-12-03** from the coupon e-mail of 2026-12-02 15:37 UTC; balance $150.00, valid 365 days. HF's Jobs guide: available to any account with a positive credit balance (no PRO, no card); H200 $5.00/h | an HF token login for the CLI (participant) |
| Modal | $200 | account created 2026-12-02 (workspace `dorakingx`, Starter $1/month without a card); **claim form not yet sent**: it asks to confirm the required steps, which include a payment method | **card on file** (participant) → then the form |
| NVIDIA Brev | $100 | **not available yet**: "Redeem your code ... still under construction till Thursday" | wait |
| Firecrawl, Lovable, White Circle, Mistral, OpenAI, OpenRouter, Nebius, Baseten | API credits | codes or forms exist on the personal page (unlocked 2026-12-02); not needed for training | — |
| Local machine | Apple M2 Pro, 12 cores, 16 GB unified memory, macOS 27.0.1 | Halo itself cannot run here (needs Hopper/Blackwell, x86_64 Linux) | — |

No personal codes, keys or credit URLs are stored in this repository.
