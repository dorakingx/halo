"""Evaluation of branch bodies: binary64 semantics, and the real-number reference oracle.

binary64 semantics (spec v0.1, see docs/semantics.md):
  * +, -, *, /, sqrt, neg, fabs: IEEE 754 binary64, round-to-nearest ties-to-even, one rounding per operation,
    no FMA contraction (CPython floats on x86_64 / arm64 guarantee this).
  * log, exp, log1p, expm1: CORRECTLY ROUNDED (RN-even of the exact real result, CORE-MATH style), computed here
    with certified arb enclosures. This makes the semantics platform-independent; a libm mode is kept for
    sensitivity checks (`libm=True`).
  * Invalid operations (sqrt/log of a negative, 0/0, ...) give NaN; overflow gives +-inf; gradual underflow.
Reference oracle: the exact real value of the branch body at the exactly lifted binary64 inputs, enclosed with
arb ball arithmetic at increasing precision until the whole ball rounds to one binary64 value.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

import mpmath

from . import fp64
from . import numeric as N
from .expr import Body, Const, ConstTable, Expr, Guard, If, Op, Var

PREC_LADDER = (128, 256, 512, 1024, 2048, 4096)


class Undefined(Exception):
    """The real expression is not defined at this point (e.g. sqrt of a negative real)."""


class Indeterminate(Exception):
    """arb could not decide definedness or a sign at the current precision."""


# ---------------------------------------------------------------------------------------------------------
# exact rationals <-> arb
# ---------------------------------------------------------------------------------------------------------
frac_to_arb = N.from_frac  # enclosure of an exact rational at the working precision
arb_endpoint_to_fraction = N.endpoint_fraction


# |v| >= MAX_FINITE + ulp/2 rounds to inf; |v| < MIN_SUBNORMAL/2 rounds to 0 (exact thresholds as arb)
def _exact_arb(q: Fraction):
    with N.precision(2200):  # both thresholds are dyadic and fit, so the balls are exact (radius 0)
        return N.from_frac(q)


_OVERFLOW_EDGE = _exact_arb(Fraction(2 ** 1024 - 2 ** 970))
_UNDERFLOW_EDGE = _exact_arb(Fraction(1, 2 ** 1075))
assert _OVERFLOW_EDGE.is_exact() and _UNDERFLOW_EDGE.is_exact()


def _round_point(e) -> float:
    """RN-even binary64 of an exact point; magnitudes far outside the binary64 range are classified before any
    exact conversion (an endpoint like 2^-(10^8) would be a huge rational)."""
    if e > _OVERFLOW_EDGE:
        return math.inf
    if e < -_OVERFLOW_EDGE:
        return -math.inf
    if abs(e) < _UNDERFLOW_EDGE:
        return -0.0 if e < 0 else 0.0
    return fp64.round_fraction(arb_endpoint_to_fraction(e))


def arb_round_b64(x: arb) -> float | None:
    """The binary64 value every point of the ball rounds to, or None if the ball straddles a rounding boundary."""
    if not x.is_finite():
        return None
    # magnitude screens before any exact conversion (an endpoint like e^(1e308) has ~1e308 bits)
    if x > _OVERFLOW_EDGE:
        return math.inf
    if x < -_OVERFLOW_EDGE:
        return -math.inf
    if abs(x) < _UNDERFLOW_EDGE:
        return 0.0
    if x.upper() > _OVERFLOW_EDGE or x.lower() < -_OVERFLOW_EDGE:
        return None  # straddles the overflow threshold (or is huge and wide): undecided at this precision
    if x.is_exact():
        return _round_point(x)
    lo = _round_point(x.lower())
    hi = _round_point(x.upper())
    if lo == hi and math.copysign(1, lo) == math.copysign(1, hi):
        return lo
    if lo == 0.0 and hi == 0.0:  # signed zeros are equal in spec v0.1
        return 0.0
    return None


# ---------------------------------------------------------------------------------------------------------
# guards: decided in binary64 from the ORIGINAL program, never re-evaluated in high precision
# ---------------------------------------------------------------------------------------------------------
def guard_holds(g: Guard, env: dict[str, float], table: ConstTable) -> bool:
    x = env[g.var]
    c = table.get(g.cid).b64
    return {"<": x < c, "<=": x <= c, ">": x > c, ">=": x >= c}[g.cmp]


def select_branch(body: Body, env: dict[str, float], table: ConstTable) -> tuple[str, Expr]:
    """Branch ID and body chosen by the original binary64 guards."""
    counter = 0
    ids: dict[int, str] = {}

    def number(n: Body):
        nonlocal counter
        if isinstance(n, If):
            number(n.then)
            number(n.els)
        else:
            ids[id(n)] = f"b{counter}"
            counter += 1

    number(body)
    n = body
    while isinstance(n, If):
        n = n.then if guard_holds(n.guard, env, table) else n.els
    return ids[id(n)], n


# ---------------------------------------------------------------------------------------------------------
# binary64 evaluation
# ---------------------------------------------------------------------------------------------------------
def _cr_unary(op: str, x: float) -> float:
    """Correctly rounded log/exp/log1p/expm1 on a binary64 input."""
    if math.isnan(x):
        return math.nan
    if op == "log":
        if x < 0:
            return math.nan
        if x == 0:
            return -math.inf
        if math.isinf(x):
            return math.inf
    if op == "log1p":
        if x < -1:
            return math.nan
        if x == -1:
            return -math.inf
        if math.isinf(x):
            return math.inf
    if op in ("exp", "expm1"):
        if math.isinf(x):
            return (0.0 if op == "exp" else -1.0) if x < 0 else math.inf
        if x > 710:  # exp(710) > MAX_FINITE
            return math.inf
        if op == "exp" and x < -746:  # below half the smallest subnormal
            return 0.0
        if op == "expm1" and x < -40:  # expm1(x) = -1 + e^x with e^x < 2^-57: rounds to -1
            return -1.0
    q = fp64.exact(x)
    if q == 0 and op != "exp":
        return x  # log1p(+-0) = expm1(+-0) = +-0; log(0) handled above
    for prec in PREC_LADDER:
        with N.precision(prec):
            a = frac_to_arb(q)
            r = {"log": a.log, "exp": a.exp, "log1p": a.log1p, "expm1": a.expm1}[op]()
            # endpoints must be read at the working precision: arb's lower()/upper() round outward at ctx.prec
            v = arb_round_b64(r)
        if v is not None:
            return v
    raise RuntimeError(f"correct rounding of {op}({x!r}) unresolved at {PREC_LADDER[-1]} bits")


def eval_b64(e: Expr, env: dict[str, float], table: ConstTable, libm: bool = False) -> float:
    """binary64 value of a straight-line body. Never raises for numeric reasons: invalid -> NaN."""
    if isinstance(e, Var):
        return env[e.name]
    if isinstance(e, Const):
        return table.get(e.cid).b64
    assert isinstance(e, Op)
    a = [eval_b64(x, env, table, libm) for x in e.args]
    op = e.op
    try:
        if op == "+":
            return a[0] + a[1]
        if op == "-":
            return a[0] - a[1]
        if op == "*":
            return a[0] * a[1]
        if op == "/":
            if a[1] == 0:
                if a[0] == 0 or math.isnan(a[0]):
                    return math.nan
                return math.copysign(math.inf, a[0]) * math.copysign(1.0, a[1])
            return a[0] / a[1]
        if op == "neg":
            return -a[0]
        if op == "fma":
            if all(math.isfinite(v) for v in a):
                return fp64.round_fraction(fp64.exact(a[0]) * fp64.exact(a[1]) + fp64.exact(a[2]))
            return a[0] * a[1] + a[2]
        if op == "fabs":
            return abs(a[0])
        if op == "sqrt":
            if a[0] < 0:
                return math.nan
            return math.sqrt(a[0])
        if libm:
            f = {"log": math.log, "exp": math.exp, "log1p": math.log1p, "expm1": math.expm1}[op]
            try:
                return f(a[0])
            except ValueError:
                return math.nan if not (op in ("log", "log1p") and a[0] == (0 if op == "log" else -1)) else -math.inf
            except OverflowError:
                return math.inf
        return _cr_unary(op, a[0])
    except OverflowError:
        return math.nan
    raise ValueError(op)


# ---------------------------------------------------------------------------------------------------------
# real (arb) evaluation
# ---------------------------------------------------------------------------------------------------------
def eval_arb(e: Expr, env: dict, table: ConstTable):
    """arb enclosure of the exact real value. Raises Undefined where the real function is undefined, and
    Indeterminate where the current precision cannot decide."""
    if isinstance(e, Var):
        return env[e.name]
    if isinstance(e, Const):
        return frac_to_arb(table.get(e.cid).exact)
    assert isinstance(e, Op)
    a = [eval_arb(x, env, table) for x in e.args]
    op = e.op
    if op == "+":
        return a[0] + a[1]
    if op == "-":
        return a[0] - a[1]
    if op == "*":
        return a[0] * a[1]
    if op == "neg":
        return -a[0]
    if op == "fma":
        return a[0] * a[1] + a[2]
    if op == "fabs":
        return abs(a[0])
    if op == "/":
        d = a[1]
        if d.is_zero():
            raise Undefined("division by zero")
        if d.contains(0):
            raise Indeterminate("divisor contains 0")
        return a[0] / d
    if op == "sqrt":
        x = a[0]
        if x < 0:
            raise Undefined("sqrt of negative")
        if x.contains(0) and not x.is_zero():
            if x >= 0:
                return x.sqrt()
            # ball straddles zero: the true value may be exactly 0 (fine) or slightly negative (undefined).
            raise Indeterminate("sqrt argument straddles 0")
        if x.is_zero():
            return N.zero()
        return x.sqrt()
    if op == "log":
        x = a[0]
        if x <= 0:
            raise Undefined("log of non-positive")
        if not (x > 0):
            raise Indeterminate("log argument may be <= 0")
        return x.log()
    if op == "log1p":
        x = a[0]
        if x <= -1:
            raise Undefined("log1p at <= -1")
        if not (x > -1):
            raise Indeterminate("log1p argument may be <= -1")
        return x.log1p()
    if op == "exp":
        return a[0].exp()
    if op == "expm1":
        return a[0].expm1()
    raise ValueError(op)


@dataclass(frozen=True)
class RefValue:
    status: str  # certified_rounding | precision_stable | unresolved | undefined | overflow
    value: float | None  # the RN-even binary64 reference when certified_rounding / precision_stable
    prec: int | None
    note: str = ""


def reference(e: Expr, env: dict[str, float], table: ConstTable, max_prec: int = 4096) -> RefValue:
    """Correctly rounded binary64 reference of the real body at the exactly lifted inputs."""
    lifted = {k: fp64.exact(v) for k, v in env.items()}
    last_mid = None
    note = ""
    for prec in [p for p in PREC_LADDER if p <= max_prec]:
        with N.precision(prec):
            aenv = {k: frac_to_arb(q) for k, q in lifted.items()}
            try:
                r = eval_arb(e, aenv, table)
            except Undefined as u:
                return RefValue("undefined", None, prec, str(u))
            except Indeterminate as ind:
                note = str(ind)
                continue
            if not r.is_finite():
                note = "non-finite enclosure"
                continue
            v = arb_round_b64(r)
            if v is not None:
                if math.isinf(v):
                    return RefValue("overflow", v, prec, "exact result rounds to inf")
                return RefValue("certified_rounding", v, prec)
            # ball straddles a boundary: remember a midpoint rounding for the precision_stable fallback
            last_mid = _round_point(r.mid())
    # Not certified. A secondary check with mpmath at two precisions gives a precision_stable value or none.
    # Only when arb produced a finite ball that straddles a rounding boundary; otherwise (no finite enclosure
    # at any precision, e.g. exp of a huge argument) mpmath would be both slow and unreliable.
    if last_mid is None:
        return RefValue("unresolved", None, max_prec, note or "no finite enclosure")
    ms = []
    for dps in (300, 1300):
        v = mp_eval(e, lifted, table, dps)
        ms.append(v)
    if ms[0] is not None and ms[0] == ms[1] and last_mid is not None and ms[0] == last_mid:
        return RefValue("precision_stable", ms[0], max_prec, note or "ball straddles a rounding boundary")
    return RefValue("unresolved", None, max_prec, note or "ball straddles a rounding boundary")


def mp_eval(e: Expr, lifted: dict[str, Fraction], table: ConstTable, dps: int) -> float | None:
    """Independent (non-rigorous) evaluation with mpmath; returns RN-even binary64 of the mpf result or None."""
    with mpmath.workdps(dps):
        def ev(n: Expr):
            if isinstance(n, Var):
                q = lifted[n.name]
                return mpmath.mpf(q.numerator) / q.denominator
            if isinstance(n, Const):
                q = table.get(n.cid).exact
                return mpmath.mpf(q.numerator) / q.denominator
            a = [ev(x) for x in n.args]
            o = n.op
            if o == "+": return a[0] + a[1]
            if o == "-": return a[0] - a[1]
            if o == "*": return a[0] * a[1]
            if o == "/": return a[0] / a[1]
            if o == "neg": return -a[0]
            if o == "fma": return a[0] * a[1] + a[2]
            if o == "fabs": return abs(a[0])
            if o == "sqrt": return mpmath.sqrt(a[0])
            if o == "log": return mpmath.log(a[0])
            if o == "exp": return mpmath.exp(a[0])
            if o == "log1p": return mpmath.log1p(a[0])
            if o == "expm1": return mpmath.expm1(a[0])
            raise ValueError(o)
        try:
            v = ev(e)
        except (ZeroDivisionError, ValueError):
            return None
        if not isinstance(v, mpmath.mpf) or not mpmath.isfinite(v):
            return None
        man, exp = mpmath.mpf(v).man_exp
        return fp64.round_fraction(Fraction(int(man)) * Fraction(2) ** int(exp))


def real_values_disagree(a: Expr, b: Expr, env: dict[str, float], table: ConstTable) -> bool | None:
    """a = original, b = candidate. True if a is defined at env and b provably differs (disjoint enclosures) or is
    undefined; False if a is undefined there (outside the contract) or the enclosures still overlap at the highest
    precision; None if undecided."""
    lifted = {k: fp64.exact(v) for k, v in env.items()}
    for prec in (256, 1024, 4096):
        with N.precision(prec):
            aenv = {k: frac_to_arb(q) for k, q in lifted.items()}
            ra = rb = None
            ua = ub = False
            try:
                ra = eval_arb(a, aenv, table)
            except Undefined:
                ua = True
            except Indeterminate:
                continue
            try:
                rb = eval_arb(b, aenv, table)
            except Undefined:
                ub = True
            except Indeterminate:
                continue
            if ua:
                # the contract only covers points where the original (a) is defined
                return False
            if ub:
                return True
            if not ra.overlaps(rb):
                return True
            if prec == 4096:
                return False
    return None
