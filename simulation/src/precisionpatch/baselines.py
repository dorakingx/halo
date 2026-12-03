"""Candidate generators that share the verifier, cohort and selector: original, rule beam search, Herbie, LLM.

Every generator returns a list of candidate dicts {branch id: body text} plus a cost record. None of them sees
audit inputs.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field

from . import fp64
from . import numeric as N
from .expr import (Const, Expr, ParseError, branches, read_sexprs, sexpr_to_body, size, small_int, to_sexpr,
                   ConstBuilder)
from .rules import Box, canon, neighbours
from .task import Cohort, Task
from .verify import branch_box, original_bodies, score_points


@dataclass
class Cost:
    wall_s: float = 0.0
    cpu_s: float = 0.0
    gpu_s: float = 0.0
    evals: int = 0  # candidate evaluations / expansions
    tokens_in: int = 0
    tokens_out: int = 0
    notes: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------------------------------------
# rule beam search (no LLM, same rewrite space as the certifier)
# ---------------------------------------------------------------------------------------------------------
def rule_beam(task: Task, cohort: Cohort, beam: int = 8, depth: int = 4, k: int = 8,
              max_expansions: int = 4000) -> tuple[list[dict[str, str]], Cost]:
    """Best-first over sound rewrite chains, ranked by probe mean bits of the branch. Returns up to k
    distinct candidates (best first). Every returned body is derivable, so it should certify."""
    with N.precision(128):  # same working precision as the certifier's derive()
        return _rule_beam(task, cohort, beam, depth, k, max_expansions)


def _rule_beam(task, cohort, beam, depth, k, max_expansions):
    t0, c0 = time.perf_counter(), time.process_time()
    cost = Cost()
    orig = original_bodies(task)
    out: list[dict[str, str]] = []
    per_branch_best: dict[str, list[tuple[float, Expr]]] = {}
    for bid, body in orig.items():
        pts = [p for p in cohort.probe if p.branch == bid]
        if not pts:
            continue
        env = Box(branch_box(task, bid))

        def score(e: Expr) -> float:
            cost.evals += 1
            st, _ = score_points({**orig, bid: e}, task, pts)
            return st.mean_b + (64.0 if st.nonfinite > sum(1 for p in pts if not math.isfinite(p.orig)) else 0.0)

        seen = {canon(body, task.table)}
        frontier = [(score(body), body)]
        pool = list(frontier)
        expansions = 0
        for _ in range(depth):
            nxt = []
            for _, e in frontier:
                for _, ne in neighbours(e, task.table, env, skip={"comm"}):
                    key = canon(ne, task.table)
                    if key in seen:
                        continue
                    seen.add(key)
                    expansions += 1
                    nxt.append((score(ne), ne))
                    if expansions >= max_expansions:
                        break
                if expansions >= max_expansions:
                    break
            nxt.sort(key=lambda x: (x[0], size(x[1])))
            frontier = nxt[:beam]
            pool.extend(frontier)
            if expansions >= max_expansions:
                break
        pool.sort(key=lambda x: (x[0], size(x[1])))
        per_branch_best[bid] = [(s, e) for s, e in pool if e != body][:k]
    # combine: candidate i changes every branch to its i-th best rewrite (branches are independent)
    for i in range(k):
        cand = {}
        for bid, lst in per_branch_best.items():
            if i < len(lst):
                cand[bid] = to_sexpr(lst[i][1], task.table)
        if cand:
            out.append(cand)
    cost.wall_s = time.perf_counter() - t0
    cost.cpu_s = time.process_time() - c0
    return out, cost


# ---------------------------------------------------------------------------------------------------------
# Herbie (Docker image uwplse/herbie, pinned by digest in configs/)
# ---------------------------------------------------------------------------------------------------------
HERBIE_IMAGE = os.environ.get("PP_HERBIE_IMAGE", "uwplse/herbie:latest")
# native = `racket -l herbie` (Herbie 2.3 via raco on Racket 9.3); docker = the uwplse/herbie image (amd64 only:
# under emulation on Apple silicon it failed to start, see runs/ notes)
HERBIE_BACKEND = os.environ.get("PP_HERBIE_BACKEND", "native")


def _children_cpu() -> float:
    import resource
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def fpcore_for_branch(task: Task, bid: str, name: str) -> str:
    """Guard-fixed input: the branch body alone, with the branch box (task box tightened by its guards) as :pre.
    Constants are written as their source spelling so Herbie reads the same reals."""
    body = original_bodies(task)[bid]
    box = branch_box(task, bid)
    conds = []
    for v in task.vars:
        lo, hi = box[v]
        conds.append(f"(<= {_frac_lit(lo)} {v} {_frac_lit(hi)})")
    pre = conds[0] if len(conds) == 1 else "(and " + " ".join(conds) + ")"
    return (f'(FPCore ({" ".join(task.vars)}) :name "{name}" :precision binary64 :pre {pre}\n  '
            f'{to_sexpr(body, task.table, literal=True)})')


def fpcore_native(task: Task, name: str) -> str:
    box = task.domain
    conds = [f"(<= {_frac_lit(box[v][0])} {v} {_frac_lit(box[v][1])})" for v in task.vars]
    pre = conds[0] if len(conds) == 1 else "(and " + " ".join(conds) + ")"
    return (f'(FPCore ({" ".join(task.vars)}) :name "{name}" :precision binary64 :pre {pre}\n  '
            f'{to_sexpr(task.body, task.table, literal=True)})')


def _frac_lit(q) -> str:
    # exact decimal when the rational is dyadic/decimal-representable, else p/q
    if q.denominator == 1:
        return str(q.numerator)
    d = q.denominator
    while d % 2 == 0:
        d //= 2
    while d % 5 == 0:
        d //= 5
    if d == 1:
        from decimal import Decimal, getcontext
        getcontext().prec = 1200
        return format(Decimal(q.numerator) / Decimal(q.denominator), "f")
    return f"{q.numerator}/{q.denominator}"


def run_herbie(fpcores: list[str], timeout_s: float, seed: int, extra: list[str] | None = None,
               threads: int = 1) -> tuple[list[list | None], Cost, str]:
    """Run `herbie improve` on several FPCores in one container. Returns parsed output forms (or None), cost,
    and the raw output text."""
    cost = Cost()
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="pp-herbie-") as d:
        inp = os.path.join(d, "in.fpcore")
        with open(inp, "w") as f:
            f.write("\n\n".join(fpcores) + "\n")
        opts = ["--seed", str(seed), "--timeout", str(timeout_s), "--threads", str(threads)] + (extra or [])
        if HERBIE_BACKEND == "native":
            cmd = [shutil.which("racket") or "racket", "-l", "herbie", "improve"] + opts + [inp, os.path.join(d, "out.fpcore")]
        else:
            cmd = ["docker", "run", "--rm", "-v", f"{d}:/w", "--entrypoint", "racket", HERBIE_IMAGE,
                   "/src/herbie/main.rkt", "improve"] + opts + ["/w/in.fpcore", "/w/out.fpcore"]
        c0 = _children_cpu()
        proc = subprocess.run(cmd, capture_output=True, text=True)
        cost.cpu_s = _children_cpu() - c0
        cost.notes["cmd"] = " ".join(cmd[:4] + opts)
        cost.notes["returncode"] = proc.returncode
        cost.notes["stderr_tail"] = proc.stderr[-2000:]
        outp = os.path.join(d, "out.fpcore")
        text = open(outp).read() if os.path.exists(outp) else ""
    cost.wall_s = time.perf_counter() - t0
    forms = [f for f in read_sexprs(text) if isinstance(f, list) and f and f[0] == "FPCore"] if text else []
    return forms, cost, text


def herbie_form_to_candidate(form: list, task: Task, bid: str | None) -> tuple[dict[str, str] | None, str]:
    """Map a Herbie output FPCore to our candidate format. Returns (candidate or None, contract note).

    Contract checks: no new `if` inside a guard-fixed branch, and every literal must equal a table constant or a
    small integer exactly (otherwise 'outside_contract:new_literal'). Literal values are matched exactly."""
    body_sx = form[-1]
    vars_ = set(task.vars)
    lits: dict[str, str] = {}
    for c in task.table.consts:
        lits.setdefault(f"{c.exact.numerator}/{c.exact.denominator}", c.cid)
    from fractions import Fraction
    from decimal import Decimal, InvalidOperation

    def conv(s):
        if isinstance(s, list):
            if s and s[0] in ("let", "let*"):
                # inline lets
                env = {}
                for name, val in s[1]:
                    env[name] = conv(val)
                return _subst(conv(s[2]), env)
            return [s[0]] + [conv(x) for x in s[1:]]
        if s in vars_:
            return s
        try:
            q = Fraction(s) if "/" in s else Fraction(Decimal(s))
        except (InvalidOperation, ValueError, OverflowError, ZeroDivisionError):
            if s in ("INFINITY", "NAN", "PI", "E"):
                raise ParseError(f"named constant {s}")
            return s
        key = f"{q.numerator}/{q.denominator}"
        if key in lits:
            return lits[key]
        if q.denominator == 1 and abs(q.numerator) <= 16:
            return str(q.numerator)
        # a ratio of allowed integers is expressible inside the contract as (/ p q) (exact real value)
        if abs(q.numerator) <= 16 and 1 < q.denominator <= 16:
            return ["/", str(q.numerator), str(q.denominator)]
        raise ParseError(f"new literal {s}")

    try:
        sx = conv(body_sx)
    except ParseError as e:
        return None, f"outside_contract:new_literal ({e})"
    text = json.dumps(sx)
    if '"if"' in text:
        return None, "outside_contract:new_branch"
    try:
        from .expr import parse_candidate_body
        e = parse_candidate_body(_to_text(sx), task.vars, task.table)
    except ParseError as err:
        return None, f"outside_contract:{err}"
    return {bid or "b0": to_sexpr(e, task.table)}, "ok"


def _subst(sx, env):
    if isinstance(sx, list):
        return [_subst(x, env) for x in sx]
    return env.get(sx, sx)


def _to_text(sx) -> str:
    if isinstance(sx, list):
        return "(" + " ".join(_to_text(x) for x in sx) + ")"
    return sx


# ---------------------------------------------------------------------------------------------------------
# Out-of-contract scoring (reference series): Herbie output as-is, with its own literals, fma and regimes
# ---------------------------------------------------------------------------------------------------------
def reference_builder(task: Task) -> ConstBuilder:
    """A constant builder seeded with the task's table; share ONE builder across all branches of a task so new
    literals get distinct IDs."""
    cb = ConstBuilder()
    for c in task.table.consts:
        cb.rows.append(c)
        cb.by_text[(c.kind, c.text)] = c.cid
    return cb


def herbie_reference_body(form: list, task: Task, cb: ConstBuilder | None = None):
    """Parse a Herbie output FPCore into (body, constant table) for numeric scoring only. New literals become extra
    constants in `cb` (pass the same builder for every branch of a task). `if` regimes are kept when their guards
    compare a variable with a literal. Returns (None, None, reason) if it cannot be represented."""
    from .expr import sexpr_to_body, ParseError
    cb = cb or reference_builder(task)
    try:
        body = sexpr_to_body(form[-1], set(task.vars), cb, None, allow_if=True)
    except (ParseError, OverflowError, ValueError) as e:
        return None, None, f"unscorable:{e}"
    return body, cb.table(), "ok"


def score_general(body_by_branch: dict, table, task: Task, points) -> "ErrStats":
    """Score possibly branching bodies (each evaluated with its own binary64 guards) on cohort points."""
    from .evaluate import select_branch, eval_b64
    from .verify import ErrStats, FAIL_BITS
    bits, strata, nonfinite = [], [], 0
    for p in points:
        b = body_by_branch[p.branch]
        _, leaf = select_branch(b, p.env, table)
        y = eval_b64(leaf, p.env, table)
        if not math.isfinite(y):
            nonfinite += 1
        bits.append(fp64.bits_error(y, p.ref, FAIL_BITS))
        strata.append(p.stratum)
    return ErrStats.of(bits, strata, nonfinite)
