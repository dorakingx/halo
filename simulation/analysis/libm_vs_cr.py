"""Counts how often this platform's libm differs from correctly rounded log/exp/log1p/expm1 on random inputs.
Output: analysis/libm_vs_cr.json (inputs are reproducible from the seeds). Usage: python analysis/libm_vs_cr.py"""
import json, math, pathlib, platform, random
from precisionpatch import fp64
from precisionpatch.evaluate import eval_b64
from precisionpatch.expr import ConstTable, Op, Var

T = ConstTable(())
N = 3000
spec = {"exp": (math.exp, lambda r: r.uniform(-745, 709)), "expm1": (math.expm1, lambda r: r.uniform(-50, 709)),
        "log": (math.log, lambda r: math.exp(r.uniform(-690, 690))), "log1p": (math.log1p, lambda r: r.uniform(-0.99, 1e10))}
out = {"platform": platform.platform(), "machine": platform.machine(), "n": N, "results": {}}
for op, (f, draw) in spec.items():
    r = random.Random(f"libm-{op}")
    diff, maxulp = 0, 0
    for _ in range(N):
        x = draw(r)
        cr = eval_b64(Op(op, (Var("x"),)), {"x": x}, T)
        d = fp64.ulp_distance(cr, f(x))
        diff += d > 0
        maxulp = max(maxulp, d)
    out["results"][op] = {"mismatches": diff, "max_ulp": maxulp}
p = pathlib.Path(__file__).with_name("libm_vs_cr.json")
p.write_text(json.dumps(out, indent=1))
print(json.dumps(out))
