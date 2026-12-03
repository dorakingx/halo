"""Main-result figure from analysis/main_result.json (written by main_analysis.py): effective-improvement rate on
the test split per method, and the paired contrasts with their 95% group-bootstrap intervals.
Usage: python analysis/plot_main.py figures/main_test.png"""
import json, pathlib, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
res = json.loads((ROOT / "analysis/main_result.json").read_text())
n = len(res["per_task"])
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 3.8), dpi=150, gridspec_kw={"width_ratios": [1.1, 1]})
labels = ["Base", "few-shot Base", "SFT", "Rule search", "Herbie (contract)"]
keys = ["base", "fewshot", "sft", "rules", "herbie"]
vals = [res["rates"]["k"].get(k, float("nan")) for k in keys]
cols = ["#8f8f8f", "#b9b9b9", "#d1495b", "#1b6ca8", "#2a9d8f"]
a1.bar(range(len(keys)), vals, color=cols)
for i, v in enumerate(vals):
    a1.text(i, v + 0.005, f"{v:.3f}", ha="center", fontsize=7)
a1.set_xticks(range(len(keys)), labels, fontsize=7, rotation=15)
a1.set_ylabel(f"effective-improvement rate (k=8), {n} test tasks")
a1.set_title("Rate per method (LLM rows: mean over seeds)", fontsize=8)
cs = [(k, v) for k, v in res["contrasts"].items() if k.endswith("_k")]
ys = range(len(cs))
for y, (k, v) in zip(ys, cs):
    lo, hi = v["ci95"]
    a2.plot([lo, hi], [y, y], color="#333333", lw=1.5)
    a2.plot([v["point"]], [y], "o", color="#d1495b")
a2.axvline(0, color="#999999", lw=0.8, ls="--")
a2.set_yticks(list(ys), [k.replace("_k", "").replace("_minus_", " − ") for k, _ in cs], fontsize=7)
a2.set_xlabel("difference in rate (95% group-bootstrap CI)")
a2.set_title(f"Paired contrasts over {res['contrasts']['sft_minus_base_k']['n_groups']} groups", fontsize=8)
fig.tight_layout()
fig.savefig(ROOT / sys.argv[1])
print("wrote", sys.argv[1])
