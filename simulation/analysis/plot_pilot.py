"""Pilot figure from stored summaries: effective-improvement rate and the co-primary diagnostics on the dev split.
Usage: python analysis/plot_pilot.py runs/pilot-sft-004 runs/dev-baselines-001 figures/pilot_dev_rates.png"""
import json, pathlib, statistics, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
llm, bl, out = ROOT / sys.argv[1], ROOT / sys.argv[2], ROOT / sys.argv[3]
def agg(prefix):
    ss = [json.loads(f.read_text()) for f in sorted(llm.glob(f"{prefix}*.json")) if not f.name.endswith("records.jsonl")]
    return {k: [s[k] for s in ss] for k in ("effective_rate_k", "parse_valid_rate", "certified_rate", "numcheck_improved_rate")}
rows = {"Base": agg("base-zero"), "Base few-shot": agg("base-fewshot"), "SFT (seed 0)": agg("sft-zero")}
b = [r for r in json.loads((bl / "summary.json").read_text()) if "methods" in r]
n = len(b)
for m, lab in (("rules", "Rule search"), ("herbie", "Herbie (in contract)")):
    rows[lab] = {"effective_rate_k": [sum(int(r["methods"][m]["select_k"]["effective"]) for r in b) / n]}
metrics = [("effective_rate_k", "effective improvement (k=8)"), ("parse_valid_rate", "parse-valid"),
           ("certified_rate", "certified"), ("numcheck_improved_rate", "improved, numerically checked")]
colors = ["#1b6ca8", "#8f8f8f", "#d1495b", "#2a9d8f"]
fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=150)
names = list(rows)
w = 0.2
for j, (key, label) in enumerate(metrics):
    xs, ys, es = [], [], []
    for i, nm in enumerate(names):
        v = rows[nm].get(key)
        if not v:
            continue
        xs.append(i + (j - 1.5) * w); ys.append(statistics.fmean(v)); es.append((max(v) - min(v)) / 2 if len(v) > 1 else 0)
    ax.bar(xs, ys, width=w, color=colors[j], label=label, yerr=es, capsize=2, edgecolor="white", linewidth=0.5)
ax.set_xticks(range(len(names)), names, fontsize=8)
ax.set_ylim(0, 1)
ax.set_ylabel("rate over 10 dev tasks")
ax.set_title("Pilot on the dev split (n=10 tasks, 10 groups); LLM bars: mean of 3 sampling seeds, whiskers = range", fontsize=8)
ax.legend(fontsize=7, frameon=False, ncol=2, loc="upper left")
fig.tight_layout()
fig.savefig(out)
print("wrote", out)
