"""Known-answer checks for the binary64 semantics, the reference oracle and the error metric."""
import math
import random
from fractions import Fraction

import pytest

from precisionpatch import fp64
from precisionpatch.evaluate import eval_b64, reference, select_branch
from precisionpatch.expr import Const, ConstTable, Constant, Op, Var
from precisionpatch.util import task_from_fpcore

T0 = ConstTable(())


def test_round_fraction_matches_cpython_float():
    rng = random.Random(1)
    for _ in range(20000):
        n = rng.getrandbits(rng.randint(1, 200)) * rng.choice([1, -1])
        d = rng.getrandbits(rng.randint(1, 200)) or 1
        q = Fraction(n, d)
        try:
            f = float(q)
        except OverflowError:
            f = math.copysign(math.inf, q)
        assert fp64.round_fraction(q) == f


def test_round_fraction_ties_subnormals_overflow():
    tiny = fp64.MIN_SUBNORMAL
    assert fp64.round_fraction(Fraction(1, 2 ** 1075)) == 0.0          # exactly half of tiny: tie to even (0)
    assert fp64.round_fraction(Fraction(3, 2 ** 1076)) == tiny          # 0.75 tiny -> tiny
    assert fp64.round_fraction(Fraction(3, 2 ** 1075)) == 2 * tiny      # 1.5 tiny: tie to even (2 tiny)
    assert fp64.round_fraction(Fraction(2) ** 1024) == math.inf
    assert fp64.round_fraction(-fp64.exact(fp64.MAX_FINITE)) == -fp64.MAX_FINITE


def test_binary64_input_point_one_differs_from_decimal_constant_point_one():
    """0.1 as a binary64 input is not the real number 1/10; a decimal-real constant 0.1 is exactly 1/10."""
    x = 0.1
    assert fp64.exact(x) != Fraction(1, 10)
    c = Constant.make("c0", "decimal-real", "0.1")
    assert c.exact == Fraction(1, 10)
    assert c.b64 == 0.1
    b = Constant.make("c1", "binary64", (0.1).hex())
    assert b.exact == fp64.exact(0.1)
    # real (x - c0) at the binary64 input 0.1 is tiny but non-zero: exactly 0.1_b64 - 1/10
    t = ConstTable((c,))
    r = reference(Op("-", (Var("x"), Const("c0"))), {"x": 0.1}, t)
    assert r.status == "certified_rounding"
    assert r.value == fp64.round_fraction(fp64.exact(0.1) - Fraction(1, 10)) != 0.0
    # while binary64 evaluation gives exactly 0
    assert eval_b64(Op("-", (Var("x"), Const("c0"))), {"x": 0.1}, t) == 0.0


def test_ulp_metric_signed_zero_and_order():
    assert fp64.ulp_distance(0.0, -0.0) == 0
    assert fp64.ulp_distance(fp64.MIN_SUBNORMAL, -fp64.MIN_SUBNORMAL) == 2
    assert fp64.ulp_distance(1.0, fp64.next_up(1.0)) == 1
    assert fp64.bits_error(1.0, 1.0) == 0.0
    assert fp64.bits_error(fp64.next_up(1.0), 1.0) == 1.0
    assert fp64.bits_error(math.nan, 1.0) == 64.0
    assert fp64.bits_error(math.inf, 1.0) == 64.0
    assert fp64.ulp_distance(-1.0, 1.0) == 2 * fp64.ordinal(1.0)


@pytest.mark.parametrize("op,f", [("exp", math.exp), ("log", math.log), ("log1p", math.log1p), ("expm1", math.expm1)])
def test_correctly_rounded_transcendentals_are_within_one_ulp_of_libm(op, f):
    rng = random.Random(op)
    for _ in range(500):
        x = rng.uniform(-700, 700) if op in ("exp", "expm1") else math.exp(rng.uniform(-600, 600))
        cr = eval_b64(Op(op, (Var("x"),)), {"x": x}, T0)
        assert fp64.ulp_distance(cr, f(x)) <= 1


def test_reference_known_exact_values():
    t = task_from_fpcore("(FPCore (x) :pre (<= 0 x 1) (- (sqrt (+ x 1)) 1))")
    body = t.body
    r = reference(body, {"x": 1e-10}, t.table)
    assert r.status == "certified_rounding" and r.value == 4.999999999875e-11
    assert eval_b64(body, {"x": 1e-10}, t.table) != r.value            # cancellation in binary64
    assert reference(body, {"x": 3.0}, t.table).value == 1.0
    assert reference(body, {"x": -2.0}, t.table).status == "undefined"


def test_overflow_reference_is_classified():
    t = task_from_fpcore("(FPCore (x) :pre (<= 0 x 1000) (exp x))")
    assert reference(t.body, {"x": 800.0}, t.table).status == "overflow"


def test_guard_is_decided_in_binary64_and_fixed():
    # guard constant 0.1 compares against the binary64 literal 0.1, not the real 1/10
    t = task_from_fpcore("(FPCore (x) :pre (<= -1 x 1) (if (< x 0.1) (- x) x))")
    b_at, _ = select_branch(t.body, {"x": 0.1}, t.table)
    b_below, _ = select_branch(t.body, {"x": fp64.next_down(0.1)}, t.table)
    assert b_at == "b1" and b_below == "b0"


def test_round_fraction_subnormal_range_matches_cpython():
    rng = random.Random(7)
    for _ in range(20000):
        e = rng.randint(1020, 1090)
        q = Fraction(rng.getrandbits(60) * rng.choice([1, -1]), 2 ** e)
        assert fp64.round_fraction(q) == float(q)
        if q != 0 and fp64.round_fraction(q) == 0.0:
            assert math.copysign(1.0, fp64.round_fraction(q)) == math.copysign(1.0, float(q))


def test_real_disagreement_only_counts_where_the_original_is_defined():
    from precisionpatch.evaluate import real_values_disagree
    t = ConstTable(())
    sqrt_x = Op("sqrt", (Var("x"),))
    assert real_values_disagree(sqrt_x, Var("x"), {"x": -4.0}, t) is False   # original undefined: outside contract
    assert real_values_disagree(Var("x"), sqrt_x, {"x": -4.0}, t) is True    # candidate undefined where original is defined


def test_reference_of_cancelling_exponentials_is_x_squared_not_zero():
    """e^x - 2 + e^-x = x^2 + O(x^4): a reference of exactly 0 would mean a non-rigorous enclosure (seen with
    mpmath 1.3.0's interval exp at tiny x, fixed by an outward margin in numeric.IvBall)."""
    t = task_from_fpcore("(FPCore (x) (+ (- (exp x) 2) (exp (- x))))")
    x = float.fromhex("0x1.b8e4a2ef33352p-72")
    r = reference(t.body, {"x": x}, t.table)
    assert r.status == "certified_rounding" and r.value == fp64.round_fraction(fp64.exact(x) ** 2)
