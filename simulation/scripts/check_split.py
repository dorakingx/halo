"""Leakage check for a pool proposal: no canonical skeleton, name stem or exact semantic key is shared between
different splits, and no task used in a design-phase run is outside train. Exit 1 on any violation."""
import json, pathlib, sys
from collections import defaultdict
from precisionpatch.pool import canonical_skeleton, exact_key, name_stem
from precisionpatch.task import Task

ROOT = pathlib.Path(__file__).resolve().parents[1]
path = sys.argv[1] if len(sys.argv) > 1 else "data/pool_v1_proposal.json"
d = json.loads((ROOT / path).read_text())
tasks = [Task.from_json(t) for t in d["tasks"]]
split = {t.task_id: t.provenance["split_proposal"] for t in tasks}
problems = []
for keyname, fn in (("skeleton", canonical_skeleton), ("name_stem", lambda t: name_stem(t.name)), ("exact", exact_key)):
    seen = defaultdict(set)
    for t in tasks:
        seen[fn(t)].add(split[t.task_id])
    bad = {k: v for k, v in seen.items() if len(v) > 1}
    if bad:
        problems.append(f"{keyname}: {len(bad)} keys span splits, e.g. {list(bad.items())[:2]}")
pinned = set(d.get("pinned_to_train_task_ids", []))
off = sorted(i for i in pinned if split.get(i) != "train")
if off:
    problems.append(f"design-phase tasks outside train: {off}")
print(json.dumps({"file": path, "tasks": len(tasks), "pinned": len(pinned), "problems": problems}, indent=1))
sys.exit(1 if problems else 0)
