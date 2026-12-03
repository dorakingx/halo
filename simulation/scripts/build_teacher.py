"""Build the SFT teacher set from TRAIN-split tasks only (pool v1 train + generated families).

For each task: probe-only cohort -> candidates from rule beam search (and Herbie for a fixed subset) -> the common
verifier and selector -> teacher answer = the selected certified edit, or {"edits": {}} (keep) when nothing is
selected. Generated tasks whose canonical skeleton, name stem or exact key collides with any dev/test task are
dropped. Writes data/teacher_v1/{train.jsonl, meta.jsonl, manifest.json}; train.jsonl is Halo's SFT format.

Usage: python scripts/build_teacher.py --n-generated 1200 --herbie-fraction 0.25 --workers 8
"""
import argparse, hashlib, json, multiprocessing as mp, pathlib, random, sys, time, traceback
from collections import Counter

from precisionpatch import VERIFIER_VERSION
from precisionpatch.baselines import fpcore_for_branch, herbie_form_to_candidate, rule_beam, run_herbie
from precisionpatch.expr import branches
from precisionpatch.generate import generate_task
from precisionpatch.llm import PROMPT_VERSION, build_prompt
from precisionpatch.pool import canonical_skeleton, exact_key, name_stem
from precisionpatch.task import Task, build_cohort
from precisionpatch.verify import original_bodies, score_points, select, verify_candidate

ROOT = pathlib.Path(__file__).resolve().parents[1]


def teach(args):
    tj, use_herbie, n_probe = args
    t0 = time.perf_counter()
    task = Task.from_json(tj)
    out = {"task_id": task.task_id, "source": task.provenance.get("source"),
           "family": task.provenance.get("generator_family_id") or task.provenance.get("root_expression_id")}
    try:
        co = build_cohort(task, n_probe, 0, seed=101)  # train-only seed, distinct from the evaluation cohorts
        if len(co.probe) < n_probe // 2:
            return {**out, "status": "ineligible_cohort"}
        orig = original_bodies(task)
        o_probe, _ = score_points(orig, task, co.probe)
        cands, _ = rule_beam(task, co, k=8)
        sources = ["rules"] * len(cands)
        if use_herbie:
            bids = [b for b, _, _ in branches(task.body)]
            forms, _, _ = run_herbie([fpcore_for_branch(task, b, f"{task.task_id}-{b}") for b in bids], 60 / len(bids), seed=1)
            by = {}
            for f in forms:
                for i in range(len(f) - 1):
                    if f[i] == ":name":
                        by[f[i + 1].strip('"')] = f
            hc = {}
            for b in bids:
                f = by.get(f"{task.task_id}-{b}")
                if f is not None:
                    c, note = herbie_form_to_candidate(f, task, b)
                    if c:
                        hc.update(c)
            if hc and len(hc) == len(bids):
                cands.append(hc)
                sources.append("herbie")
        recs = [verify_candidate(task, co, c, s, i, orig_probe=o_probe)[0] for i, (c, s) in enumerate(zip(cands, sources))]
        best = select(recs)
        edits = dict(best.raw) if best else {}
        probe_by_branch = {}
        for b in orig:
            pts = [p for p in co.probe if p.branch == b]
            if pts:
                probe_by_branch[b] = score_points(orig, task, pts)[0]
        msgs = build_prompt(task, probe_by_branch)
        answer = json.dumps({"edits": edits}, separators=(", ", ": "))
        return {**out, "status": "ok", "teacher": best.method if best else "keep", "edits": edits,
                "derivation": best.derivation if best else {}, "orig_probe_mean": o_probe.mean_b,
                "teacher_probe_mean": best.probe["mean_b"] if best else o_probe.mean_b,
                "n_candidates": len(cands), "herbie_used": use_herbie,
                "row": {"prompt": msgs + [{"role": "assistant", "content": answer}]},
                "sec": time.perf_counter() - t0}
    except Exception as e:
        return {**out, "status": "error", "error": repr(e)[:300], "trace": traceback.format_exc()[-800:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", default="data/pool_v1_proposal.json")
    ap.add_argument("--n-generated", type=int, default=1200)
    ap.add_argument("--gen-seed-offset", type=int, default=0)
    ap.add_argument("--herbie-fraction", type=float, default=0.25)
    ap.add_argument("--n-probe", type=int, default=256)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default="data/teacher_v1")
    a = ap.parse_args()
    pool = json.loads((ROOT / a.pool).read_text())
    tasks = [Task.from_json(t) for t in pool["tasks"]]
    held = [t for t in tasks if t.provenance["split_proposal"] in ("dev", "test")]
    held_keys = {("sk", canonical_skeleton(t)) for t in held} | {("stem", name_stem(t.name)) for t in held} | {("ex", exact_key(t)) for t in held}
    train = [t for t in tasks if t.provenance["split_proposal"] == "train"]
    gen, dropped = [], Counter()
    seen = set()
    for s in range(a.gen_seed_offset, a.gen_seed_offset + a.n_generated):
        g = generate_task(s)
        ks = {("sk", canonical_skeleton(g)), ("ex", exact_key(g))}
        if ks & held_keys:
            dropped["collides_with_dev_test"] += 1
            continue
        if exact_key(g) in seen:
            dropped["duplicate"] += 1
            continue
        seen.add(exact_key(g))
        gen.append(g)
    rng = random.Random("teacher-herbie-subset")
    jobs = [(t.to_json(), True, a.n_probe) for t in train] + [(g.to_json(), rng.random() < a.herbie_fraction, a.n_probe) for g in gen]
    outdir = ROOT / a.out
    outdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    results = []
    with mp.Pool(a.workers) as p:
        for i, r in enumerate(p.imap_unordered(teach, jobs, chunksize=4)):
            results.append(r)
            if (i + 1) % 100 == 0:
                print(f"{i + 1}/{len(jobs)} done, {time.time() - t0:.0f}s", flush=True)
    results.sort(key=lambda r: r["task_id"])
    ok = [r for r in results if r["status"] == "ok"]
    with open(outdir / "train.jsonl", "w") as f:
        for r in ok:
            f.write(json.dumps(r["row"], ensure_ascii=False) + "\n")
    with open(outdir / "meta.jsonl", "w") as f:
        for r in results:
            f.write(json.dumps({k: v for k, v in r.items() if k != "row"}, ensure_ascii=False) + "\n")
    data_sha = hashlib.sha256((outdir / "train.jsonl").read_bytes()).hexdigest()
    man = {"version": "teacher_v1", "verifier_version": VERIFIER_VERSION, "prompt_version": PROMPT_VERSION,
           "pool": a.pool, "pool_sha256_tasks": pool["sha256_tasks"], "n_generated_requested": a.n_generated,
           "generated_dropped": dict(dropped), "n_jobs": len(jobs), "status": dict(Counter(r["status"] for r in results)),
           "teacher": dict(Counter(r.get("teacher") for r in ok)),
           "by_source": dict(Counter((r["source"], r.get("teacher")) for r in ok).most_common()) if False else
           {f"{s}|{t}": n for (s, t), n in Counter((r["source"], r.get("teacher")) for r in ok).items()},
           "rows": len(ok), "train_jsonl_sha256": data_sha, "wall_s": round(time.time() - t0, 1),
           "cohort_seed": 101, "n_probe": a.n_probe, "herbie_fraction_generated": a.herbie_fraction}
    (outdir / "manifest.json").write_text(json.dumps(man, indent=1))
    print(json.dumps(man, indent=1))


if __name__ == "__main__":
    sys.exit(main())
