"""PrecisionPatch eval: ONE command that scores a model (base, or base + LoRA adapter) on a pool split.

Runs inside the public Halo image with no install (transformers, peft, torch and mpmath are there; python-flint is
not, so the mpmath interval backend is used). For every eligible task of the split: deterministic cohort (probe
256 / audit 4096, seed 0) -> k candidates (1 greedy + k-1 sampled) -> the common verifier -> selection on probe ->
one audit score. Prints and writes a JSON summary; the primary number is the effective-improvement rate.

  python simulation/scripts/eval_model.py --model Qwen/Qwen3-4B-Instruct-2507 --split dev --sampling-seed 0
  python simulation/scripts/eval_model.py --model Qwen/Qwen3-4B-Instruct-2507 --adapter <path-or-hub-id> --split dev
  python simulation/scripts/eval_model.py --model doraking/precisionpatch-qwen3-4b-lora --split test   # adapter as --model
"""
import argparse
import json
import multiprocessing as mp
import os
import pathlib
import sys
import time
from dataclasses import asdict

from huggingface_hub import file_exists, hf_hub_download

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))  # no install needed

from precisionpatch import VERIFIER_VERSION, numeric  # noqa: E402
from precisionpatch.expr import parse_candidate_body  # noqa: E402
from precisionpatch.llm import PROMPT_VERSION, build_prompt, parse_answer  # noqa: E402
from precisionpatch.task import Cohort, Task, build_cohort  # noqa: E402
from precisionpatch.verify import (CandidateRecord, is_effective, original_bodies, score_points, select,  # noqa: E402
                                   verify_candidate)


def _cohort(args):
    tj, n_probe, n_audit = args
    t = Task.from_json(tj)
    return t.task_id, build_cohort(t, n_probe, n_audit, seed=0).to_json()


def load_cohorts(tasks, n_probe, n_audit, cache_dir: pathlib.Path, workers: int):
    cache_dir.mkdir(parents=True, exist_ok=True)
    out, todo = {}, []
    for t in tasks:
        f = cache_dir / f"{t.task_id}-{t.spec_hash()}-{n_probe}-{n_audit}-0.json"
        if f.exists():
            out[t.task_id] = Cohort.from_json(json.loads(f.read_text()))
        else:
            todo.append(t)
    if todo:
        with mp.Pool(workers) as p:
            for tid, cj in p.imap_unordered(_cohort, [(t.to_json(), n_probe, n_audit) for t in todo]):
                out[tid] = Cohort.from_json(cj)
                t = next(x for x in todo if x.task_id == tid)
                (cache_dir / f"{tid}-{t.spec_hash()}-{n_probe}-{n_audit}-0.json").write_text(json.dumps(cj))
    return out


def resolve_adapter_model(model: str, revision: str, adapter: str) -> tuple[str, str, str]:
    """(model, revision, adapter) to load. A LoRA adapter given as --model is loaded on the base model and revision
    its adapter_config.json records, so one command scores the base model and the fine-tuned one alike."""
    local = pathlib.Path(model)
    is_adapter = (local / "adapter_config.json").is_file() if local.is_dir() else file_exists(model, "adapter_config.json")
    if not is_adapter:
        return model, revision, adapter
    if adapter:
        raise SystemExit(f"--model {model} is a LoRA adapter; pass a base model with --adapter, not two adapters")
    if local.is_dir():
        cfg = json.loads((local / "adapter_config.json").read_text())
    else:
        cfg = json.loads(pathlib.Path(hf_hub_download(model, "adapter_config.json")).read_text())
    return cfg["base_model_name_or_path"], cfg.get("revision") or revision, model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen3-4B-Instruct-2507")
    ap.add_argument("--revision", default="cdbee75f17c01a7cc42f958dc650907174af0554")
    ap.add_argument("--adapter", default="", help="LoRA adapter dir or Hub id (empty: base model)")
    ap.add_argument("--pool", default=str(ROOT / "data/pool_v1_proposal.json"))
    ap.add_argument("--split", default="dev", choices=["dev", "test"])
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--sampling-seed", type=int, default=0)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--max-new-tokens", type=int, default=384)
    ap.add_argument("--prompt-style", default="zero", choices=["zero", "fewshot"])
    ap.add_argument("--fewshot-file", default=str(ROOT / "data/fewshot_v1.json"))
    ap.add_argument("--n-probe", type=int, default=256)
    ap.add_argument("--n-audit", type=int, default=4096)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--out", default="")
    ap.add_argument("--cache-dir", default=os.environ.get("PP_CACHE_DIR", "/tmp/precisionpatch-cohorts"))
    a = ap.parse_args()
    a.model, a.revision, a.adapter = resolve_adapter_model(a.model, a.revision, a.adapter)

    t_start = time.time()
    pool = json.loads(pathlib.Path(a.pool).read_text())
    tasks = [Task.from_json(t) for t in pool["tasks"]
             if t["provenance"]["split_proposal"] == a.split and t["provenance"].get("headroom_eligible")]
    cohorts = load_cohorts(tasks, a.n_probe, a.n_audit, pathlib.Path(a.cache_dir), a.workers)
    t_cohort = time.time() - t_start

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(a.model, revision=a.revision)
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(a.model, revision=a.revision, dtype=torch.bfloat16).to(dev)
    if a.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter)
    model.eval()
    examples = json.loads(pathlib.Path(a.fewshot_file).read_text())["messages"] if a.prompt_style == "fewshot" else None

    prompts, meta = [], []
    for t in tasks:
        co = cohorts[t.task_id]
        orig = original_bodies(t)
        pb = {b: score_points(orig, t, [p for p in co.probe if p.branch == b])[0]
              for b in orig if any(p.branch == b for p in co.probe)}
        msgs = build_prompt(t, pb)
        if examples:
            msgs = msgs[:1] + examples + msgs[1:]
        prompts.append(tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True))
        meta.append(t)

    t_gen0 = time.time()
    texts: dict[str, list[str]] = {t.task_id: [] for t in tasks}
    gen_tokens = 0

    def run(batch_prompts, n, sample, seed):
        nonlocal gen_tokens
        enc = tok(batch_prompts, return_tensors="pt", padding=True).to(dev)
        torch.manual_seed(seed)
        kw = dict(max_new_tokens=a.max_new_tokens, num_return_sequences=n, pad_token_id=tok.eos_token_id)
        kw.update(dict(do_sample=True, temperature=a.temperature, top_p=0.95) if sample else dict(do_sample=False))
        with torch.no_grad():
            out = model.generate(**enc, **kw)
        gen = out[:, enc["input_ids"].shape[1]:]
        gen_tokens += int((gen != tok.pad_token_id).sum())
        return tok.batch_decode(gen, skip_special_tokens=True)

    for i in range(0, len(prompts), a.batch):
        bp, bt = prompts[i:i + a.batch], meta[i:i + a.batch]
        for t, s in zip(bt, run(bp, 1, False, a.sampling_seed)):
            texts[t.task_id].append(s)
        if a.k > 1:
            outs = run(bp, a.k - 1, True, a.sampling_seed)
            for j, t in enumerate(bt):
                texts[t.task_id].extend(outs[j * (a.k - 1):(j + 1) * (a.k - 1)])
    t_gen = time.time() - t_gen0

    rows, records = [], []
    for t in tasks:
        co = cohorts[t.task_id]
        orig = original_bodies(t)
        o_probe, _ = score_points(orig, t, co.probe)
        o_audit, _ = score_points(orig, t, co.audit)
        recs = []
        for i, tx in enumerate(texts[t.task_id]):
            edits, st = parse_answer(tx)
            if edits is None:
                recs.append(CandidateRecord(t.task_id, "llm", i, {"__unparseable__": tx[:200]}, parse_valid=False,
                                            parse_error=st, semantic_status="not_parsed"))
            else:
                recs.append(verify_candidate(t, co, edits, "llm", i, orig_probe=o_probe)[0])
        row = {"task_id": t.task_id, "group": t.provenance.get("root_expression_id"), "orig_audit_mean": o_audit.mean_b}
        for label, pick in (("k", select(recs)), ("k1", select([r for r in recs if r.candidate_index == 0]))):
            if pick is None:
                row[label] = {"deployed": False, "effective": False}
                continue
            bodies = dict(orig)
            for b, txt in pick.raw.items():
                bodies[b] = parse_candidate_body(txt, t.vars, t.table)
            au, _ = score_points(bodies, t, co.audit)
            row[label] = {"deployed": True, "candidate": pick.raw, "audit_mean": au.mean_b, "audit_p95": au.p95_b,
                          "effective": is_effective(o_audit, au) and pick.semantic_status == "certified"}
        n = len(recs)
        row["parse_valid_rate"] = sum(r.parse_valid for r in recs) / max(1, n)
        row["certified_rate"] = sum(r.semantic_status == "certified" for r in recs) / max(1, n)
        row["numcheck_improved"] = any(r.semantic_status in ("certified", "numerically_checked")
                                       and r.numerically_improved_probe for r in recs)
        rows.append(row)
        records += [r.to_json() for r in recs]

    N = len(rows)
    summary = {
        "model": a.model, "revision": a.revision, "adapter": a.adapter or None, "split": a.split, "k": a.k,
        "sampling_seed": a.sampling_seed, "prompt_style": a.prompt_style, "prompt_version": PROMPT_VERSION,
        "verifier_version": VERIFIER_VERSION, "numeric": numeric.describe(), "pool_sha256_tasks": pool["sha256_tasks"],
        "n_tasks": N, "n_groups": len({r["group"] for r in rows}),
        "effective_rate_k": sum(r["k"]["effective"] for r in rows) / max(1, N),
        "effective_rate_k1": sum(r["k1"]["effective"] for r in rows) / max(1, N),
        "parse_valid_rate": sum(r["parse_valid_rate"] for r in rows) / max(1, N),
        "certified_rate": sum(r["certified_rate"] for r in rows) / max(1, N),
        "numcheck_improved_rate": sum(r["numcheck_improved"] for r in rows) / max(1, N),
        "seconds": {"cohorts": round(t_cohort, 1), "generation": round(t_gen, 1), "total": round(time.time() - t_start, 1)},
        "generated_tokens": gen_tokens, "device": dev,
        "gpu": torch.cuda.get_device_name(0) if dev == "cuda" else None,
        "peak_vram_gb": round(torch.cuda.max_memory_allocated() / 2 ** 30, 2) if dev == "cuda" else None,
        "tasks": rows,
    }
    if a.out:
        pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(a.out).write_text(json.dumps(summary, indent=1))
        pathlib.Path(a.out).with_suffix(".records.jsonl").write_text("\n".join(json.dumps(r) for r in records) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "tasks"}, indent=1))


if __name__ == "__main__":
    main()
