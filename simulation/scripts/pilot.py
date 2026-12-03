"""Design-phase baseline pilot on train/dev tasks: original, rule beam search, Herbie (guard-fixed), Base LLM.

Every method goes through the same cohort, verifier and selector; the audit is scored only after selection.
Writes runs/<run_id>/{config.json, cohorts/, records.jsonl, summary.json}.

Usage:
  python scripts/pilot.py --run-id pilot-001 --task-ids fpb-... --methods original,rules,herbie,llm
  python scripts/pilot.py --run-id pilot-002 --n-tasks 12 --splits train,dev --min-headroom 1.0
"""
import argparse
import json
import math
import os
import pathlib
import platform
import resource
import subprocess
import sys
import time
from dataclasses import asdict

from precisionpatch import VERIFIER_VERSION, fp64
from precisionpatch.baselines import (fpcore_for_branch, herbie_form_to_candidate, herbie_reference_body,
                                     rule_beam, run_herbie)
from precisionpatch.expr import branches, to_sexpr
from precisionpatch.task import Cohort, Task, build_cohort
from precisionpatch.verify import (ErrStats, is_effective, original_bodies, score_points, select,
                                   verify_candidate)

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_pool(path):
    d = json.loads((ROOT / path).read_text())
    return {t["task_id"]: Task.from_json(t) for t in d["tasks"]}, d


def get_cohort(task: Task, run_dir: pathlib.Path, n_probe: int, n_audit: int, seed: int) -> tuple[Cohort, float]:
    cache = ROOT / "runs" / "_cohort_cache" / f"{task.task_id}-{task.spec_hash()}-{n_probe}-{n_audit}-{seed}-{VERIFIER_VERSION}.json"
    if cache.exists():
        return Cohort.from_json(json.loads(cache.read_text())), 0.0
    t0 = time.perf_counter()
    co = build_cohort(task, n_probe, n_audit, seed)
    dt = time.perf_counter() - t0
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(co.to_json()))
    return co, dt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--pool", default="data/pool_v0.json")
    ap.add_argument("--task-ids", default="")
    ap.add_argument("--n-tasks", type=int, default=0)
    ap.add_argument("--splits", default="train,dev")
    ap.add_argument("--min-headroom", type=float, default=0.0, help="original probe mean bits (pre-candidate)")
    ap.add_argument("--methods", default="original,rules,herbie,llm")
    ap.add_argument("--n-probe", type=int, default=256)
    ap.add_argument("--n-audit", type=int, default=4096)
    ap.add_argument("--cohort-seed", type=int, default=0)
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--herbie-timeout", type=float, default=60)
    ap.add_argument("--model", default="Qwen/Qwen3-4B-Instruct-2507")
    ap.add_argument("--revision", default="cdbee75f17c01a7cc42f958dc650907174af0554")
    ap.add_argument("--llm-temperature", type=float, default=0.7)
    ap.add_argument("--llm-max-new", type=int, default=384)
    ap.add_argument("--no-thinking", action="store_true", help="pass enable_thinking=False (hybrid Qwen3 models)")
    ap.add_argument("--llm-device", default=None)
    ap.add_argument("--sampling-seed", type=int, default=0)
    ap.add_argument("--approved-main", default="", help="decision id that approved opening the test split (PP-MAIN-01)")
    args = ap.parse_args()

    run_dir = ROOT / "runs" / args.run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    pool, meta = load_pool(args.pool)
    splits = set(args.splits.split(","))
    if "test" in splits:
        assert args.approved_main == "PP-MAIN-01", "the test split opens only under the approved main run (PP-MAIN-01)"
    if args.task_ids:
        ids = args.task_ids.split(",")
    else:
        ids = sorted(t for t, task in pool.items() if task.provenance.get("split_proposal") in splits)
    for i in ids:
        assert pool[i].provenance.get("split_proposal") in splits, f"{i} is not in {splits}"
    methods = args.methods.split(",")
    cfg = vars(args) | {"verifier_version": VERIFIER_VERSION, "pool_sha256": meta.get("sha256_tasks"),
                        "python": sys.version, "platform": platform.platform(), "machine": platform.machine(),
                        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    (run_dir / "config.json").write_text(json.dumps(cfg, indent=1))
    rec_f = open(run_dir / "records.jsonl", "w")

    gen = None
    if "llm" in methods:
        from precisionpatch.llm import DecodeConfig, HFGenerator, PROMPT_VERSION, build_prompt, parse_answer
        t0 = time.perf_counter()
        gen = HFGenerator(args.model, args.revision, device=args.llm_device,
                          template_kwargs={"enable_thinking": False} if args.no_thinking else None)
        cfg["llm_load_s"] = time.perf_counter() - t0
        cfg["llm_device"] = gen.device
        cfg["prompt_version"] = PROMPT_VERSION

    summary = []
    chosen = 0
    for tid in ids:
        if args.n_tasks and chosen >= args.n_tasks:
            break
        task = pool[tid]
        co, cohort_s = get_cohort(task, run_dir, args.n_probe, args.n_audit, args.cohort_seed)
        if len(co.probe) < args.n_probe // 2 or len(co.audit) < args.n_audit // 2:
            summary.append({"task_id": tid, "status": "ineligible_cohort", "exclusions": co.exclusions})
            continue
        orig = original_bodies(task)
        o_probe, _ = score_points(orig, task, co.probe)
        if o_probe.mean_b < args.min_headroom:
            summary.append({"task_id": tid, "status": "below_headroom", "orig_probe_mean": o_probe.mean_b})
            continue
        chosen += 1
        o_audit, _ = score_points(orig, task, co.audit)
        row = {"task_id": tid, "name": task.name, "body": to_sexpr(task.body, task.table),
               "group": task.provenance.get("root_expression_id"), "split": task.provenance.get("split_proposal"),
               "cohort_s": cohort_s, "n_probe": len(co.probe), "n_audit": len(co.audit),
               "exclusions": co.exclusions, "orig_probe": asdict(o_probe), "orig_audit": asdict(o_audit),
               "methods": {}}
        print(f"== {tid} {task.name[:40]} | {row['body'][:70]} | orig audit mean {o_audit.mean_b:.2f}", flush=True)
        for m in methods:
            t0, c0 = time.perf_counter(), time.process_time()
            cost = {}
            cands: list[dict] = []
            gen_notes = {}
            if m == "original":
                cands = []
            elif m == "rules":
                cands, cst = rule_beam(task, co, k=args.k)
                cost = asdict(cst)
            elif m == "herbie":
                bids = [b for b, _, _ in branches(task.body)]
                cores = [fpcore_for_branch(task, b, f"{tid}-{b}") for b in bids]
                # Herbie's --timeout is per input: split the per-task budget over the branches
                forms, cst, raw = run_herbie(cores, args.herbie_timeout / len(bids), seed=1)
                by_name = {}
                for f in forms:
                    for i in range(len(f) - 1):
                        if f[i] == ":name" and isinstance(f[i + 1], str):
                            by_name[f[i + 1].strip('"')] = f
                forms_by_branch = [by_name.get(f"{tid}-{b}") for b in bids]
                cost = asdict(cst)
                per_branch = {}
                notes = {}
                ref_bodies = {}
                from precisionpatch.baselines import reference_builder
                cb_shared = reference_builder(task)  # one builder for all branches: distinct literal IDs
                for b, f in zip(bids, forms_by_branch):
                    if f is None:
                        notes[b] = "no_output"
                        continue
                    c, note = herbie_form_to_candidate(f, task, b)
                    notes[b] = note
                    if c:
                        per_branch.update(c)
                    rb, _, rnote = herbie_reference_body(f, task, cb_shared)
                    if rb is not None:
                        ref_bodies[b] = rb
                ref_table = cb_shared.table()
                gen_notes = {"contract": notes, "n_forms": len(forms), "raw_tail": raw[-1500:],
                             "timeout_per_branch_s": args.herbie_timeout / len(bids)}
                # reference series: Herbie's output as-is (may break the contract), scored on the same audit
                if len(ref_bodies) == len(bids):
                    try:
                        from precisionpatch.baselines import score_general
                        rs = score_general(ref_bodies, ref_table, task, co.audit)
                        gen_notes["reference_series_audit"] = asdict(rs)
                        gen_notes["reference_series_effective_numeric"] = is_effective(o_audit, rs)
                    except Exception as e:
                        gen_notes["reference_series_error"] = repr(e)[:200]
                cands = [per_branch] if per_branch and len(per_branch) == len(bids) else []
            elif m == "llm":
                from precisionpatch.llm import DecodeConfig, build_prompt, parse_answer
                probe_by_branch = {}
                for b in orig:
                    pts = [p for p in co.probe if p.branch == b]
                    if pts:
                        probe_by_branch[b] = score_points(orig, task, pts)[0]
                msgs = build_prompt(task, probe_by_branch)
                texts, cst = gen.generate(msgs, DecodeConfig(n=1, temperature=0.0, max_new_tokens=args.llm_max_new))
                texts2, cst2 = ([], None)
                if args.k > 1:
                    texts2, cst2 = gen.generate(msgs, DecodeConfig(n=args.k - 1, temperature=args.llm_temperature,
                                                                   top_p=0.95, max_new_tokens=args.llm_max_new, seed=args.sampling_seed))
                cost = {"greedy": asdict(cst), "sampled": asdict(cst2) if cst2 else None}
                parsed = []
                for tx in texts + texts2:
                    e, st = parse_answer(tx)
                    parsed.append({"status": st, "text": tx[:600]})
                    cands.append(e if e is not None else {"__unparseable__": tx[:200]})
                gen_notes = {"outputs": parsed, "prompt_chars": sum(len(x["content"]) for x in msgs)}
            gen_s = time.perf_counter() - t0
            recs = []
            for i, c in enumerate(cands):
                if "__unparseable__" in c:
                    from precisionpatch.verify import CandidateRecord
                    r = CandidateRecord(tid, m, i, c, parse_valid=False, parse_error="output not valid JSON contract",
                                        semantic_status="not_parsed")
                else:
                    r, _ = verify_candidate(task, co, c, m, i, orig_probe=o_probe)
                recs.append(r)
            best_k = select(recs)
            best_1 = select([r for r in recs if r.candidate_index == 0]) if recs else None
            if best_k is not None:
                best_k.selected_for_deployment = True  # the k-budget deployment (the k=1 pick is in summary only)
            res = {"generate_s": gen_s, "cpu_s": time.process_time() - c0, "cost": cost, "notes": gen_notes,
                   "n_candidates": len(cands),
                   "status_counts": {s: sum(1 for r in recs if r.semantic_status == s) for s in
                                     ("certified", "numerically_checked", "unresolved", "rejected", "unchanged", "not_parsed")},
                   "parse_valid": sum(1 for r in recs if r.parse_valid)}
            for label, best in (("select_k", best_k), ("select_1", best_1)):
                if best is None:
                    res[label] = {"deployed": False, "effective": False, "audit": asdict(o_audit)}
                    continue
                bodies = dict(orig)
                from precisionpatch.expr import parse_candidate_body
                for b, txt in best.raw.items():
                    bodies[b] = parse_candidate_body(txt, task.vars, task.table)
                a, _ = score_points(bodies, task, co.audit)
                res[label] = {"deployed": True, "candidate": best.raw, "semantic_status": best.semantic_status,
                              "derivation": best.derivation, "audit": asdict(a),
                              "effective": is_effective(o_audit, a) and best.semantic_status == "certified"}
            # oracle-best@k (upper bound, NOT deployable): effective if ANY certified candidate is effective on audit
            ob = None
            for r in recs:
                if r.semantic_status != "certified":
                    continue
                bodies = dict(orig)
                from precisionpatch.expr import parse_candidate_body
                for b, txt in r.raw.items():
                    bodies[b] = parse_candidate_body(txt, task.vars, task.table)
                a, _ = score_points(bodies, task, co.audit)
                eff = is_effective(o_audit, a)
                if ob is None or (eff, -a.mean_b) > (ob["effective"], -ob["audit"]["mean_b"]):
                    ob = {"candidate": r.raw, "audit": asdict(a), "effective": eff}
            res["oracle_best_at_k"] = ob
            row["methods"][m] = res
            for r in recs:
                rec_f.write(json.dumps(r.to_json()) + "\n")
            print(f"   {m:8s} gen {gen_s:7.1f}s  cands {len(cands)}  status {res['status_counts']}  "
                  f"sel_k eff={res['select_k']['effective']} audit_mean={res['select_k']['audit']['mean_b']:.2f}", flush=True)
        summary.append(row)
        (run_dir / "summary.json").write_text(json.dumps(summary, indent=1))
    cfg["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    cfg["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6
    (run_dir / "config.json").write_text(json.dumps(cfg, indent=1))
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=1))
    rec_f.close()


if __name__ == "__main__":
    main()
