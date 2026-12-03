"""Rigorous enclosure arithmetic behind one small API, with two interchangeable backends:

* ``arb``    — python-flint's arb balls (fast; not installed in the Halo image);
* ``mpmath`` — mpmath's interval arithmetic ``mpmath.iv`` (outward-rounded endpoints; mpmath 1.3.0 ships in the
  Halo image, so the competition rerun needs no install).

Selected by ``PP_NUMERIC_BACKEND`` (``arb`` | ``mpmath``); default ``arb`` when python-flint imports, else ``mpmath``.
Semantics shared by both: comparisons are *certain* (``x > 0`` is True only if every point is > 0), a ball that
may contain an undefined or unbounded value is not finite, and every endpoint is an exact binary number.
"""
from __future__ import annotations

import contextlib
import os
from fractions import Fraction

import mpmath
from mpmath import iv
from mpmath.libmp import to_rational

try:
    import flint
    from flint import arb as _arb, fmpq as _fmpq
except ImportError:  # the Halo image has no python-flint
    flint = None

BACKEND = os.environ.get("PP_NUMERIC_BACKEND") or ("arb" if flint is not None else "mpmath")
if BACKEND not in ("arb", "mpmath"):
    raise ValueError(f"PP_NUMERIC_BACKEND must be 'arb' or 'mpmath', got {BACKEND!r}")
if BACKEND == "arb" and flint is None:
    raise ImportError("PP_NUMERIC_BACKEND=arb needs python-flint; use PP_NUMERIC_BACKEND=mpmath")


# ---------------------------------------------------------------------------------------------------------
# mpmath.iv backend: a thin class with the arb methods the evaluator and the certifier use
# ---------------------------------------------------------------------------------------------------------
TRANSCENDENTAL_MARGIN_ULPS = 4


def _iv_frac(x) -> Fraction:
    p, q = to_rational(x)
    return Fraction(p, q)


class IvBall:
    """An mpmath.iv interval with arb's method names. Endpoints are kept as exact mpf values (A, B)."""
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v  # an iv.mpf interval

    @property
    def A(self):
        return mpmath.mp.make_mpf(self.v._mpi_[0])

    @property
    def B(self):
        return mpmath.mp.make_mpf(self.v._mpi_[1])

    def lower(self) -> "IvBall":
        return _iv_point(self.A)

    def upper(self) -> "IvBall":
        return _iv_point(self.B)

    def is_finite(self) -> bool:
        return bool(mpmath.isfinite(self.A) and mpmath.isfinite(self.B))

    def is_exact(self) -> bool:
        return self.is_finite() and self.A == self.B

    def is_zero(self) -> bool:
        return self.is_exact() and self.A == 0

    def contains(self, t) -> bool:
        t = _as_iv(t)
        return bool(self.A <= t.A and t.B <= self.B)

    def overlaps(self, o) -> bool:
        o = _as_iv(o)
        return bool(self.A <= o.B and o.A <= self.B)

    def mid(self) -> "IvBall":
        """A point inside the interval (its lower endpoint): only a non-rigorous hint, as arb's mid() is."""
        return self.lower()

    def man_exp(self):
        if not self.is_exact():
            raise ValueError("man_exp of a non-exact interval")
        q = _iv_frac(self.v._mpi_[0])
        d, e = q.denominator, 0
        while d > 1:
            d //= 2
            e -= 1
        return q.numerator, e

    def union(self, o) -> "IvBall":
        o = _as_iv(o)
        return _iv_pair(min(self.A, o.A), max(self.B, o.B))

    def nonnegative_part(self) -> "IvBall":
        z = mpmath.mpf(0)
        return _iv_pair(self.A if self.A > 0 else z, self.B if self.B > 0 else z)

    # certain comparisons
    def __gt__(self, o):
        o = _as_iv(o)
        return bool(self.is_finite() and o.is_finite() and self.A > o.B)

    def __ge__(self, o):
        o = _as_iv(o)
        return bool(self.is_finite() and o.is_finite() and self.A >= o.B)

    def __lt__(self, o):
        o = _as_iv(o)
        return bool(self.is_finite() and o.is_finite() and self.B < o.A)

    def __le__(self, o):
        o = _as_iv(o)
        return bool(self.is_finite() and o.is_finite() and self.B <= o.A)

    # arithmetic (iv rounds outward at iv.prec)
    def __add__(self, o):
        return IvBall(self.v + _as_iv(o).v)

    __radd__ = __add__

    def __sub__(self, o):
        return IvBall(self.v - _as_iv(o).v)

    def __rsub__(self, o):
        return IvBall(_as_iv(o).v - self.v)

    def __mul__(self, o):
        return IvBall(self.v * _as_iv(o).v)

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = _as_iv(o)
        if not o.is_finite() or o.contains(0):
            return _iv_nan()
        return IvBall(self.v / o.v)

    def __neg__(self):
        return IvBall(-self.v)

    def __abs__(self):
        if self.A >= 0:
            return self
        if self.B <= 0:
            return -self
        return _iv_pair(mpmath.mpf(0), max(-self.A, self.B))

    def _fn(self, f, defined_if):
        if not self.is_finite() or not defined_if(self):
            return _iv_nan()
        try:
            r = IvBall(f(self.v))
        except (ValueError, ZeroDivisionError, mpmath.libmp.ComplexResult):
            return _iv_nan()
        return r._widened()

    def _widened(self) -> "IvBall":
        """Outward margin of TRANSCENDENTAL_MARGIN_ULPS ulps (at iv.prec) on both endpoints. mpmath 1.3.0's
        directed-rounding exp can return the same value for floor and ceiling (exp(2^-71) at 128 bits), so its
        transcendental intervals are not trusted to be enclosures without this margin."""
        if not self.is_finite():
            return self
        prec = iv.prec
        with mpmath.workprec(prec + 64):
            def step(m):
                if m == 0:
                    return mpmath.ldexp(1, -(prec + 1100))  # below every binary64 quantum we compare against
                return abs(m) * mpmath.ldexp(1, 1 - prec) * TRANSCENDENTAL_MARGIN_ULPS
            a = self.A - step(self.A)
            b = self.B + step(self.B)
        return _iv_pair(a, b)

    def sqrt(self):
        return self._fn(iv.sqrt, lambda s: s.A >= 0)

    def log(self):
        return self._fn(iv.log, lambda s: s.A > 0)

    def log1p(self):
        return self._fn(iv.log1p, lambda s: s.A > -1)

    def exp(self):
        return self._fn(iv.exp, lambda s: True)

    def expm1(self):
        return self._fn(iv.expm1, lambda s: True)

    def __repr__(self):
        return f"IvBall([{self.A}, {self.B}])"


def _iv_point(m) -> IvBall:
    return _iv_pair(m, m)


def _iv_pair(a, b) -> IvBall:
    """Interval with exactly these endpoints (built at a precision large enough to hold both)."""
    bits = max(_bits(a), _bits(b), 53)
    old = iv.prec
    iv.prec = bits
    try:
        return IvBall(iv.mpf((a, b)))
    finally:
        iv.prec = old


def _bits(m) -> int:
    t = m._mpf_
    return int(t[3]) if len(t) == 4 and t[3] else 53


def _iv_nan() -> IvBall:
    return IvBall(iv.mpf((mpmath.mpf("-inf"), mpmath.mpf("inf"))))


def _as_iv(x) -> IvBall:
    if isinstance(x, IvBall):
        return x
    if isinstance(x, Fraction):
        return IvBall(iv.mpf(x.numerator) / iv.mpf(x.denominator))
    return IvBall(iv.mpf(x))


# ---------------------------------------------------------------------------------------------------------
# backend-neutral API
# ---------------------------------------------------------------------------------------------------------
@contextlib.contextmanager
def precision(bits: int):
    """Working precision (bits) for every operation inside the block."""
    if BACKEND == "arb":
        old = flint.ctx.prec
        flint.ctx.prec = bits
        try:
            yield
        finally:
            flint.ctx.prec = old
    else:
        old = iv.prec
        iv.prec = bits
        try:
            yield
        finally:
            iv.prec = old


def from_frac(q: Fraction):
    """Enclosure of q at the working precision (exact when q is dyadic and fits)."""
    if BACKEND == "arb":
        return _arb(_fmpq(q.numerator, q.denominator))
    return _as_iv(q)


def from_bounds(lo: Fraction, hi: Fraction):
    """An enclosure of the whole closed interval [lo, hi]."""
    from . import fp64
    if BACKEND == "arb":
        mid = (lo + hi) / 2
        r = fp64.round_fraction((hi - lo) / 2)
        if fp64.exact(r) < (hi - lo) / 2:
            r = fp64.next_up(r)
        b = from_frac(mid) + _arb(0, r)
        if lo >= 0 and not (b >= 0):
            b = b.nonnegative_part()  # the radius is rounded outward; keep a non-negative box non-negative
        return b
    return _as_iv(lo).union(_as_iv(hi))


def zero():
    return _arb(0) if BACKEND == "arb" else IvBall(iv.mpf(0))


def nan():
    return _arb("nan") if BACKEND == "arb" else _iv_nan()


def endpoint_fraction(x) -> Fraction:
    """Exact rational value of an exact ball (an endpoint from lower()/upper()/mid())."""
    m, e = x.man_exp()
    return Fraction(int(m)) * (Fraction(2) ** int(e))


def describe() -> dict:
    return {"backend": BACKEND, "python_flint": getattr(flint, "__version__", None) if flint else None,
            "mpmath": mpmath.__version__}
