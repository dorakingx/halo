"""Pre-candidate scan of every pool task: cohort feasibility, oracle cost and the original's error (probe only).
Prints one JSON line per task as it goes. Uses probe-size cohorts only; the audit is not drawn."""
import json, sys, time, pathlib
from dataclasses import asdict
from precisionpatch.task import Task, build_cohort
from precisionpatch.verify import original_bodies, score_points
ROOT = pathlib.Path(__file__).resolve().parents[1]
pool = json.loads((ROOT / "data/pool_v0.json").read_text())
n_probe = int(sys.argv[1]) if len(sys.argv) > 1 else 64
for d in pool["tasks"]:
    t = Task.from_json(d)
    t0 = time.perf_counter()
    try:
        co = build_cohort(t, n_probe, 0, seed=0)
        st, _ = score_points(original_bodies(t), t, co.probe) if co.probe else (None, None)
        out = {"task_id": t.task_id, "split": t.provenance["split_proposal"], "group": t.provenance["root_expression_id"],
               "n": len(co.probe), "mean_b": st.mean_b if st else None, "p95_b": st.p95_b if st else None,
               "excl": co.exclusions, "sec": round(time.perf_counter() - t0, 2)}
    except Exception as e:
        out = {"task_id": t.task_id, "error": repr(e)[:200], "sec": round(time.perf_counter() - t0, 2)}
    print(json.dumps(out), flush=True)
