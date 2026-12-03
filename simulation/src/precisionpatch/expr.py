"""Restricted expression language: immutable AST, constant table, limits, and an FPCore-subset reader/printer.

Programs are `if`-trees whose guards compare one variable with one constant from the table. Branch bodies are
straight-line expressions over the supported operators. Guards, branch IDs and the constant table belong to the
task; a candidate may only replace branch bodies (see `parse_candidate_body`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Iterator, Union

from . import fp64

# ---------------------------------------------------------------------------------------------------------
# Operators. Arity and whether the operator is in the initial supported set.
# ---------------------------------------------------------------------------------------------------------
OPS: dict[str, int] = {
    "+": 2, "-": 2, "*": 2, "/": 2, "neg": 1, "fabs": 1, "sqrt": 1,
    "log": 1, "exp": 1, "log1p": 1, "expm1": 1,
    "fma": 3,  # evaluation only (Herbie outputs); not allowed in contract-v0.1 candidates
}
CANDIDATE_FORBIDDEN_OPS = {"fma"}
COMMUTATIVE = {"+", "*"}
CMP_OPS = {"<", "<=", ">", ">="}

# Hard limits on any parsed expression (task or candidate).
MAX_NODES = 64
MAX_DEPTH = 16
MAX_TEXT = 2000
MAX_SMALL_INT = 16  # integer literals |n| <= 16 are exact and allowed in candidates


class ParseError(ValueError):
    pass


# ---------------------------------------------------------------------------------------------------------
# Constants: typed, immutable, exact.
# ---------------------------------------------------------------------------------------------------------
CONST_KINDS = ("decimal-real", "rational-real", "binary64", "int")


@dataclass(frozen=True)
class Constant:
    cid: str
    kind: str
    text: str  # the source spelling: decimal string, "p/q", or a binary64 hex
    exact: Fraction  # the ideal real value

    @property
    def b64(self) -> float:
        """The binary64 literal a compiler stores for this constant (RN-even of the ideal value)."""
        return fp64.round_fraction(self.exact)

    @staticmethod
    def make(cid: str, kind: str, text: str) -> "Constant":
        if kind == "decimal-real":
            try:
                v = Fraction(Decimal(text))
            except InvalidOperation as e:
                raise ParseError(f"bad decimal constant {text!r}") from e
        elif kind == "rational-real":
            v = Fraction(text)
        elif kind == "binary64":
            v = fp64.exact(fp64.from_hex(text))
        elif kind == "int":
            v = Fraction(int(text))
        else:
            raise ParseError(f"unknown constant kind {kind!r}")
        return Constant(cid, kind, text, v)


@dataclass(frozen=True)
class ConstTable:
    consts: tuple[Constant, ...]

    def __post_init__(self):
        ids = [c.cid for c in self.consts]
        if len(ids) != len(set(ids)):
            raise ParseError("duplicate constant ids")

    def get(self, cid: str) -> Constant:
        for c in self.consts:
            if c.cid == cid:
                return c
        if cid.startswith("i") and _INT_ID.fullmatch(cid):
            return small_int(int(cid[1:].replace("m", "-")))
        raise KeyError(cid)

    def ids(self) -> list[str]:
        return [c.cid for c in self.consts]

    def to_json(self) -> list[dict]:
        return [{"id": c.cid, "kind": c.kind, "text": c.text} for c in self.consts]

    @staticmethod
    def from_json(rows: list[dict]) -> "ConstTable":
        return ConstTable(tuple(Constant.make(r["id"], r["kind"], r["text"]) for r in rows))


_INT_ID = re.compile(r"i(m?)\d+")


def int_cid(n: int) -> str:
    return f"im{-n}" if n < 0 else f"i{n}"


def small_int(n: int) -> Constant:
    if abs(n) > MAX_SMALL_INT:
        raise ParseError(f"integer literal {n} outside the allowed range")
    return Constant(int_cid(n), "int", str(n), Fraction(n))


# ---------------------------------------------------------------------------------------------------------
# AST
# ---------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Var:
    name: str


@dataclass(frozen=True)
class Const:
    cid: str


@dataclass(frozen=True)
class Op:
    op: str
    args: tuple["Expr", ...]


Expr = Union[Var, Const, Op]


@dataclass(frozen=True)
class Guard:
    var: str
    cmp: str
    cid: str


@dataclass(frozen=True)
class If:
    guard: Guard
    then: "Body"
    els: "Body"


Body = Union[Expr, If]


def size(e: Body) -> int:
    if isinstance(e, If):
        return 1 + size(e.then) + size(e.els)
    if isinstance(e, Op):
        return 1 + sum(size(a) for a in e.args)
    return 1


def depth(e: Body) -> int:
    if isinstance(e, If):
        return 1 + max(depth(e.then), depth(e.els))
    if isinstance(e, Op):
        return 1 + max(depth(a) for a in e.args)
    return 1


def check_limits(e: Body) -> None:
    if size(e) > MAX_NODES:
        raise ParseError(f"expression has {size(e)} nodes (> {MAX_NODES})")
    if depth(e) > MAX_DEPTH:
        raise ParseError(f"expression depth {depth(e)} (> {MAX_DEPTH})")


def subexprs(e: Expr) -> Iterator[tuple[tuple[int, ...], Expr]]:
    """Every sub-expression with its path (child indices from the root)."""
    stack: list[tuple[tuple[int, ...], Expr]] = [((), e)]
    while stack:
        p, n = stack.pop()
        yield p, n
        if isinstance(n, Op):
            for i, a in enumerate(n.args):
                stack.append((p + (i,), a))


def replace_at(e: Expr, path: tuple[int, ...], new: Expr) -> Expr:
    if not path:
        return new
    assert isinstance(e, Op)
    i = path[0]
    args = list(e.args)
    args[i] = replace_at(args[i], path[1:], new)
    return Op(e.op, tuple(args))


def variables(e: Body) -> set[str]:
    if isinstance(e, Var):
        return {e.name}
    if isinstance(e, Op):
        return set().union(*(variables(a) for a in e.args))
    if isinstance(e, If):
        return {e.guard.var} | variables(e.then) | variables(e.els)
    return set()


def const_ids(e: Body) -> set[str]:
    if isinstance(e, Const):
        return {e.cid}
    if isinstance(e, Op):
        return set().union(*(const_ids(a) for a in e.args))
    if isinstance(e, If):
        return {e.guard.cid} | const_ids(e.then) | const_ids(e.els)
    return set()


def branches(e: Body, prefix: str = "b") -> list[tuple[str, tuple[tuple[Guard, bool], ...], Expr]]:
    """Leaves of the if-tree: (branch id, guard path [(guard, taken?)], body). IDs are b0, b1, ... in order."""
    out: list = []

    def walk(n: Body, conds: tuple):
        if isinstance(n, If):
            walk(n.then, conds + ((n.guard, True),))
            walk(n.els, conds + ((n.guard, False),))
        else:
            out.append((f"{prefix}{len(out)}", conds, n))

    walk(e, ())
    return out


def with_branch_bodies(e: Body, bodies: dict[str, Expr]) -> Body:
    """The same if-tree with selected branch bodies replaced; guards and branch IDs unchanged."""
    counter = iter(range(10**6))

    def walk(n: Body) -> Body:
        if isinstance(n, If):
            t = walk(n.then)
            f = walk(n.els)
            return If(n.guard, t, f)
        bid = f"b{next(counter)}"
        return bodies.get(bid, n)

    return walk(e)


# ---------------------------------------------------------------------------------------------------------
# S-expression reader
# ---------------------------------------------------------------------------------------------------------
_TOKEN = re.compile(r"\s*(?:(;[^\n]*)|(\()|(\))|(\"(?:[^\"\\]|\\.)*\")|([^\s()\"]+))")


def tokenize(text: str) -> list[str]:
    toks: list[str] = []
    pos = 0
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m or m.end() == pos:
            if text[pos:].strip() == "":
                break
            raise ParseError(f"cannot tokenize at {text[pos:pos + 20]!r}")
        pos = m.end()
        if m.group(1):
            continue
        tok = m.group(2) or m.group(3) or m.group(4) or m.group(5)
        if tok:
            toks.append(tok)
    return toks


def read_sexprs(text: str) -> list:
    toks = tokenize(text)
    pos = 0

    def read():
        nonlocal pos
        if pos >= len(toks):
            raise ParseError("unexpected end of input")
        t = toks[pos]
        pos += 1
        if t == "(":
            lst = []
            while True:
                if pos >= len(toks):
                    raise ParseError("unclosed parenthesis")
                if toks[pos] == ")":
                    pos += 1
                    return lst
                lst.append(read())
        if t == ")":
            raise ParseError("unexpected )")
        return t

    out = []
    while pos < len(toks):
        out.append(read())
    return out


_NUM = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")
_RAT = re.compile(r"[+-]?\d+/\d+")


class ConstBuilder:
    """Collects the literals of a source program into a constant table, one entry per distinct spelling."""

    def __init__(self):
        self.rows: list[Constant] = []
        self.by_text: dict[tuple[str, str], str] = {}

    def literal(self, tok: str) -> Const:
        if _RAT.fullmatch(tok):
            kind = "rational-real"
        elif _NUM.fullmatch(tok):
            kind = "decimal-real"
        else:
            raise ParseError(f"not a number: {tok!r}")
        key = (kind, tok)
        if key not in self.by_text:
            cid = f"c{len(self.rows)}"
            self.rows.append(Constant.make(cid, kind, tok))
            self.by_text[key] = cid
        return Const(self.by_text[key])

    def table(self) -> ConstTable:
        return ConstTable(tuple(self.rows))


def sexpr_to_body(s, vars_: set[str], cb: ConstBuilder | None, lets: dict | None = None,
                  allow_if: bool = True, table: ConstTable | None = None) -> Body:
    """Convert a read s-expression into the AST.

    With `cb` (task mode) numeric literals become new table constants. Without it (candidate mode) only
    constant references `c<k>` from `table` and small integers are allowed.
    """
    lets = lets or {}
    if isinstance(s, str):
        if s in lets:
            return lets[s]
        if s in vars_:
            return Var(s)
        if cb is not None:
            return cb.literal(s)
        if table is not None and s in table.ids():
            return Const(s)
        if re.fullmatch(r"[+-]?\d+", s):
            return Const(small_int(int(s)).cid)
        raise ParseError(f"unknown symbol or forbidden literal {s!r}")
    if not isinstance(s, list) or not s:
        raise ParseError("empty or malformed expression")
    head = s[0]
    if head == "if":
        if not allow_if:
            raise ParseError("'if' is not allowed here")
        if len(s) != 4:
            raise ParseError("if takes three arguments")
        g = s[1]
        if not (isinstance(g, list) and len(g) == 3 and g[0] in CMP_OPS):
            raise ParseError(f"unsupported guard {g!r}")
        lhs, rhs = g[1], g[2]
        if isinstance(lhs, str) and lhs in vars_ and isinstance(rhs, str) and rhs not in vars_:
            c = sexpr_to_body(rhs, vars_, cb, lets, False, table)
            assert isinstance(c, Const)
            guard = Guard(lhs, g[0], c.cid)
        elif isinstance(rhs, str) and rhs in vars_ and isinstance(lhs, str) and lhs not in vars_:
            c = sexpr_to_body(lhs, vars_, cb, lets, False, table)
            assert isinstance(c, Const)
            flip = {"<": ">", "<=": ">=", ">": "<", ">=": "<="}[g[0]]
            guard = Guard(rhs, flip, c.cid)
        else:
            raise ParseError(f"guard must compare one variable with one constant: {g!r}")
        return If(guard, sexpr_to_body(s[2], vars_, cb, lets, allow_if, table),
                  sexpr_to_body(s[3], vars_, cb, lets, allow_if, table))
    if head in ("let", "let*"):
        if cb is None:
            raise ParseError("let is not allowed in candidates")
        new = dict(lets)
        for binding in s[1]:
            name, val = binding
            new[name] = sexpr_to_body(val, vars_, cb, new if head == "let*" else lets, False, table)
        return sexpr_to_body(s[2], vars_, cb, new, allow_if, table)
    if head == "-" and len(s) == 2:
        return Op("neg", (sexpr_to_body(s[1], vars_, cb, lets, False, table),))
    if head not in OPS:
        raise ParseError(f"unsupported operator {head!r}")
    if len(s) - 1 != OPS[head]:
        raise ParseError(f"{head} takes {OPS[head]} arguments, got {len(s) - 1}")
    return Op(head, tuple(sexpr_to_body(a, vars_, cb, lets, False, table) for a in s[1:]))


def parse_candidate_body(text: str, vars_: list[str], table: ConstTable) -> Expr:
    """Strict parser for one model-proposed branch body. No if, no let, no new literals beyond small ints."""
    if len(text) > MAX_TEXT:
        raise ParseError("candidate text too long")
    sx = read_sexprs(text)
    if len(sx) != 1:
        raise ParseError("expected exactly one expression")
    e = sexpr_to_body(sx[0], set(vars_), None, None, allow_if=False, table=table)
    check_limits(e)
    for _, n in subexprs(e):
        if isinstance(n, Op) and n.op in CANDIDATE_FORBIDDEN_OPS:
            raise ParseError(f"unsupported operator {n.op!r} in contract v0.1 candidates")
    return e  # type: ignore[return-value]


# ---------------------------------------------------------------------------------------------------------
# Printer
# ---------------------------------------------------------------------------------------------------------
def to_sexpr(e: Body, table: ConstTable | None = None, literal: bool = False) -> str:
    """FPCore-style text. With literal=True, constants print as their source spelling (for Herbie input)."""
    if isinstance(e, Var):
        return e.name
    if isinstance(e, Const):
        if literal and table is not None:
            c = table.get(e.cid)
            return c.text if c.kind != "binary64" else repr(c.b64)
        if e.cid.startswith("i") and _INT_ID.fullmatch(e.cid):
            return e.cid[1:].replace("m", "-")
        return e.cid
    if isinstance(e, Op):
        if e.op == "neg":
            return f"(- {to_sexpr(e.args[0], table, literal)})"
        return "(" + e.op + " " + " ".join(to_sexpr(a, table, literal) for a in e.args) + ")"
    if isinstance(e, If):
        g = e.guard
        gc = to_sexpr(Const(g.cid), table, literal)
        return f"(if ({g.cmp} {g.var} {gc}) {to_sexpr(e.then, table, literal)} {to_sexpr(e.els, table, literal)})"
    raise TypeError(e)
