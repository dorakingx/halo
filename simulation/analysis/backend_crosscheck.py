"""Independent-implementation check of the oracle: build the same probe cohorts (train/dev tasks of the pool) with
the arb backend and with the mpmath.iv backend, and compare every reference value bit for bit.
Usage: python analysis/backend_crosscheck.py  (spawns both backends; writes analysis/backend_crosscheck.json)"""
import json, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHILD = r'''
import json, sys
from precisionpatch.task import Task, build_cohort
from precisionpatch import numeric
pool = json.load(open(sys.argv[1]))
out = {"backend": numeric.BACKEND, "tasks": {}}
for d in pool["tasks"]:
    if d["provenance"]["split_proposal"] not in ("train", "dev"):
        continue
    t = Task.from_json(d)
    co = build_cohort(t, 64, 0, seed=7)
    out["tasks"][t.task_id] = {"pts": [[p.key(), p.ref.hex(), p.ref_status] for p in co.probe], "excl": co.exclusions}
print(json.dumps(out))
'''


def run(backend):
    env = dict(os.environ, PP_NUMERIC_BACKEND=backend)
    r = subprocess.run([sys.executable, "-c", CHILD, str(ROOT / "data/pool_v1_proposal.json")], capture_output=True,
                       text=True, env=env, check=True)
    return json.loads(r.stdout)


a, m = run("arb"), run("mpmath")
n_pts = same = diff = only = 0
examples = []
for tid, ta in a["tasks"].items():
    tm = m["tasks"][tid]
    pa = {tuple(k): (v, s) for k, v, s in ta["pts"]}
    pm = {tuple(k): (v, s) for k, v, s in tm["pts"]}
    for k in set(pa) | set(pm):
        if k in pa and k in pm:
            n_pts += 1
            if pa[k][0] == pm[k][0]:
                same += 1
            else:
                diff += 1
                examples.append({"task": tid, "x": k, "arb": pa[k], "mpmath": pm[k]})
        else:
            only += 1
res = {"tasks": len(a["tasks"]), "points_in_both": n_pts, "identical_reference": same, "different": diff,
       "in_one_backend_only": only, "examples": examples[:10]}
(ROOT / "analysis/backend_crosscheck.json").write_text(json.dumps(res, indent=1))
print(json.dumps({k: v for k, v in res.items() if k != "examples"}))
