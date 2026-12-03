# PrecisionPatch semantics specification (spec v0.1, draft for design lock)

Status: **draft**, implemented in `src/precisionpatch/` at verifier version `pp-verifier-0.4` (0.3 → 0.4 on 2026-12-02 from pilot-003 evidence on pinned train tasks: associative-commutative normal form for `+`/`*`, division distribution and factor cancellation rules. 0.2 → 0.3 on 2026-12-02 after the independent review: disagreement only where the original is defined, special points filtered at full precision, exact overflow thresholds, rule search at the certifier's 128-bit precision, `not_parsed` status). Earlier: `pp-verifier-0.2` (0.1 → 0.2 on 2026-12-02: rules for (A+B)−(A−C)-type cancellation, sqrt of products, x+x; non-negative square enclosure; box bisection up to 16 pieces per variable for side conditions — all from train/dev pilot evidence, before any lock). Every rule below
has a test in `tests/` unless marked *(no test yet)*.

## 1. Programs

A task program is an `if`-tree over 1–2 binary64 variables.

- **Guards** compare one variable with one constant from the task's constant table: `(< x c)`, `<=`, `>`, `>=`.
  Guards are evaluated **once, in binary64, on the original program**: the input `x` (a binary64 value) is
  compared with the binary64 literal of the constant. The branch ID (`b0`, `b1`, … in left-to-right leaf order)
  chosen this way is used for the original, every candidate and the reference. The high-precision side never
  re-evaluates a guard. (`tests/test_semantics.py::test_guard_is_decided_in_binary64_and_fixed`)
- **Branch bodies** are straight-line expressions over `+ - * / neg fabs sqrt log exp log1p expm1`, variables
  and constant references. Limits: at most 64 nodes, depth 16, 2000 characters of candidate text.
- Out of scope in v0.1 (refused by the grammar, never approximated): loops, arrays, `pow`, trigonometric
  functions, `cbrt`, `hypot`, `fma`, named constants (`PI`, `E`), comparisons other than variable-vs-constant,
  non-box preconditions, more than 3 variables (proposal; the original plan said 1–2 in principle).

## 2. What a candidate may change

A candidate is `{branch ID: new body}`. It cannot contain `if`, `let`, new variables or new numeric literals
other than integers in [-16, 16] (exact). Guards, branch IDs, the constant table and the input domain are not
part of the candidate, so they cannot change. Model text is parsed by a restricted s-expression reader; it is
never passed to `eval` or executed.

## 3. Values: inputs vs constants

- **Inputs** are binary64 values, stored as C99 hex floats (`float.hex`), lifted exactly to rationals
  (`float.as_integer_ratio`). A decimal string is never the ideal input.
- **Constants** have a kind:
  - `decimal-real`: the ideal value is the exact rational of the decimal spelling (`0.1` ↦ 1/10);
  - `rational-real`: `p/q`;
  - `binary64`: the exact value of a given binary64 (hex);
  - `int`: small integers introduced by candidates.
  The binary64 program uses the RN-even rounding of the ideal value (what a compiler stores for the literal).
  (`test_binary64_input_point_one_differs_from_decimal_constant_point_one`)
- Two constants are the same constant iff their exact values are equal (so a table constant spelled `1` and the
  integer literal `1` are interchangeable).

## 4. binary64 semantics of the program

- `+ - * / sqrt neg fabs`: IEEE 754 binary64, round-to-nearest ties-to-even, one rounding per operation, no FMA
  contraction, gradual underflow, overflow to ±inf. Invalid operations (sqrt of a negative, 0/0, …) give NaN.
  Implemented with CPython floats (x86-64 SSE2 / arm64; no x87, no fast-math).
- `log exp log1p expm1`: **correctly rounded** (RN-even of the exact real result), computed with certified arb
  enclosures. Measured on this machine (macOS 27, arm64; `analysis/libm_vs_cr.py` → `analysis/libm_vs_cr.json`):
  the system libm differs from correct rounding on 6 of 3000 random `exp` and 2 of 3000 `expm1` inputs, 0 for
  `log`/`log1p`; each difference is ≤ 1 ulp. Choosing correct rounding makes the
  evaluation identical on every platform; a `libm=True` mode exists for a sensitivity check.
- Signed zeros are treated as equal (v0.1 does not promise zero-sign preservation); NaN payloads are not
  tracked.

## 5. Meaning that must be preserved

For each branch `b`, the candidate body must be **defined and equal, as a real-valued function, to the
original body at every point of the branch's input set where the original body is defined**. Bit equality with
the original binary64 output is not required: improving accuracy means changing the bits.

The branch's input set is the task box intersected with the guard path. For analysis a closed box is used
(a superset, which is sound for "for all" conditions).

## 6. Reference values (oracle)

For an input `x` in branch `b`, the reference is the RN-even binary64 rounding of the exact real value of the
**original** branch body at the exactly lifted `x` and the exact constants.

- Computed with arb ball arithmetic (python-flint 0.7.1) at 128, 256, 512, 1024, 2048, 4096 bits.
- `certified_rounding`: the whole enclosing ball rounds to one binary64 value (both endpoints are rounded
  exactly with rational arithmetic). Only these points enter the primary metric.
- `precision_stable`: not certified at 4096 bits, but two independent mpmath evaluations (300 and 1300 digits)
  and the last arb midpoint round to the same value. Reported separately, never mixed into the primary metric.
- `unresolved`: neither. Counted and reported.
- `undefined`: the exact real expression is undefined (sqrt of a negative real, log of a non-positive real,
  division by an exact zero).
- `overflow`: the exact result is finite but rounds to ±inf.

## 7. Input classes and the scored cohort

1. Not defined by the original mathematical specification → excluded (`undefined`).
2. Ideal result defined but not finite in binary64 → excluded (`overflow_ref`).
3. Ideal result finite, candidate gives NaN/inf/exception → **counted against the candidate** (64 bits, and in
   `new_nonfinite_count`), never dropped.
4. Correct rounding gives zero (underflow) → kept; the reference is 0.

The primary cohort of a task = inputs of class "defined, certified reference, finite reference, finite
original binary64 output". It is computed from the original program only, before any candidate exists, and is
shared by all methods. Inputs where the original is non-finite are a separate (not yet used) cohort.
Exclusion counts per reason are stored with each cohort.

## 8. Sampling, probe and audit

Inputs are drawn per variable over binary64 **ordinals** inside the box (uniform over representable values,
like Herbie), in four strata with fixed shares: regular 62.5 %, boundary 12.5 % (offsets < 2^k ulp, k uniform
in 0..20, around domain ends and guard constants), near-zero 12.5 % (within 2^22 ulp of 0 or of the bound
closest to 0), extreme 12.5 % (within 2^22 ulp of the bound with the largest magnitude). A stratum that cannot
be filled is topped up from `regular` and the shortfall is recorded. Probe (selection, default 256) and audit
(evaluation, default 4096) use different seeds and are disjoint.

## 9. Semantic status of a candidate

| status | meaning |
|---|---|
| `certified` | a chain of sound rewrite rules (`rules.py`) derives the candidate from the original body; every side condition proved by interval analysis on the branch box. The record stores the rule chain and verifier version. |
| `rejected` | at a probe input or a fixed special input (0, ±1, ±min subnormal, box ends, guard constants and neighbours) where the original is defined, exact (arb) evaluation proves the candidate's real value differs, or proves the candidate undefined. This is a proof of non-equivalence. Points where the original is undefined never count. |
| `numerically_checked` | no derivation found; exact values agree at all those inputs. Not a proof. |
| `unresolved` | no derivation; exact comparison undecided. |
| `unchanged` | the candidate keeps every branch. |
| `not_parsed` | the output is not valid JSON of the contract or not a valid restricted expression. |

A symbolic difference that simplifies to zero is never used as a domain proof. A failure to certify (e.g. a
Herbie output outside the rule set) is not counted as an error.

## 10. Error metric

`b(x) = log2(1 + ULPdistance(y(x), y_ref(x)))`, with ULP distance on binary64 ordinals (−0 and +0 both 0; the
distance across zero counts every representable value). A NaN output, or ±inf against a finite reference, scores
64 bits. Per task: mean, nearest-rank 95th percentile, maximum observed (not a bound), per-stratum means,
non-finite count.

## 11. Known limitations of v0.1

- The rule set is small (≈50 rules); correct rewrites outside it become `numerically_checked` or `unresolved`.
- Interval analysis is naive (dependency problem), so some true side conditions cannot be proved (conservative).
- Correctly rounded semantics for transcendental functions is a modelling choice: real deployments with a
  non-correctly-rounded libm can differ by ≤ 1 ulp per call.
- No guarantee about ±0 or NaN payloads.
