"""Tasks: provenance, input domain, the original program, and the frozen probe/audit cohorts.

A task's cohort (which inputs are scored) is computed from the ORIGINAL program only, before any candidate
exists, and is shared by every method.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

from . import fp64
from .evaluate import eval_b64, reference, select_branch
from .expr import (Body, ConstBuilder, ConstTable, If, ParseError, branches, check_limits, read_sexprs,
                   sexpr_to_body, to_sexpr, variables, Expr)

STRATA = ("regular", "boundary", "near_zero", "extreme")
DEFAULT_ALLOC = {"regular": 0.625, "boundary": 0.125, "near_zero": 0.125, "extreme": 0.125}
WINDOW = 1 << 22  # ordinals around a boundary / extreme used by the special strata


@dataclass
class Task:
    task_id: str
    vars: list[str]
    table: ConstTable
    body: Body
    domain: dict[str, tuple[Fraction, Fraction]]  # closed real box per variable
    provenance: dict[str, Any]
    name: str = ""
    notes: list[str] = field(default_factory=list)

    # --- serialisation -------------------------------------------------------------------------------
    def to_json(self) -> dict:
        return {
            "task_id": self.task_id,
            "name": self.name,
            "vars": self.vars,
            "consts": self.table.to_json(),
            "body": to_sexpr(self.body, self.table),
            "domain": {v: [str(lo), str(hi)] for v, (lo, hi) in self.domain.items()},
            "provenance": self.provenance,
            "notes": self.notes,
        }

    @staticmethod
    def from_json(d: dict) -> "Task":
        table = ConstTable.from_json(d["consts"])
        sx = read_sexprs(d["body"])[0]
        body = sexpr_to_body(sx, set(d["vars"]), None, None, allow_if=True, table=table)
        dom = {v: (Fraction(lo), Fraction(hi)) for v, (lo, hi) in d["domain"].items()}
        return Task(d["task_id"], d["vars"], table, body, dom, d["provenance"], d.get("name", ""), d.get("notes", []))

    def spec_hash(self) -> str:
        """Hash of the semantic specification (body, constants, domain). Keys the reference cache."""
        j = json.dumps({k: v for k, v in self.to_json().items() if k in ("vars", "consts", "body", "domain")},
                       sort_keys=True)
        return hashlib.sha256(j.encode()).hexdigest()[:16]

    def branch_list(self):
        return branches(self.body)


# -------------------------------------------------------------------------------------------------------------
# Sampling over binary64 ordinals
# -------------------------------------------------------------------------------------------------------------
def float_range(lo: Fraction, hi: Fraction) -> tuple[int, int]:
    """Ordinal range of binary64 values x with lo <= x <= hi (exact comparison)."""
    a = fp64.round_fraction(lo)
    if math.isinf(a) or fp64.exact(a) < lo:
        a = fp64.next_up(a) if not math.isinf(a) else fp64.MAX_FINITE
    b = fp64.round_fraction(hi)
    if math.isinf(b) or fp64.exact(b) > hi:
        b = fp64.next_down(b) if not math.isinf(b) else -fp64.MAX_FINITE
    a = max(a, -fp64.MAX_FINITE)
    b = min(b, fp64.MAX_FINITE)
    return fp64.ordinal(a), fp64.ordinal(b)


def _guard_consts(task: Task) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {v: [] for v in task.vars}

    def walk(n):
        if isinstance(n, If):
            out[n.guard.var].append(task.table.get(n.guard.cid).b64)
            walk(n.then)
            walk(n.els)

    walk(task.body)
    return out


def sample_var(rng: random.Random, stratum: str, olo: int, ohi: int, anchors: list[float]) -> int:
    if stratum == "regular" or olo == ohi:
        return rng.randint(olo, ohi)
    if stratum == "boundary":
        pts = [fp64.ordinal(a) for a in anchors if olo <= fp64.ordinal(a) <= ohi] + [olo, ohi]
        c = rng.choice(pts)
        # offsets concentrated at the boundary: |offset| < 2^k with k uniform in 0..20 (k=0 -> exactly the anchor)
        k = rng.randint(0, 20)
        off = rng.randint(-(1 << k) + 1, (1 << k) - 1) if k else 0
        return min(ohi, max(olo, c + off))
    if stratum == "near_zero":
        if olo <= 0 <= ohi:
            return rng.randint(max(olo, -WINDOW), min(ohi, WINDOW))
        c = olo if olo > 0 else ohi  # endpoint closest to zero
        return min(ohi, max(olo, c + (rng.randint(0, WINDOW) if olo > 0 else -rng.randint(0, WINDOW))))
    if stratum == "extreme":
        c = olo if abs(olo) >= abs(ohi) else ohi
        return min(ohi, max(olo, c + (rng.randint(0, WINDOW) if c == olo else -rng.randint(0, WINDOW))))
    raise ValueError(stratum)


@dataclass
class Point:
    env: dict[str, float]
    stratum: str
    branch: str
    ref: float
    ref_status: str
    orig: float

    def key(self) -> tuple:
        return tuple(fp64.to_hex(self.env[v]) for v in sorted(self.env))

    def to_json(self) -> dict:
        return {"x": {k: fp64.to_hex(v) for k, v in self.env.items()}, "stratum": self.stratum,
                "branch": self.branch, "ref": fp64.to_hex(self.ref), "ref_status": self.ref_status,
                "orig": fp64.to_hex(self.orig)}

    @staticmethod
    def from_json(d: dict) -> "Point":
        return Point({k: fp64.from_hex(v) for k, v in d["x"].items()}, d["stratum"], d["branch"],
                     fp64.from_hex(d["ref"]), d["ref_status"], fp64.from_hex(d["orig"]))


@dataclass
class Cohort:
    """Scored inputs of one task, split into probe (selection) and audit (evaluation)."""
    task_id: str
    spec_hash: str
    probe: list[Point]
    audit: list[Point]
    secondary: list[Point]  # precision_stable reference points: reported separately, never in the main metric
    exclusions: dict[str, int]
    attempts: int
    seed: int

    def to_json(self) -> dict:
        return {"task_id": self.task_id, "spec_hash": self.spec_hash, "seed": self.seed, "attempts": self.attempts,
                "exclusions": self.exclusions, "probe": [p.to_json() for p in self.probe],
                "audit": [p.to_json() for p in self.audit], "secondary": [p.to_json() for p in self.secondary]}

    @staticmethod
    def from_json(d: dict) -> "Cohort":
        return Cohort(d["task_id"], d["spec_hash"], [Point.from_json(p) for p in d["probe"]],
                      [Point.from_json(p) for p in d["audit"]], [Point.from_json(p) for p in d["secondary"]],
                      d["exclusions"], d["attempts"], d["seed"])


def build_cohort(task: Task, n_probe: int, n_audit: int, seed: int, alloc: dict[str, float] | None = None,
                 max_attempt_factor: int = 20) -> Cohort:
    """Sample probe and audit inputs from the original program's mathematical domain.

    Main cohort = inputs in the box where the original real function is defined, the correctly rounded reference
    is certified and finite, and the original binary64 output is finite. Exclusions are counted by reason.
    """
    alloc = alloc or DEFAULT_ALLOC
    ranges = {v: float_range(*task.domain[v]) for v in task.vars}
    anchors = _guard_consts(task)
    excl = {"undefined": 0, "overflow_ref": 0, "unresolved_ref": 0, "orig_nonfinite": 0, "duplicate": 0}
    seen: set[tuple] = set()
    secondary: list[Point] = []
    attempts = 0

    def draw(n: int, rng: random.Random) -> list[Point]:
        nonlocal attempts
        want = {s: int(round(alloc[s] * n)) for s in STRATA}
        want["regular"] += n - sum(want.values())
        out: list[Point] = []
        # special strata first; any shortfall is moved to 'regular' (drawn last) and recorded
        for s in ("boundary", "near_zero", "extreme", "regular"):
            got = 0
            tries = 0
            while got < want[s] and tries < max_attempt_factor * max(1, want[s]):
                tries += 1
                attempts += 1
                special = rng.choice(task.vars)
                env = {}
                for v in task.vars:
                    olo, ohi = ranges[v]
                    k = sample_var(rng, s if v == special else "regular", olo, ohi, anchors[v])
                    env[v] = fp64.from_ordinal(k)
                bid, bbody = select_branch(task.body, env, task.table)
                pt_key = tuple(fp64.to_hex(env[v]) for v in sorted(env))
                if pt_key in seen:
                    excl["duplicate"] += 1
                    continue
                seen.add(pt_key)
                ref = reference(bbody, env, task.table)
                if ref.status == "undefined":
                    excl["undefined"] += 1
                    continue
                if ref.status == "overflow":
                    excl["overflow_ref"] += 1
                    continue
                orig = eval_b64(bbody, env, task.table)
                if ref.status == "precision_stable":
                    if math.isfinite(orig):
                        secondary.append(Point(env, s, bid, ref.value, ref.status, orig))
                    excl["unresolved_ref"] += 1
                    continue
                if ref.status != "certified_rounding":
                    excl["unresolved_ref"] += 1
                    continue
                if not math.isfinite(orig):
                    excl["orig_nonfinite"] += 1
                    continue
                out.append(Point(env, s, bid, ref.value, ref.status, orig))
                got += 1
            # a stratum that cannot be filled is topped up from 'regular' and recorded
            if got < want[s]:
                key = f"short_{s}"
                excl[key] = excl.get(key, 0) + want[s] - got
                if s != "regular":
                    want["regular"] += want[s] - got
        return out

    probe = draw(n_probe, random.Random(f"{task.task_id}:{seed}:probe"))
    audit = draw(n_audit, random.Random(f"{task.task_id}:{seed}:audit"))
    return Cohort(task.task_id, task.spec_hash(), probe, audit, secondary, excl, attempts, seed)


# -------------------------------------------------------------------------------------------------------------
# FPBench loading
# -------------------------------------------------------------------------------------------------------------
UNSUPPORTED_REASONS = (
    "array_or_annotated_args", "non_box_precondition", "unsupported_operator", "bad_guard", "too_many_vars",
    "not_binary64", "limits", "named_constant", "parse_error", "loop_or_tensor")


def _num(tok) -> Fraction | None:
    from decimal import Decimal, InvalidOperation
    if isinstance(tok, list) and len(tok) == 2 and tok[0] == "-":
        v = _num(tok[1])
        return -v if v is not None else None
    if isinstance(tok, str):
        try:
            if "/" in tok:
                return Fraction(tok)
            return Fraction(Decimal(tok))
        except (InvalidOperation, ValueError, ZeroDivisionError):
            return None
    return None


def parse_pre(pre, vars_: list[str]) -> dict[str, tuple[Fraction, Fraction]] | None:
    """Box from a conjunction of variable-vs-number comparisons; None if the precondition is not a box."""
    lo = {v: -fp64.exact(fp64.MAX_FINITE) for v in vars_}
    hi = {v: fp64.exact(fp64.MAX_FINITE) for v in vars_}

    def apply(op, a, b) -> bool:
        # a op b with one side a variable and the other a number
        if isinstance(a, str) and a in vars_:
            n = _num(b)
            if n is None:
                return False
            if op in ("<", "<="):
                hi[a] = min(hi[a], n)
            elif op in (">", ">="):
                lo[a] = max(lo[a], n)
            elif op == "==":
                lo[a] = max(lo[a], n); hi[a] = min(hi[a], n)
            else:
                return False
            return True
        if isinstance(b, str) and b in vars_:
            flip = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "==": "=="}.get(op)
            return flip is not None and apply(flip, b, a)
        return False

    def walk(p) -> bool:
        if p in ("TRUE",):
            return True
        if not isinstance(p, list) or not p:
            return False
        if p[0] == "and":
            return all(walk(q) for q in p[1:])
        if p[0] in ("<", "<=", ">", ">=", "==") and len(p) >= 3:
            return all(apply(p[0], p[i], p[i + 1]) for i in range(1, len(p) - 1))
        return False

    if pre is None:
        return {v: (lo[v], hi[v]) for v in vars_}
    if not walk(pre):
        return None
    return {v: (lo[v], hi[v]) for v in vars_}


def fpcore_to_task(form: list, source_file: str, index: int, fpbench_commit: str, max_vars: int = 2):
    """Convert one FPCore form to a Task, or return (None, reason)."""
    i = 1
    ident = None
    if isinstance(form[i], str):
        ident = form[i]
        i += 1
    args = form[i]
    i += 1
    props = {}
    while i < len(form) - 1:
        if isinstance(form[i], str) and form[i].startswith(":"):
            props[form[i]] = form[i + 1]
            i += 2
        else:
            break
    body_sx = form[-1]
    name = props.get(":name", ident or f"{source_file}#{index}")
    if isinstance(name, str):
        name = name.strip('"')
    if not all(isinstance(a, str) for a in args):
        return None, "array_or_annotated_args", name
    if len(args) == 0 or len(args) > max_vars:
        return None, "too_many_vars", name
    prec = props.get(":precision", "binary64")
    if prec not in ("binary64",):
        return None, "not_binary64", name
    text = json.dumps(body_sx)
    if any(t in text for t in ('"while', '"for', '"tensor', '"array', '"dim', '"ref', '"digits', '"!"', '"cast')):
        return None, "loop_or_tensor", name
    if any(t in text for t in ('"PI"', '"E"', '"INFINITY"', '"NAN"', '"LN2"', '"M_PI"')):
        return None, "named_constant", name
    dom = parse_pre(props.get(":pre"), list(args))
    if dom is None:
        return None, "non_box_precondition", name
    cb = ConstBuilder()
    try:
        body = sexpr_to_body(body_sx, set(args), cb)
    except ParseError as e:
        msg = str(e)
        if "operator" in msg:
            return None, "unsupported_operator", name
        if "guard" in msg or "if" in msg:
            return None, "bad_guard", name
        return None, "parse_error", name
    try:
        check_limits(body)
    except ParseError:
        return None, "limits", name
    used = sorted(variables(body))
    tid = "fpb-" + hashlib.sha256(f"{source_file}:{index}:{name}".encode()).hexdigest()[:10]
    prov = {
        "source": "FPBench", "fpbench_commit": fpbench_commit, "file": source_file, "index": index,
        "fpcore_name": name, "cite": json.dumps(props.get(":cite")) if ":cite" in props else None,
        "source_problem_id": f"fpbench:{source_file}:{name}",
        "generator_family_id": None, "root_expression_id": None, "transformation_parent_ids": [],
    }
    t = Task(tid, list(args), cb.table(), body, dom, prov, name)
    if used != sorted(args):
        t.notes.append(f"unused variables: {sorted(set(args) - set(used))}")
    return t, "ok", name


def load_fpbench(bench_dir: str, fpbench_commit: str) -> tuple[list[Task], list[dict]]:
    import pathlib
    tasks: list[Task] = []
    log: list[dict] = []
    for f in sorted(pathlib.Path(bench_dir).glob("*.fpcore")):
        forms = read_sexprs(f.read_text())
        for i, form in enumerate(forms):
            if not (isinstance(form, list) and form and form[0] == "FPCore"):
                continue
            try:
                t, reason, name = fpcore_to_task(form, f.name, i, fpbench_commit)
            except Exception as e:  # malformed input is recorded, never silently dropped
                t, reason, name = None, "parse_error", f"{f.name}#{i}"
            log.append({"file": f.name, "index": i, "name": name, "status": reason})
            if t is not None:
                tasks.append(t)
    return tasks, log
