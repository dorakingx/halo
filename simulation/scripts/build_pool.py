"""Build the public task pool manifest (eligibility log, de-duplication, provenance groups, group split).

Usage: python scripts/build_pool.py --out data/pool_v0.json
Inputs are the pinned FPBench and Herbie checkouts under data/external (see data/README.md).
"""
import argparse
import collections
import hashlib
import json
import pathlib
import subprocess
import sys

from precisionpatch.pool import assign_split, dedupe_and_group, load_sources

ROOT = pathlib.Path(__file__).resolve().parents[1]


def commit_of(path: pathlib.Path) -> str:
    return subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/pool_v0.json")
    ap.add_argument("--split-seed", default="precisionpatch-split-v0")
    args = ap.parse_args()
    fpb = ROOT / "data/external/FPBench"
    hb = ROOT / "data/external/herbie-src"
    sources = [("fpbench", str(fpb / "benchmarks"), commit_of(fpb)), ("herbie", str(hb / "bench"), commit_of(hb))]
    tasks, log = load_sources(sources)
    uniq, groups, dups = dedupe_and_group(tasks)
    split = assign_split(sorted(groups), args.split_seed, {"train": 0.5, "dev": 0.2, "test": 0.3})
    for t in uniq:
        t.provenance["split_proposal"] = split[t.provenance["root_expression_id"]]
    out = {
        "version": "pool_v0",
        "sources": [{"label": l, "dir": str(pathlib.Path(d).relative_to(ROOT)), "commit": c} for l, d, c in sources],
        "split_seed": args.split_seed,
        "split_fractions": {"train": 0.5, "dev": 0.2, "test": 0.3},
        "eligibility_counts": dict(collections.Counter(r["status"] for r in log)),
        "n_forms": len(log), "n_eligible": len(tasks), "n_unique": len(uniq), "n_groups": len(groups),
        "duplicates": dups,
        "groups": groups,
        "tasks": [t.to_json() for t in uniq],
        "eligibility_log": log,
    }
    body = json.dumps(out, indent=1, sort_keys=True)
    out["sha256_tasks"] = hashlib.sha256(json.dumps(out["tasks"], sort_keys=True).encode()).hexdigest()
    p = ROOT / args.out
    p.write_text(json.dumps(out, indent=1, sort_keys=True))
    print(json.dumps({k: out[k] for k in ("n_forms", "n_eligible", "n_unique", "n_groups", "eligibility_counts", "sha256_tasks")}))
    print(collections.Counter(split.values()))


if __name__ == "__main__":
    sys.exit(main())
