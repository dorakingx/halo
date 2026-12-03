# llm-smoke-000 — failed (stopped by hand), 2026-12-02

- What: Base `Qwen/Qwen3-4B-Instruct-2507` (rev cdbee75f), bf16 on Apple M2 Pro MPS (16 GB unified memory),
  one synthetic task outside the pool, greedy k=1 then 7 samples.
- What happened: the prompt was built and printed (see log.txt); model load and generation did not finish.
  The process sat in `MPSEventPool::synchronizeEvent` at 5–12 % CPU. System swap was 36.7 GB used of 37.9 GB
  (other projects were running on the same machine). Stopped after ~27 min of process time.
- Classification: environment failure (memory), not a model result. No Base-model number exists from this run.
- Consequence: Base inference for the 4B model must run on a GPU (HF Jobs / Modal / Brev) or on this Mac when it
  is otherwise idle. A plumbing check with Qwen3-0.6B follows (llm-plumbing-000), which says nothing about the
  4B Base model's ability.
