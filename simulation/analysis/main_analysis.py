"""PP-MAIN-01 pre-registered analysis (written and committed BEFORE any test result exists).

Primary: per test task t, SFT_t = mean effective-improvement indicator (k=8) over 3 training seeds x 3 sampling
seeds; Base_t = mean over 3 sampling seeds. Contrast = mean_t (SFT_t - Base_t) over all eligible test tasks (failures,
keeps and rejections count 0). Uncertainty: group bootstrap (resample the root-expression groups with replacement,
10,000 resamples, fixed seed), 95% percentile interval. Positive if the lower bound > 0; null if the interval
contains 0. Secondary (reported, not decisive): the same at k=1; SFT - few-shot Base; SFT - rule search;
SFT - in-contract Herbie; co-primary diagnostics (parse-valid, certified, numerically-checked improvement);
per-training-seed rates; per-group table.

Usage: python analysis/main_analysis.py runs/<main-run-id> runs/<baselines-run-id>
Writes analysis/main_result.json and analysis/main_result.md.
"""
import json
import pathlib
import random
import statistics
import sys
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
B_RESAMPLES = 10_000
BOOT_SEED = 20261203


def load_eval(run_dir: pathlib.Path, prefix: str):
    out = {}
    for f in sorted(run_dir.glob(f"{prefix}*.json")):
        d = json.loads(f.read_text())
        out[f.stem] = {r["task_id"]: r for r in d["tasks"]}
    return out


def per_task_rate(runs: dict, key: str) -> dict:
    acc = defaultdict(list)
    for rows in runs.values():
        for t, r in rows.items():
            acc[t].append(float(r[key]["effective"]))
    return {t: statistics.fmean(v) for t, v in acc.items()}


def diag(runs: dict, field: str) -> float:
    vals = [r[field] for rows in runs.values() for r in rows.values()]
    return statistics.fmean(float(v) for v in vals) if vals else float("nan")


def boot(diff: dict, group: dict) -> dict:
    groups = defaultdict(list)
    for t, d in diff.items():
        groups[group[t]].append(d)
    gids = sorted(groups)
    point = statistics.fmean(diff.values())
    rng = random.Random(BOOT_SEED)
    stats = []
    for _ in range(B_RESAMPLES):
        pick = [rng.choice(gids) for _ in gids]
        vals = [d for g in pick for d in groups[g]]
        stats.append(statistics.fmean(vals))
    stats.sort()
    lo, hi = stats[int(0.025 * B_RESAMPLES)], stats[int(0.975 * B_RESAMPLES) - 1]
    verdict = "positive" if lo > 0 else ("negative" if hi < 0 else "null (interval contains 0)")
    return {"point": point, "ci95": [lo, hi], "verdict": verdict, "n_tasks": len(diff), "n_groups": len(gids)}


def main():
    run_dir, bl_dir = ROOT / sys.argv[1], ROOT / sys.argv[2]
    pool = {t["task_id"]: t for t in json.loads((ROOT / "data/pool_v1_proposal.json").read_text())["tasks"]}
    base = load_eval(run_dir, "test-base-zero")
    fewshot = load_eval(run_dir, "test-base-fewshot")
    sft = load_eval(run_dir, "test-sft-")
    tasks = sorted(set().union(*[set(r) for r in base.values()]))
    group = {t: pool[t]["provenance"]["root_expression_id"] for t in tasks}
    bl = {r["task_id"]: r for r in json.loads((bl_dir / "summary.json").read_text()) if "methods" in r}

    res = {"n_runs": {"base": len(base), "fewshot": len(fewshot), "sft": len(sft)}, "contrasts": {}, "rates": {}, "diagnostics": {}}
    for k in ("k", "k1"):
        b, s, f = per_task_rate(base, k), per_task_rate(sft, k), per_task_rate(fewshot, k)
        res["rates"][k] = {"base": statistics.fmean(b.values()), "sft": statistics.fmean(s.values()),
                           "fewshot": statistics.fmean(f.values())}
        res["contrasts"][f"sft_minus_base_{k}"] = boot({t: s[t] - b[t] for t in tasks}, group)
        res["contrasts"][f"sft_minus_fewshot_{k}"] = boot({t: s[t] - f[t] for t in tasks}, group)
    for m in ("rules", "herbie"):
        if all(t in bl for t in tasks):
            r = {t: float(bl[t]["methods"][m]["select_k"]["effective"]) for t in tasks}
            res["rates"]["k"][m] = statistics.fmean(r.values())
            s = per_task_rate(sft, "k")
            res["contrasts"][f"sft_minus_{m}_k"] = boot({t: s[t] - r[t] for t in tasks}, group)
    for name, runs in (("base", base), ("fewshot", fewshot), ("sft", sft)):
        res["diagnostics"][name] = {f: diag(runs, f) for f in ("parse_valid_rate", "certified_rate", "numcheck_improved")}
    res["per_training_seed"] = {}
    for tseed in ("t0", "t1", "t2"):
        sub = {k: v for k, v in sft.items() if f"-{tseed}-" in k}
        if sub:
            res["per_training_seed"][tseed] = statistics.fmean(per_task_rate(sub, "k").values())
    s_k = per_task_rate(sft, "k")
    b_k = per_task_rate(base, "k")
    res["per_task"] = [{"task_id": t, "group": group[t], "body": pool[t]["body"], "base": b_k[t], "sft": s_k[t],
                        "rules": float(bl[t]["methods"]["rules"]["select_k"]["effective"]) if t in bl else None,
                        "herbie": float(bl[t]["methods"]["herbie"]["select_k"]["effective"]) if t in bl else None}
                       for t in tasks]
    (ROOT / "analysis/main_result.json").write_text(json.dumps(res, indent=1))
    c = res["contrasts"]
    lines = ["# PP-MAIN-01 result (pre-registered analysis; generated by analysis/main_analysis.py)", "",
             f"Test tasks: {len(tasks)} in {len(set(group.values()))} groups. Runs: Base {len(base)}, few-shot Base "
             f"{len(fewshot)}, SFT {len(sft)} (training x sampling seeds). Bootstrap: {B_RESAMPLES} group resamples, seed {BOOT_SEED}.", "",
             "| contrast | point | 95% CI | verdict |", "|---|---|---|---|"]
    for name, v in c.items():
        lines.append(f"| {name} | {v['point']:+.3f} | [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}] | {v['verdict']} |")
    lines += ["", "| method | effective rate k=8 | k=1 |", "|---|---|---|"]
    for m in ("base", "fewshot", "sft", "rules", "herbie"):
        lines.append(f"| {m} | {res['rates']['k'].get(m, float('nan')):.3f} | {res['rates']['k1'].get(m, float('nan')) if m in res['rates']['k1'] else '—'} |")
    lines += ["", "| diagnostics | parse-valid | certified | numerically improved |", "|---|---|---|---|"]
    for m, d in res["diagnostics"].items():
        lines.append(f"| {m} | {d['parse_valid_rate']:.3f} | {d['certified_rate']:.3f} | {d['numcheck_improved']:.3f} |")
    lines += ["", f"Per training seed (SFT, k=8): {res['per_training_seed']}", "",
              "| task | group | body | base | sft | rules | herbie |", "|---|---|---|---|---|---|---|"]
    for r in res["per_task"]:
        lines.append(f"| {r['task_id']} | {r['group']} | `{r['body'][:44]}` | {r['base']:.2f} | {r['sft']:.2f} | {r['rules']} | {r['herbie']} |")
    (ROOT / "analysis/main_result.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:20]))


if __name__ == "__main__":
    main()
