"""Synthetic training tasks: parameterised numerically unstable kernels, optionally wrapped and combined under a
fixed guard. Every task records its generator family, parameters and seed. Teacher answers are NOT written here:
they come from the verifier-certified output of the rule search / Herbie (scripts/build_teacher.py).
"""
from __future__ import annotations

import hashlib
from decimal import Decimal
import random
from fractions import Fraction

from .expr import ConstBuilder, read_sexprs, sexpr_to_body
from .task import Task

# Each kernel: (family id, FPCore body template over {v} and constants {a},{b}, domain builder). Kernels with a
# cancellation have headroom; 'stable' kernels teach the model to keep a program unchanged.
KERNELS = [
    ("sqrt-diff", "(- (sqrt (+ {v} {a})) (sqrt {v}))", lambda r, a: (0, 10 ** r.randint(3, 15))),
    ("sqrt-shift", "(- (sqrt (+ (* {v} {v}) {a2})) {a})", lambda r, a: (0, a * Fraction(1, 10 ** r.randint(2, 6)))),
    ("sqrt-sym", "(- (sqrt (+ {a} {v})) (sqrt (- {a} {v})))", lambda r, a: (-a, a)),
    ("expm1", "(- (exp {v}) 1)", lambda r, a: (-Fraction(1, 2 ** r.randint(0, 6)), Fraction(1, 2 ** r.randint(0, 6)))),
    ("expm1-neg", "(- 1 (exp {v}))", lambda r, a: (-Fraction(1, 2 ** r.randint(0, 6)), Fraction(1, 2 ** r.randint(0, 6)))),
    ("log1p", "(log (+ 1 {v}))", lambda r, a: (-Fraction(1, 2), Fraction(1, 2 ** r.randint(0, 6)))),
    ("log-ratio", "(- (log (+ {v} {a})) (log {v}))", lambda r, a: (1, 10 ** r.randint(3, 12))),
    ("inv-diff", "(- (/ 1 {v}) (/ 1 (+ {v} {a})))", lambda r, a: (1, 10 ** r.randint(3, 12))),
    ("exp-ratio", "(/ (exp {v}) (- (exp {v}) 1))", lambda r, a: (Fraction(1, 10 ** 6), Fraction(1, 2 ** r.randint(0, 4)))),
    ("square-diff", "(- (* (+ {a} {v}) (+ {a} {v})) (* {a} {a}))", lambda r, a: (-Fraction(1, 10 ** r.randint(2, 6)), Fraction(1, 10 ** r.randint(2, 6)))),
    ("shift-cancel", "(- (+ {a} {v}) {a})", lambda r, a: (-1, 1)),
    ("stable-lin", "(+ (* {a} {v}) {b})", lambda r, a: (-100, 100)),
    ("stable-ratio", "(/ {v} (+ {a} (fabs {v})))", lambda r, a: (-100, 100)),
    ("stable-exp", "(* {a} (exp {v}))", lambda r, a: (-20, 20)),
]
WRAPPERS = ["(* {w} {k})", "(+ {k} {w})", "(/ {k} {w})"]
CONSTS = ["1", "2", "3", "4", "0.5", "10", "1.5", "7", "0.25", "100"]
VARNAMES = ["x", "t", "u", "z", "s", "p"]
WRAPVARS = ["y", "w", "q"]


def _lit(q: Fraction) -> str:
    if q.denominator == 1:
        return str(q.numerator)
    return f"{q.numerator}/{q.denominator}"


def _kernel(r: random.Random, v: str, kid: int | None = None):
    fam, tmpl, dom = KERNELS[kid if kid is not None else r.randrange(len(KERNELS))]
    a_txt = r.choice(CONSTS)
    a = Fraction(a_txt) if "/" in a_txt else Fraction(Decimal(a_txt))
    b_txt = r.choice(CONSTS)
    lo, hi = dom(r, a)
    body = tmpl.format(v=v, a=a_txt, b=b_txt, a2=_lit(a * a))
    return fam, body, (Fraction(lo), Fraction(hi))


def generate_task(seed: int, family_hint: int | None = None) -> Task:
    """One synthetic task from an integer seed. Families: single kernel, wrapped kernel (2 variables), or two
    kernels under a fixed guard `(if (< v c) k1 k2)`."""
    r = random.Random(f"pp-gen-v1:{seed}")
    v = r.choice(VARNAMES)
    shape = r.choices(["single", "wrapped", "guarded"], weights=[0.45, 0.3, 0.25])[0]
    fam1, k1, (lo, hi) = _kernel(r, v, family_hint)
    vars_ = [v]
    dom = {v: (lo, hi)}
    if shape == "single":
        body, fam = k1, f"gen/{fam1}"
    elif shape == "wrapped":
        w = r.choice(WRAPVARS)
        vars_.append(w)
        dom[w] = (Fraction(1, 100), Fraction(100))
        body = r.choice(WRAPPERS).format(k=k1, w=w)
        fam = f"gen/wrapped/{fam1}"
    else:
        fam2, k2, (lo2, hi2) = _kernel(r, v)
        cut = (lo + hi) / 2 if lo2 > hi or hi2 < lo else max(lo, lo2) + (min(hi, hi2) - max(lo, lo2)) / 2
        nlo, nhi = min(lo, lo2), max(hi, hi2)
        dom = {v: (nlo, nhi)}
        c = _lit(Fraction(cut).limit_denominator(1000))
        body = f"(if (< {v} {c}) {k1} {k2})"
        fam = f"gen/guarded/{fam1}+{fam2}"
    cb = ConstBuilder()
    e = sexpr_to_body(read_sexprs(body)[0], set(vars_), cb)
    tid = "gen-" + hashlib.sha256(f"{seed}:{body}:{dom}".encode()).hexdigest()[:10]
    prov = {"source": "generated", "generator": "precisionpatch.generate v1", "seed": seed, "shape": shape,
            "generator_family_id": fam, "source_problem_id": f"generated:{fam}", "root_expression_id": f"gen:{fam}",
            "transformation_parent_ids": [], "split_proposal": "train"}
    return Task(tid, vars_, cb.table(), e, dom, prov, f"generated {fam} #{seed}")
