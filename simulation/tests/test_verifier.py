"""Verifier: known correct stabilisations certify, known wrong or domain-breaking rewrites are rejected, the
grammar refuses what the contract forbids, and the selector only deploys certified improvements."""
import pytest

from precisionpatch.task import build_cohort
from precisionpatch.util import task_from_fpcore
from precisionpatch.verify import (is_effective, original_bodies, score_points, select, verify_candidate)


def check(fp, cand, n_probe=64, n_audit=256):
    t = task_from_fpcore(fp)
    co = build_cohort(t, n_probe, n_audit, seed=0)
    rec, bodies = verify_candidate(t, co, cand, "test", 0)
    return t, co, rec, bodies


@pytest.mark.parametrize("fp,cand", [
    ("(FPCore (x) :pre (<= 0 x 1) (- (sqrt (+ x 1)) 1))", {"b0": "(/ x (+ (sqrt (+ x 1)) 1))"}),
    ("(FPCore (x) :pre (<= 0 x 1000) (- (sqrt (+ x 1)) (sqrt x)))", {"b0": "(/ 1 (+ (sqrt (+ x 1)) (sqrt x)))"}),
    ("(FPCore (x) :pre (<= -1 x 1) (- (exp x) 1))", {"b0": "(expm1 x)"}),
    ("(FPCore (x) :pre (<= -0.5 x 1) (log (+ 1 x)))", {"b0": "(log1p x)"}),
    ("(FPCore (x) :pre (<= -5 x 5) (sqrt (* x x)))", {"b0": "(fabs x)"}),
    ("(FPCore (x) :pre (<= 1 x 1e6) (- (log (+ x 1)) (log x)))", {"b0": "(log1p (/ 1 x))"}),
])
def test_known_stabilisations_certify_and_improve(fp, cand):
    t, co, rec, bodies = check(fp, cand)
    assert rec.parse_valid and rec.semantic_status == "certified", rec
    o, _ = score_points(original_bodies(t), t, co.audit)
    a, _ = score_points(bodies, t, co.audit)
    assert a.mean_b <= o.mean_b


@pytest.mark.parametrize("fp,cand", [
    ("(FPCore (x) :pre (<= -5 x 5) (sqrt (* x x)))", {"b0": "x"}),                 # wrong for x < 0
    ("(FPCore (x) :pre (<= -5 x 5) x)", {"b0": "(/ (* x x) x)"}),                   # undefined at x = 0
    ("(FPCore (x) :pre (<= 0 x 1) (- (sqrt (+ x 1)) 1))", {"b0": "(/ x 2)"}),        # approximation, not equal
])
def test_wrong_or_domain_breaking_rewrites_are_rejected(fp, cand):
    _, _, rec, _ = check(fp, cand)
    assert rec.parse_valid and rec.semantic_status == "rejected", rec


@pytest.mark.parametrize("cand,frag", [
    ({"b0": "(* x 0.5)"}, "forbidden literal"),            # new / truncated constant
    ({"b0": "(foo x)"}, "unsupported operator"),           # unsupported function
    ({"b0": "(if (< x 1) x x)"}, "not allowed"),           # new branch / guard
    ({"b9": "x"}, "unknown branch"),                       # branch ID that does not exist
    ({"b0": "(+ " * 40 + "x" + " 1)" * 40}, "nodes"),      # oversized AST
    ({"b0": "(+ x y)"}, "unknown symbol"),                 # unknown variable
])
def test_grammar_refusals(cand, frag):
    _, _, rec, _ = check("(FPCore (x) :pre (<= 0 x 1) (- (sqrt (+ x 1)) 1))", cand)
    assert not rec.parse_valid and frag in rec.parse_error


def test_unchanged_candidate_is_classified_and_never_deployed():
    t, co, rec, _ = check("(FPCore (x) :pre (<= 0 x 1) (- (sqrt (+ x 1)) 1))", {})
    assert rec.semantic_status == "unchanged"
    assert select([rec]) is None


def test_guard_cannot_be_edited_and_branches_are_scored_separately():
    fp = "(FPCore (x) :pre (<= -1 x 1) (if (< x 0) (- (exp x) 1) (- (sqrt (+ x 1)) 1)))"
    t, co, rec, bodies = check(fp, {"b0": "(expm1 x)", "b1": "(/ x (+ (sqrt (+ x 1)) 1))"})
    assert rec.semantic_status == "certified" and set(rec.derivation) == {"b0", "b1"}
    assert {p.branch for p in co.audit} == {"b0", "b1"}


def test_selector_prefers_certified_improvement_and_abstains_otherwise():
    t = task_from_fpcore("(FPCore (x) :pre (<= 0 x 1) (- (sqrt (+ x 1)) 1))")
    co = build_cohort(t, 64, 256, seed=0)
    recs = [verify_candidate(t, co, c, "test", i)[0] for i, c in enumerate([
        {"b0": "(/ x 2)"},                                   # rejected though numerically 'better'
        {"b0": "(/ x (+ (sqrt (+ x 1)) 1))"},                # certified improvement
        {},
    ])]
    best = select(recs)
    assert best is not None and best.candidate_index == 1
    only_bad = [verify_candidate(t, co, {"b0": "(/ x 2)"}, "test", 0)[0]]
    assert select(only_bad) is None


def test_probe_and_audit_are_disjoint_and_stratified():
    t = task_from_fpcore("(FPCore (x) :pre (<= 0 x 1) (- (sqrt (+ x 1)) 1))")
    co = build_cohort(t, 256, 4096, seed=0)
    assert len(co.probe) == 256 and len(co.audit) == 4096
    assert not ({p.key() for p in co.probe} & {p.key() for p in co.audit})
    assert {p.stratum for p in co.audit} == {"regular", "boundary", "near_zero", "extreme"}
