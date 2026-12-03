"""Property check of rule soundness: at random points of a box where the left side is defined and the side
conditions hold, the right side is defined and has the same exact real value (arb enclosures overlap)."""
import random

import pytest

from precisionpatch import fp64
from precisionpatch.evaluate import real_values_disagree, reference
from precisionpatch.expr import ConstBuilder, read_sexprs, sexpr_to_body
from precisionpatch.rules import Box, check_cond, rules_at
from fractions import Fraction

SEEDS = [
    "(- (sqrt (+ x 1)) (sqrt y))", "(- (sqrt x) y)", "(- y (sqrt x))", "(- (exp x) 1)", "(- 1 (exp x))",
    "(log (+ 1 x))", "(log (- 1 x))", "(- (log x) (log y))", "(+ (log x) (log y))", "(log (/ x y))",
    "(log (* x y))", "(log (exp x))", "(exp (log x))", "(* (exp x) (exp y))", "(/ (exp x) (exp y))",
    "(- (/ x y) (/ y x))", "(+ (/ x y) (/ 1 x))", "(- (* x x) (* y y))", "(+ (* x y) (* x 1))",
    "(* x (+ y 1))", "(sqrt (* x x))", "(/ (* x y) y)", "(/ (/ x y) x)", "(- (+ x y) x)", "(- (- x y) x)",
    "(- x (- x y))", "(- (log (+ x y)) (log x))", "(log1p (expm1 x))", "(exp (- x))", "(/ 1 (exp x))",
    "(/ 1 (/ x y))", "(* x 1)", "(/ x 1)", "(+ x 0)", "(- 0 x)",
    "(- (+ 1 x) (- 1 x))", "(- (- 1 x) (+ 1 y))", "(- (- x y) (- x 1))", "(sqrt (* y (* x x)))", "(+ x x)",
    "(/ (+ x y) y)", "(/ (- x y) y)", "(/ y (* x y))", "(/ y (* y x))",
]


@pytest.mark.parametrize("src", SEEDS)
def test_rule_soundness_on_random_points(src):
    cb = ConstBuilder()
    e = sexpr_to_body(read_sexprs(src)[0], {"x", "y"}, cb)
    t = cb.table()
    rng = random.Random(src)
    for lo, hi in [(Fraction(-4), Fraction(4)), (Fraction(1, 8), Fraction(16)), (Fraction(-50), Fraction(-1, 2))]:
        box = {"x": (lo, hi), "y": (Fraction(1, 4), Fraction(9))}
        env_box = Box(box).env()
        for name, rhs, conds in rules_at(e, t):
            if not all(check_cond(k, c, env_box, t) for k, c in conds):
                continue
            for _ in range(40):
                env = {v: fp64.round_fraction(box[v][0] + (box[v][1] - box[v][0]) * Fraction(rng.random()))
                       for v in ("x", "y")}
                if reference(e, env, t, max_prec=256).status == "undefined":
                    continue
                assert real_values_disagree(e, rhs, env, t) is not True, (src, name, env)


def test_ac_canonical_form_equates_reassociations_only():
    from precisionpatch.rules import canon
    from precisionpatch.expr import ConstTable
    t = ConstTable(())
    rd = lambda s: sexpr_to_body(read_sexprs(s)[0], {"x", "y", "z"}, None, table=t)
    assert canon(rd("(* (* x 2) (* y x))"), t) == canon(rd("(* 2 (* (* y x) x))"), t)
    assert canon(rd("(+ x (+ y z))"), t) == canon(rd("(+ (+ z x) y)"), t)
    assert canon(rd("(- x (- y z))"), t) != canon(rd("(- (- x y) z)"), t)       # - is not associative
    assert canon(rd("(* x (+ y z))"), t) != canon(rd("(+ (* x y) (* x z))"), t)  # distribution is a rule, not free
