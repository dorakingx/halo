"""Rewrite rules over real-valued expressions, with side conditions, and a derivation search.

Soundness contract of every rule L -> R with conditions C (checked by `tests/test_rules.py`):
    for every point of the branch domain where L is defined (as a real expression) and C holds,
    R is defined and R = L exactly.
A chain orig -> e1 -> ... -> cand of sound steps therefore shows that cand is defined and equal to orig wherever
orig is defined. Conditions are discharged by interval (arb ball) analysis over the branch's input box; a
condition that interval analysis cannot prove blocks the step (conservative: no false certification).
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Callable, Iterable


from . import numeric as N
from .evaluate import frac_to_arb
from .expr import Const, ConstTable, Expr, Op, Var, int_cid, replace_at, size, subexprs

ONE = Const(int_cid(1))
ZERO = Const(int_cid(0))


def is_const_value(e: Expr, table: ConstTable, v: int) -> bool:
    return isinstance(e, Const) and table.get(e.cid).exact == Fraction(v)


# ---------------------------------------------------------------------------------------------------------
# Interval analysis over a box (defined-region semantics: operands are clipped to where the operator is defined,
# because the contract only concerns points where the original expression is defined)
# ---------------------------------------------------------------------------------------------------------
class Box:
    def __init__(self, bounds: dict[str, tuple[Fraction, Fraction]], prec: int = 128):
        self.prec = prec
        self.bounds = bounds

    def env(self) -> dict:
        """One enclosure per variable containing the whole closed interval [lo, hi]."""
        return {v: N.from_bounds(lo, hi) for v, (lo, hi) in self.bounds.items()}

    def split(self, depth: int):
        """2^depth sub-boxes per variable (bisection), as Box objects."""
        import itertools
        pieces = {}
        for v, (lo, hi) in self.bounds.items():
            n = 1 << depth
            pieces[v] = [(lo + (hi - lo) * i / n, lo + (hi - lo) * (i + 1) / n) for i in range(n)]
        for combo in itertools.product(*(pieces[v] for v in self.bounds)):
            yield Box(dict(zip(self.bounds, combo)))


def _clip_nonneg(x) -> object | None:
    """The part of x at or above 0 (None if x is entirely negative). arb.nonnegative_part() keeps the ball
    inside [0, inf), so sqrt of it is finite."""
    if x < 0:
        return None
    if x >= 0:
        return x
    return x.nonnegative_part()


def _square(x):
    """Enclosure of {t^2 : t in x} that stays inside [0, inf) (arb's x**2 can dip below 0 for wide balls)."""
    lo, hi = abs(x.lower()), abs(x.upper())
    m = lo if lo > hi else hi
    top = m * m
    if x.contains(0):
        r = N.zero().union(top)
    else:
        n = hi if lo > hi else lo
        r = (n * n).union(top)
    return r if r >= 0 else r.nonnegative_part()


def interval(e: Expr, env: dict, table: ConstTable) -> object | None:
    """Enclosure of e over the box restricted to where e is defined; None if e is defined nowhere in the box."""
    if isinstance(e, Var):
        return env[e.name]
    if isinstance(e, Const):
        return frac_to_arb(table.get(e.cid).exact)
    a = [interval(x, env, table) for x in e.args]
    if any(x is None for x in a):
        return None
    o = e.op
    if o == "+": return a[0] + a[1]
    if o == "-": return a[0] - a[1]
    if o == "*":
        if canon(e.args[0], table) == canon(e.args[1], table):
            return _square(a[0])  # a square is non-negative (avoids the dependency problem of a*a)
        return a[0] * a[1]
    if o == "neg": return -a[0]
    if o == "fma": return a[0] * a[1] + a[2]
    if o == "fabs": return abs(a[0])
    if o == "/":
        if a[1].is_zero():
            return None
        return a[0] / a[1]  # nan (unbounded) if the divisor ball contains 0
    if o == "sqrt":
        c = _clip_nonneg(a[0])
        if c is None:
            return None
        r = c.sqrt()
        if not r.is_finite():  # sqrt of a ball touching 0 can still come back as nan: enclose by hand
            r = N.zero().union(c.upper().sqrt())
        return r
    if o == "log":
        if a[0] <= 0:
            return None
        return a[0].log() if a[0] > 0 else N.nan()
    if o == "log1p":
        if a[0] <= -1:
            return None
        return a[0].log1p() if a[0] > -1 else N.nan()
    if o == "exp": return a[0].exp()
    if o == "expm1": return a[0].expm1()
    raise ValueError(o)


def check_cond(kind: str, e: Expr, box_env, table: ConstTable, split_depth: int = 4) -> bool:
    """Prove `kind(e)` on the whole box. `box_env` is a Box (bisected up to 2^split_depth pieces per variable when
    the whole-box interval is inconclusive) or a plain {var: arb} environment (no bisection)."""
    if isinstance(box_env, Box):
        if _check_cond_env(kind, e, box_env.env(), table):
            return True
        for d in range(1, split_depth + 1):
            if all(_check_cond_env(kind, e, sb.env(), table) for sb in box_env.split(d)):
                return True
        return False
    return _check_cond_env(kind, e, box_env, table)


def _check_cond_env(kind: str, e: Expr, box_env: dict, table: ConstTable) -> bool:
    iv = interval(e, box_env, table)
    if iv is None:
        return True  # vacuous: e is defined nowhere, so no point of the defined region is affected
    if not iv.is_finite():
        return False
    if kind == "pos":
        return bool(iv > 0)
    if kind == "nonneg":
        return bool(iv >= 0)
    if kind == "nonzero":
        return not iv.contains(0)
    if kind == "neg":
        return bool(iv < 0)
    raise ValueError(kind)


# ---------------------------------------------------------------------------------------------------------
# Rules. Each returns candidate replacements for one node: (rule name, new node, [(cond kind, subexpr)]).
# ---------------------------------------------------------------------------------------------------------
Cond = tuple[str, Expr]
RuleOut = tuple[str, Expr, list[Cond]]


def O(op: str, *args: Expr) -> Op:
    return Op(op, tuple(args))


def rules_at(n: Expr, t: ConstTable) -> Iterable[RuleOut]:
    if not isinstance(n, Op):
        return

    def same(x: Expr, y: Expr) -> bool:
        return x == y or canon(x, t) == canon(y, t)

    op, a = n.op, n.args
    A = a[0]
    B = a[1] if len(a) > 1 else None

    def isop(x, o):
        return isinstance(x, Op) and x.op == o

    # --- commutativity / associativity / sign forms
    if op in ("+", "*"):
        yield ("comm", O(op, B, A), [])
        if isop(A, op):
            yield ("assoc-r", O(op, A.args[0], O(op, A.args[1], B)), [])
        if isop(B, op):
            yield ("assoc-l", O(op, O(op, A, B.args[0]), B.args[1]), [])
    if op == "-":
        yield ("sub-to-add-neg", O("+", A, O("neg", B)), [])
    if op == "+" and isop(B, "neg"):
        yield ("add-neg-to-sub", O("-", A, B.args[0]), [])
    if op == "neg" and isop(A, "-"):
        yield ("neg-sub", O("-", A.args[1], A.args[0]), [])
    if op == "neg" and isop(A, "neg"):
        yield ("neg-neg", A.args[0], [])

    # --- identities with exact 0 / 1 (both sides defined wherever the left side is)
    if op == "*" and is_const_value(B, t, 1):
        yield ("mul-one", A, [])
    if op == "*" and is_const_value(A, t, 1):
        yield ("mul-one", B, [])
    if op == "/" and is_const_value(B, t, 1):
        yield ("div-one", A, [])
    if op == "+" and is_const_value(B, t, 0):
        yield ("add-zero", A, [])
    if op == "+" and is_const_value(A, t, 0):
        yield ("add-zero", B, [])
    if op == "-" and is_const_value(B, t, 0):
        yield ("sub-zero", A, [])
    if op == "-" and is_const_value(A, t, 0):
        yield ("zero-sub", O("neg", B), [])

    # --- cancellation
    if op == "-":
        if same(A, B):
            yield ("sub-self", ZERO, [])
        if isop(A, "+") and same(A.args[0], B):
            yield ("cancel-add-sub", A.args[1], [])
        if isop(A, "+") and same(A.args[1], B):
            yield ("cancel-add-sub", A.args[0], [])
        if isop(A, "-") and same(A.args[0], B):
            yield ("cancel-sub-sub", O("neg", A.args[1]), [])
        if isop(B, "-") and same(B.args[0], A):
            yield ("cancel-sub-sub2", B.args[1], [])
        if isop(A, "+") and isop(B, "+") and same(A.args[0], B.args[0]):
            yield ("cancel-common-add", O("-", A.args[1], B.args[1]), [])
        if isop(A, "+") and isop(B, "-") and same(A.args[0], B.args[0]):
            yield ("cancel-add-minus-sub", O("+", A.args[1], B.args[1]), [])
        if isop(A, "-") and isop(B, "+") and same(A.args[0], B.args[0]):
            yield ("cancel-sub-minus-add", O("neg", O("+", A.args[1], B.args[1])), [])
        if isop(A, "-") and isop(B, "-") and same(A.args[0], B.args[0]):
            yield ("cancel-sub-minus-sub", O("-", B.args[1], A.args[1]), [])
    if op == "/" and isop(A, "+"):
        yield ("div-distribute", O("+", O("/", A.args[0], B), O("/", A.args[1], B)), [])
    if op == "/" and isop(A, "-"):
        yield ("div-distribute-sub", O("-", O("/", A.args[0], B), O("/", A.args[1], B)), [])
    if op == "/" and isop(B, "*") and same(B.args[1], A):
        yield ("div-cancel-factor", O("/", ONE, B.args[0]), [])
    if op == "/" and isop(B, "*") and same(B.args[0], A):
        yield ("div-cancel-factor", O("/", ONE, B.args[1]), [])
    if op == "/":
        if isop(A, "*") and same(A.args[1], B):
            yield ("mul-div-cancel", A.args[0], [])
        if isop(A, "*") and same(A.args[0], B):
            yield ("mul-div-cancel", A.args[1], [])
        if same(A, B):
            yield ("div-self", ONE, [])
        if isop(A, "/"):
            yield ("div-div", O("/", A.args[0], O("*", A.args[1], B)), [])

    # --- conjugates for square roots
    if op == "-" and isop(A, "sqrt") and isop(B, "sqrt"):
        p, q = A.args[0], B.args[0]
        den = O("+", A, B)
        yield ("sub-sqrt-conj", O("/", O("-", p, q), den), [("nonzero", den)])
    if op == "-" and isop(A, "sqrt") and not isop(B, "sqrt"):
        den = O("+", A, B)
        yield ("sub-sqrt-conj1", O("/", O("-", A.args[0], O("*", B, B)), den), [("nonzero", den)])
    if op == "-" and isop(B, "sqrt") and not isop(A, "sqrt"):
        den = O("+", A, B)
        yield ("sub-sqrt-conj2", O("/", O("-", O("*", A, A), B.args[0]), den), [("nonzero", den)])

    # --- fractions
    if op in ("-", "+") and isop(A, "/") and isop(B, "/"):
        p, q = A.args
        r, s = B.args
        yield ("frac-" + ("sub" if op == "-" else "add"),
               O("/", O(op, O("*", p, s), O("*", r, q)), O("*", q, s)), [])
    if op == "/" and is_const_value(A, t, 1) and isop(B, "/"):
        yield ("inv-frac", O("/", B.args[1], B.args[0]), [("nonzero", B.args[0])])

    # --- products / squares
    if op == "-" and isop(A, "*") and isop(B, "*") and same(A.args[0], A.args[1]) and same(B.args[0], B.args[1]):
        x, y = A.args[0], B.args[0]
        yield ("diff-squares", O("*", O("+", x, y), O("-", x, y)), [])
    if op == "+" and isop(A, "*") and isop(B, "*") and same(A.args[0], B.args[0]):
        yield ("factor", O("*", A.args[0], O("+", A.args[1], B.args[1])), [])
    if op == "-" and isop(A, "*") and isop(B, "*") and same(A.args[0], B.args[0]):
        yield ("factor-sub", O("*", A.args[0], O("-", A.args[1], B.args[1])), [])
    if op == "*" and isop(B, "+"):
        yield ("distribute", O("+", O("*", A, B.args[0]), O("*", A, B.args[1])), [])
    if op == "*" and isop(B, "-"):
        yield ("distribute-sub", O("-", O("*", A, B.args[0]), O("*", A, B.args[1])), [])
    if op == "sqrt" and isop(A, "*") and same(A.args[0], A.args[1]):
        yield ("sqrt-square", O("fabs", A.args[0]), [])
    if op == "sqrt" and isop(A, "*"):
        yield ("sqrt-mul-split", O("*", O("sqrt", A.args[0]), O("sqrt", A.args[1])),
               [("nonneg", A.args[0]), ("nonneg", A.args[1])])
    if op == "+" and same(A, B):
        yield ("double", O("*", Const(int_cid(2)), A), [])

    # --- exp / log families
    if op == "-" and isop(A, "exp") and is_const_value(B, t, 1):
        yield ("expm1-intro", O("expm1", A.args[0]), [])
    if op == "-" and is_const_value(A, t, 1) and isop(B, "exp"):
        yield ("expm1-intro-neg", O("neg", O("expm1", B.args[0])), [])
    if op == "+" and isop(A, "exp") and isop(B, "neg") and is_const_value(B.args[0], t, 1):
        yield ("expm1-intro-addneg", O("expm1", A.args[0]), [])
    if op == "log" and isop(A, "+") and is_const_value(A.args[0], t, 1):
        yield ("log1p-intro", O("log1p", A.args[1]), [])
    if op == "log" and isop(A, "+") and is_const_value(A.args[1], t, 1):
        yield ("log1p-intro", O("log1p", A.args[0]), [])
    if op == "log" and isop(A, "-") and is_const_value(A.args[0], t, 1):
        yield ("log1p-intro-sub", O("log1p", O("neg", A.args[1])), [])
    if op == "-" and isop(A, "log") and isop(B, "log"):
        yield ("log-div", O("log", O("/", A.args[0], B.args[0])), [])
    if op == "+" and isop(A, "log") and isop(B, "log"):
        yield ("log-mul", O("log", O("*", A.args[0], B.args[0])), [])
    if op == "log" and isop(A, "/"):
        yield ("log-div-split", O("-", O("log", A.args[0]), O("log", A.args[1])),
               [("pos", A.args[0]), ("pos", A.args[1])])
    if op == "log" and isop(A, "*"):
        yield ("log-mul-split", O("+", O("log", A.args[0]), O("log", A.args[1])),
               [("pos", A.args[0]), ("pos", A.args[1])])
    if op == "log" and isop(A, "exp"):
        yield ("log-exp", A.args[0], [])
    if op == "exp" and isop(A, "log"):
        yield ("exp-log", A.args[0], [])
    if op == "*" and isop(A, "exp") and isop(B, "exp"):
        yield ("exp-sum", O("exp", O("+", A.args[0], B.args[0])), [])
    if op == "/" and isop(A, "exp") and isop(B, "exp"):
        yield ("exp-diff", O("exp", O("-", A.args[0], B.args[0])), [])
    if op == "exp" and isop(A, "neg"):
        yield ("exp-neg", O("/", ONE, O("exp", A.args[0])), [])
    if op == "/" and is_const_value(A, t, 1) and isop(B, "exp"):
        yield ("inv-exp", O("exp", O("neg", B.args[0])), [])
    if op == "log1p" and isop(A, "expm1"):
        yield ("log1p-expm1", A.args[0], [])
    # log(1 + x/y)-style: log(A) - log(B) where A = B + C  ->  log1p(C/B)
    if op == "-" and isop(A, "log") and isop(B, "log") and isop(A.args[0], "+") and same(A.args[0].args[0], B.args[0]):
        yield ("log-ratio-log1p", O("log1p", O("/", A.args[0].args[1], B.args[0])), [("pos", B.args[0])])
    if op == "-" and isop(A, "log") and isop(B, "log") and isop(A.args[0], "+") and same(A.args[0].args[1], B.args[0]):
        yield ("log-ratio-log1p", O("log1p", O("/", A.args[0].args[0], B.args[0])), [("pos", B.args[0])])


RULE_NAMES = sorted({
    "comm", "assoc-r", "assoc-l", "sub-to-add-neg", "add-neg-to-sub", "neg-sub", "neg-neg", "sub-self",
    "cancel-add-sub", "cancel-sub-sub", "cancel-sub-sub2", "cancel-common-add", "mul-div-cancel", "div-self",
    "div-div", "sub-sqrt-conj", "sub-sqrt-conj1", "sub-sqrt-conj2", "frac-sub", "frac-add", "inv-frac",
    "diff-squares", "factor", "factor-sub", "distribute", "distribute-sub", "sqrt-square", "expm1-intro",
    "expm1-intro-neg", "expm1-intro-addneg", "log1p-intro", "log1p-intro-sub", "log-div", "log-mul",
    "log-div-split", "log-mul-split", "log-exp", "exp-log", "exp-sum", "exp-diff", "exp-neg", "inv-exp",
    "log1p-expm1", "log-ratio-log1p", "mul-one", "div-one", "add-zero", "sub-zero", "zero-sub", "cancel-add-minus-sub", "cancel-sub-minus-add", "cancel-sub-minus-sub", "sqrt-mul-split", "double", "div-distribute", "div-distribute-sub", "div-cancel-factor"})
STRUCTURAL = {"comm", "assoc-r", "assoc-l", "sub-to-add-neg", "add-neg-to-sub"}


# ---------------------------------------------------------------------------------------------------------
# Canonical key (commutativity is free) and one-step neighbours
# ---------------------------------------------------------------------------------------------------------
def canon(e: Expr, t: ConstTable | None = None) -> str:
    """Key up to commutativity. Constants are keyed by their exact real value, so a table constant spelled
    `1` and the integer literal 1 are the same real (and the same binary64) constant."""
    if isinstance(e, Var):
        return e.name
    if isinstance(e, Const):
        if t is None:
            return e.cid
        q = t.get(e.cid).exact
        return f"#{q.numerator}/{q.denominator}"
    if e.op in ("+", "*"):
        # associative-commutative normal form: flatten nested chains of the same operator, sort the operands
        # (real + and * are associative and commutative; both sides are defined exactly where all operands are)
        flat: list[str] = []

        def collect(n: Expr):
            if isinstance(n, Op) and n.op == e.op:
                for a in n.args:
                    collect(a)
            else:
                flat.append(canon(n, t))

        collect(e)
        flat.sort()
        return "(" + e.op + " " + " ".join(flat) + ")"
    args = [canon(a, t) for a in e.args]
    return "(" + e.op + " " + " ".join(args) + ")"


@dataclass(frozen=True)
class Step:
    rule: str
    path: tuple[int, ...]


def neighbours(e: Expr, t: ConstTable, box_env: dict, max_nodes: int = 64,
               skip: set[str] = frozenset()) -> Iterable[tuple[Step, Expr]]:
    for path, sub in subexprs(e):
        for name, new, conds in rules_at(sub, t):
            if name in skip:
                continue
            cand = replace_at(e, path, new)
            if size(cand) > max_nodes:
                continue
            if all(check_cond(k, c, box_env, t) for k, c in conds):
                yield Step(name, path), cand


def derive(orig: Expr, target: Expr, t: ConstTable, box_env: dict, max_depth: int = 4,
           max_states: int = 20000) -> list[Step] | None:
    """Breadth-first search for a sound rewrite chain orig ->* target (up to commutativity).
    Returns the steps, or None if none found within the budget."""
    with N.precision(128):
        return _derive(orig, target, t, box_env, max_depth, max_states)


def _derive(orig, target, t, box_env, max_depth, max_states):
    goal = canon(target, t)
    start = canon(orig, t)
    if start == goal:
        return []
    frontier = [(orig, [])]
    seen = {start}
    for _ in range(max_depth):
        nxt = []
        for e, steps in frontier:
            for st, ne in neighbours(e, t, box_env, skip={"comm"}):
                k = canon(ne, t)
                if k in seen:
                    continue
                if k == goal:
                    return steps + [st]
                seen.add(k)
                nxt.append((ne, steps + [st]))
                if len(seen) > max_states:
                    return None
        frontier = nxt
    return None
