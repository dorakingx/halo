"""Independent candidate verifier, metrics and the common selector.

A candidate is a mapping {branch id -> new body text} for one task. The verifier never executes model text: it
parses it with the restricted grammar, and everything else works on the AST.

Stages (kept separate in the record):
  1. syntax/protection: grammar, limits, variables, constant references; guards / branch IDs / constant table are
     not part of the candidate and cannot change.
  2. real semantics and domain: `certified` if a sound rule chain derives the candidate from the original branch
     body on the branch's input box; `rejected` if exact (arb) evaluation proves a different real value or an
     undefined value at a cohort input where the original is defined; `numerically_checked` if exact evaluation
     agrees at every probe input but no derivation was found; `unresolved` if neither could be decided.
  3. numbers: binary64 error against the certified reference on probe (selection) or audit (evaluation) inputs.
"""
from __future__ import annotations

import math
import statistics
import time
from dataclasses import asdict, dataclass, field
from fractions import Fraction

from . import VERIFIER_VERSION, fp64
from .evaluate import eval_b64, real_values_disagree, reference, select_branch
from .expr import Expr, ParseError, branches, parse_candidate_body, size, to_sexpr, variables, const_ids
from .rules import Box, derive
from .task import Cohort, Point, Task

FAIL_BITS = 64.0


# ---------------------------------------------------------------------------------------------------------
# metrics
# ---------------------------------------------------------------------------------------------------------
def percentile(xs: list[float], q: float) -> float:
    """Nearest-rank percentile (q in [0, 100]); deterministic, no interpolation."""
    if not xs:
        return math.nan
    s = sorted(xs)
    k = max(1, math.ceil(q / 100 * len(s)))
    return s[k - 1]


@dataclass
class ErrStats:
    n: int
    mean_b: float
    p95_b: float
    max_b: float
    nonfinite: int  # candidate outputs that are NaN/inf where the reference is finite
    by_stratum: dict[str, float]

    @staticmethod
    def of(bits: list[float], strata: list[str], nonfinite: int) -> "ErrStats":
        by: dict[str, list[float]] = {}
        for b, s in zip(bits, strata):
            by.setdefault(s, []).append(b)
        return ErrStats(len(bits), statistics.fmean(bits) if bits else math.nan, percentile(bits, 95),
                        max(bits) if bits else math.nan, nonfinite,
                        {s: statistics.fmean(v) for s, v in sorted(by.items())})


def score_points(bodies: dict[str, Expr], task: Task, points: list[Point]) -> tuple[ErrStats, list[float]]:
    bits, strata = [], []
    nonfinite = 0
    for p in points:
        y = eval_b64(bodies[p.branch], p.env, task.table)
        if not math.isfinite(y):
            nonfinite += 1
        bits.append(fp64.bits_error(y, p.ref, FAIL_BITS))
        strata.append(p.stratum)
    return ErrStats.of(bits, strata, nonfinite), bits


def original_bodies(task: Task) -> dict[str, Expr]:
    return {bid: body for bid, _, body in branches(task.body)}


def improvement_threshold(orig_mean: float) -> float:
    return max(0.1, 0.1 * orig_mean)


def is_effective(orig: ErrStats, cand: ErrStats) -> bool:
    """Spec v0.1 rule (on audit): mean drops by >= max(0.1 bit, 10% of original mean), p95 not worse,
    no new non-finite outputs."""
    return (cand.nonfinite <= orig.nonfinite and cand.mean_b <= orig.mean_b - improvement_threshold(orig.mean_b)
            and cand.p95_b <= orig.p95_b + 1e-12)


# ---------------------------------------------------------------------------------------------------------
# verification record
# ---------------------------------------------------------------------------------------------------------
@dataclass
class CandidateRecord:
    task_id: str
    method: str
    candidate_index: int
    raw: dict  # {branch id: text} as proposed ("keep" -> {})
    parse_valid: bool = False
    parse_error: str = ""
    protected_ok: bool = False
    changed_branches: list[str] = field(default_factory=list)
    domain_valid: bool | None = None
    semantic_status: str = "unresolved"  # certified | numerically_checked | unresolved | rejected | unchanged | not_parsed
    semantic_reason: str = ""
    derivation: dict = field(default_factory=dict)  # branch -> [rule@path, ...]
    verifier_version: str = VERIFIER_VERSION
    probe: dict | None = None
    numerically_improved_probe: bool | None = None
    new_nonfinite_count: int | None = None
    nodes: int | None = None
    verify_seconds: float = 0.0
    selected_for_deployment: bool = False

    def to_json(self) -> dict:
        return asdict(self)


def verify_candidate(task: Task, cohort: Cohort, raw: dict[str, str], method: str, index: int,
                     orig_probe: ErrStats | None = None) -> tuple[CandidateRecord, dict[str, Expr] | None]:
    t0 = time.perf_counter()
    rec = CandidateRecord(task.task_id, method, index, dict(raw))
    orig = original_bodies(task)
    # ---- stage 1: syntax and protection
    if not raw:
        rec.parse_valid = True
        rec.protected_ok = True
        rec.semantic_status = "unchanged"
        rec.domain_valid = True
        rec.verify_seconds = time.perf_counter() - t0
        return rec, dict(orig)
    bodies = dict(orig)
    try:
        for bid, text in raw.items():
            if bid not in orig:
                raise ParseError(f"unknown branch id {bid!r}")
            e = parse_candidate_body(text, task.vars, task.table)
            if not variables(e) <= set(task.vars):
                raise ParseError("unknown variable")
            bodies[bid] = e
    except ParseError as err:
        rec.parse_error = str(err)
        rec.semantic_status = "not_parsed"
        rec.verify_seconds = time.perf_counter() - t0
        return rec, None
    rec.parse_valid = True
    rec.protected_ok = True  # guards, branch IDs and the table are not editable by construction
    rec.changed_branches = sorted(b for b in raw if bodies[b] != orig[b])
    rec.nodes = sum(size(bodies[b]) for b in bodies)
    if not rec.changed_branches:
        rec.semantic_status = "unchanged"
        rec.domain_valid = True
    else:
        # ---- stage 2: real semantics and domain
        status = "certified"
        reasons = []
        for bid in rec.changed_branches:
            box = Box(branch_box(task, bid))
            steps = derive(orig[bid], bodies[bid], task.table, box)
            if steps is not None:
                rec.derivation[bid] = [f"{s.rule}@{'.'.join(map(str, s.path)) or 'root'}" for s in steps]
                continue
            # no derivation: try to disprove on the probe inputs of this branch and on fixed special inputs
            # (zero, domain ends, guard constants and their neighbours) where the original is defined
            envs = [p.env for p in cohort.probe if p.branch == bid] + special_points(task, bid, orig[bid])
            verdicts = [real_values_disagree(orig[bid], bodies[bid], env, task.table) for env in envs]
            if any(v is True for v in verdicts):
                status = "rejected"
                reasons.append(f"{bid}: exact value differs from the original, or is undefined, at an input where the original is defined")
                break
            if verdicts and all(v is False for v in verdicts):
                status = "numerically_checked" if status == "certified" else status
                reasons.append(f"{bid}: no rule derivation; exact values agree on {len(verdicts)} probe/special inputs")
            else:
                status = "unresolved" if status != "rejected" else status
                reasons.append(f"{bid}: no rule derivation; exact comparison undecided")
        rec.semantic_status = status
        rec.semantic_reason = "; ".join(reasons)
        rec.domain_valid = status != "rejected"
    # ---- stage 3: numbers on probe
    st, _ = score_points(bodies, task, cohort.probe)
    rec.probe = asdict(st)
    if orig_probe is None:
        orig_probe, _ = score_points(orig, task, cohort.probe)
    rec.new_nonfinite_count = max(0, st.nonfinite - orig_probe.nonfinite)
    rec.numerically_improved_probe = is_effective(orig_probe, st)
    rec.verify_seconds = time.perf_counter() - t0
    return rec, bodies


def special_points(task: Task, bid: str, orig_body: Expr) -> list[dict[str, float]]:
    """Deterministic inputs that often expose domain changes: 0, +-1, +-smallest subnormal, the domain ends and
    the guard constants with their binary64 neighbours, restricted to branch bid where the original is defined."""
    import itertools
    from .task import _guard_consts
    box = branch_box(task, bid)
    anchors = _guard_consts(task)
    per_var = {}
    for v in task.vars:
        lo, hi = box[v]
        cands = {0.0, 1.0, -1.0, fp64.MIN_SUBNORMAL, -fp64.MIN_SUBNORMAL,
                 fp64.round_fraction(lo), fp64.round_fraction(hi)}
        for a in anchors[v]:
            cands |= {a, fp64.next_up(a), fp64.next_down(a)}
        per_var[v] = sorted(x for x in cands if math.isfinite(x) and lo <= fp64.exact(x) <= hi)
    out = []
    for combo in itertools.product(*(per_var[v] for v in task.vars)):
        env = dict(zip(task.vars, combo))
        b, _ = select_branch(task.body, env, task.table)
        if b != bid:
            continue
        if reference(orig_body, env, task.table).status == "undefined":
            continue
        out.append(env)
    return out[:256]


def branch_box(task: Task, bid: str) -> dict[str, tuple[Fraction, Fraction]]:
    """The task box tightened by the guards on the path to branch bid (closed bounds: a superset is sound)."""
    box = dict(task.domain)
    for b, conds, _ in branches(task.body):
        if b != bid:
            continue
        for g, taken in conds:
            c = fp64.exact(task.table.get(g.cid).b64)
            lo, hi = box[g.var]
            upper = (g.cmp in ("<", "<=")) == taken
            if upper:
                box[g.var] = (lo, min(hi, c))
            else:
                box[g.var] = (max(lo, c), hi)
    return box


# ---------------------------------------------------------------------------------------------------------
# common selector
# ---------------------------------------------------------------------------------------------------------
ACCEPT_STATUSES = {"primary": {"certified"}, "relaxed": {"certified", "numerically_checked"}}


def select(records: list[CandidateRecord], policy: str = "primary") -> CandidateRecord | None:
    """Pick one deployable candidate using probe data only; None means 'keep the original' (abstain).

    Eligible: parsed, protected, accepted semantic status, no new non-finite outputs on probe, and an effective
    improvement on probe. Among eligible: lowest probe mean bits, then fewest nodes, then lowest index.
    """
    ok = [r for r in records
          if r.parse_valid and r.protected_ok and r.semantic_status in ACCEPT_STATUSES[policy]
          and (r.new_nonfinite_count or 0) == 0 and r.numerically_improved_probe]
    if not ok:
        return None
    return min(ok, key=lambda r: (r.probe["mean_b"], r.nodes or 0, r.candidate_index))
