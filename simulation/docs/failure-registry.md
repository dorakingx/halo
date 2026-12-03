# Failure registry

Append-only. Runs that failed or were stopped, with the cause and what it means.

| run_id | date | what failed | cause | systematic? | consequence |
|---|---|---|---|---|---|
| herbie docker probe (no id) | 2026-12-02 | `uwplse/herbie:latest` (amd64) in Docker on Apple silicon | under emulation Racket printed `error reading from ~a ("petite")` and hung; first attempt also used a missing `timeout` binary | yes (platform) | Herbie runs natively: Racket 9.3 (Homebrew `minimal-racket`) + `raco pkg install herbie` → Herbie 2.3 |
| scan-000 | 2026-12-02 | pre-candidate pool scan hung on `(+ (- (exp x) 1) (exp (- x)))` over the full binary64 range | exact conversion of an arb endpoint near e^(1e308) (a ~1e308-bit integer) | yes (bug) | fixed: magnitude screens in `arb_round_b64` before any exact conversion |
| scan-001 | 2026-12-02 | scan hung on `(exp (- (- 1 (* x x))))` | huge-but-wide balls passed the screen; mpmath fallback ran on unbounded values | yes (bug) | fixed: undecided when a ball straddles the overflow edge; mpmath fallback only after a finite straddling enclosure |
| llm-smoke-000 | 2026-12-02 | Qwen3-4B-Instruct-2507 on MPS (16 GB Mac) | system swap 36.7 / 37.9 GB used with other projects running; generation never returned | environment | no Base-4B number; needs a GPU or an idle Mac |
| pilot-base-000 | 2026-12-02 | Modal app refused before running | 'Please add a payment method to use H100 GPU functions.' (Starter plan, no card) | yes (account) | needs a card on the Modal workspace; image already built and cached |
| pilot-sft-001 | 2026-12-03 | HF Jobs driver did not start | record_run ran it from simulation/ (script path not found, exit 127) | yes (bug) | rerun from the repository root; no GPU used |
| pilot-sft-002 | 2026-12-03 | driver stopped before upload | `hf auth whoami --format json` names the user under `user`, not `name` | yes (bug) | fixed; no GPU used |
| pilot-sft-003 | 2026-12-03 | both jobs exited in seconds | `bash -lc "<cmd>"` lost its flags through `hf jobs run`; the string ran as a file name | yes (bug) | job runs a plain entry script (infra/hf_job_entry.sh); seconds of H200 time |
| pilot-sft-004 (SFT evals) | 2026-12-03 | SFT evaluations skipped | Halo saves the LoRA adapter under output_dir/checkpoint-<step>, not at output_dir | yes (bug) | eval-sft phase resolves the last checkpoint; rerun as pilot-sft-004-evalsft |
