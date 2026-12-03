"""binary64 helpers: exact lifting, correct rounding of rationals, ULP ordinals.

Everything here is exact (integer / Fraction arithmetic). No helper converts through a decimal string.
"""
from __future__ import annotations

import math
import struct
from fractions import Fraction

MANT_BITS = 52
EXP_BIAS = 1023
EMIN = -1022  # smallest normal exponent
MAX_FINITE = struct.unpack("<d", struct.pack("<Q", 0x7FEFFFFFFFFFFFFF))[0]
MIN_SUBNORMAL = struct.unpack("<d", struct.pack("<Q", 1))[0]
NAN_BITS_CANON = 0x7FF8000000000000


def to_bits(x: float) -> int:
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def from_bits(b: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", b & 0xFFFFFFFFFFFFFFFF))[0]


def to_hex(x: float) -> str:
    """Unique, lossless text form of a binary64 value (C99 hex float; '-0x0.0p+0' keeps the zero sign)."""
    return float.hex(x)


def from_hex(s: str) -> float:
    return float.fromhex(s)


def exact(x: float) -> Fraction:
    """The exact rational value of a finite binary64 number."""
    if not math.isfinite(x):
        raise ValueError(f"non-finite value has no exact rational: {x!r}")
    return Fraction(*x.as_integer_ratio())


def round_fraction(q: Fraction) -> float:
    """Round an exact rational to binary64, round-to-nearest ties-to-even, with gradual underflow and overflow to inf.

    A result that rounds to zero is returned as +0.0 or -0.0 with the sign of q.
    """
    if q == 0:
        return 0.0
    sign = -1.0 if q < 0 else 1.0
    a = -q if q < 0 else q
    n, d = a.numerator, a.denominator
    # e = floor(log2(a))
    e = n.bit_length() - d.bit_length()
    if (n << max(0, -e)) < (d << max(0, e)):
        e -= 1
    # quantum exponent: ulp of the binade, clamped at the subnormal quantum
    q_exp = max(e, EMIN) - MANT_BITS
    # m = a / 2^q_exp, rounded half-even to an integer
    if q_exp >= 0:
        num, den = n, d << q_exp
    else:
        num, den = n << (-q_exp), d
    m, r = divmod(num, den)
    twice = 2 * r
    if twice > den or (twice == den and (m & 1)):
        m += 1
    # m may have carried into the next binade (2^53): still exact as a float
    if m == 0:
        return math.copysign(0.0, sign)
    # overflow check
    val_exp = q_exp + m.bit_length() - 1
    if val_exp > 1023:
        return sign * math.inf
    return sign * math.ldexp(float(m), q_exp)


def ordinal(x: float) -> int:
    """Monotone integer index of a non-NaN binary64 value; +0 and -0 both map to 0."""
    if math.isnan(x):
        raise ValueError("NaN has no ordinal")
    b = to_bits(x)
    if b >> 63:
        return -(b & 0x7FFFFFFFFFFFFFFF)
    return b


def from_ordinal(k: int) -> float:
    if k >= 0:
        return from_bits(k)
    return from_bits((-k) | (1 << 63))


ORD_MAX_FINITE = ordinal(MAX_FINITE)


def ulp_distance(a: float, b: float) -> int | None:
    """Number of binary64 steps between a and b (signed zeros equal). None if either is NaN."""
    if math.isnan(a) or math.isnan(b):
        return None
    return abs(ordinal(a) - ordinal(b))


def bits_error(y: float, y_ref: float, fail_bits: float = 64.0) -> float:
    """b = log2(1 + ULPdistance). A NaN candidate output, or an infinite output against a finite reference, scores fail_bits."""
    if math.isnan(y) or (math.isinf(y) and not math.isinf(y_ref)):
        return fail_bits
    d = ulp_distance(y, y_ref)
    assert d is not None
    return math.log2(1 + d)


def next_up(x: float) -> float:
    return math.nextafter(x, math.inf)


def next_down(x: float) -> float:
    return math.nextafter(x, -math.inf)
