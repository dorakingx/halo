"""Proposal for pool v1 (NOT locked): up to MAX_VARS variables; FIXABLE headroom computed on the original program
only (original probe mean minus the 'constant floor': the error that remains even for the exact real function
evaluated with the binary64 values of the constants); group split 40/15/45 among groups that contain a headroom
task; groups without headroom go to train (they can only teach 'keep'); every task used in any design-phase run
(runs/*/summary.json) is pinned to train with its whole group. Writes the proposal and prints counts. No method is
run.

Usage: python scripts/propose_pool_v1.py --max-vars 3
"""
import argparse, collections, hashlib, json, pathlib, subprocess
from precisionpatch import task as T
from precisionpatch.expr import read_sexprs
from precisionpatch.pool import assign_split, assign_split_counts, dedupe_and_group
from precisionpatch.task import build_cohort
from precisionpatch import fp64
from precisionpatch.evaluate import reference
from precisionpatch.expr import Constant, ConstTable
from precisionpatch.verify import original_bodies, score_points


def floor_mean(t, points):
    """Mean bits of the correctly rounded exact function with binary64-rounded constants (unavoidable error)."""
    tb = ConstTable(tuple(Constant.make(c.cid, "binary64", c.b64.hex()) for c in t.table.consts))
    bodies = original_bodies(t)
    tot = 0.0
    for pt in points:
        r = reference(bodies[pt.branch], pt.env, tb)
        y = r.value if r.status in ("certified_rounding", "precision_stable") else float("nan")
        tot += fp64.bits_error(y, pt.ref)
    return tot / max(1, len(points))

ROOT = pathlib.Path(__file__).resolve().parents[1]


def commit_of(p):
    return subprocess.run(["git", "-C", str(p), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


ap = argparse.ArgumentParser()
ap.add_argument("--max-vars", type=int, default=3)
ap.add_argument("--min-headroom", type=float, default=1.0)
ap.add_argument("--seed", default="precisionpatch-split-v1")
ap.add_argument("--out", default="data/pool_v1_proposal.json")
ap.add_argument("--fractions", default="0.40,0.15,0.45", help="train,dev,test over headroom groups")
a = ap.parse_args()
srcs = [("fpbench", ROOT / "data/external/FPBench", "benchmarks"), ("herbie", ROOT / "data/external/herbie-src", "bench")]
tasks, log = [], []
for label, repo, sub in srcs:
    c = commit_of(repo)
    for f in sorted((repo / sub).rglob("*.fpcore")):
        rel = f"{label}/{f.relative_to(repo / sub)}"
        for i, form in enumerate(read_sexprs(f.read_text())):
            if not (isinstance(form, list) and form and form[0] == "FPCore"):
                continue
            try:
                t, st, name = T.fpcore_to_task(form, rel, i, c, max_vars=a.max_vars)
            except Exception:
                t, st, name = None, "parse_error", f"#{i}"
            log.append({"file": rel, "index": i, "name": name, "status": st})
            if t:
                t.provenance["source"] = label
                tasks.append(t)
uniq, groups, dups = dedupe_and_group(tasks)
head = {}
for t in uniq:
    co = build_cohort(t, 256, 0, seed=0)
    ok = len(co.probe) >= 128
    m = score_points(original_bodies(t), t, co.probe)[0].mean_b if ok else None
    fl = floor_mean(t, co.probe) if ok else None
    t.provenance["scan_probe_mean_b"] = m
    t.provenance["scan_probe_constant_floor_b"] = fl
    head[t.task_id] = bool(ok and (m - fl) >= a.min_headroom)
pinned = set()
for summ in sorted((ROOT / "runs").glob("*/summary.json")):
    for row in json.loads(summ.read_text()):
        pinned.add(row["task_id"])
pinned_groups = {t.provenance["root_expression_id"] for t in uniq if t.task_id in pinned}
hgroups = sorted(g for g, ids in groups.items() if any(head[i] for i in ids) and g not in pinned_groups)
fr = [float(x) for x in a.fractions.split(",")]
n_test = round(fr[2] * len(hgroups))
n_dev = round(fr[1] * len(hgroups))
split = assign_split_counts(hgroups, a.seed, {"test": n_test, "dev": n_dev, "train": 0})
for g in groups:
    split.setdefault(g, "train")  # no-headroom groups and pinned (design-phase) groups
for t in uniq:
    g = t.provenance["root_expression_id"]
    t.provenance["split_proposal"] = split[g]
    t.provenance["headroom_eligible"] = head[t.task_id]
cnt = collections.Counter((split[t.provenance["root_expression_id"]], head[t.task_id]) for t in uniq)
gcnt = collections.Counter(split[g] for g in hgroups)
out = {"version": "pool_v1_proposal", "split_fractions_headroom_groups": a.fractions, "pinned_to_train_task_ids": sorted(pinned & {t.task_id for t in uniq}),
       "pinned_groups": sorted(pinned_groups), "max_vars": a.max_vars, "min_headroom_bits": a.min_headroom, "split_seed": a.seed,
       "eligibility_counts": dict(collections.Counter(r["status"] for r in log)), "n_unique": len(uniq),
       "n_groups": len(groups), "headroom_groups_by_split": dict(gcnt),
       "tasks_by_split_and_headroom": {f"{k[0]}|{'headroom' if k[1] else 'no_headroom'}": v for k, v in cnt.items()},
       "groups": groups, "tasks": [t.to_json() for t in uniq], "eligibility_log": log, "duplicates": dups}
out["sha256_tasks"] = hashlib.sha256(json.dumps(out["tasks"], sort_keys=True).encode()).hexdigest()
(ROOT / a.out).write_text(json.dumps(out, indent=1, sort_keys=True))
print(json.dumps({k: out[k] for k in ("max_vars", "n_unique", "n_groups", "pinned_groups", "headroom_groups_by_split", "tasks_by_split_and_headroom", "sha256_tasks")}, indent=1))
