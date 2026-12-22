<!--
ALGEBRA.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Algebraic reasoning and proof examples.

Maintainer Notes
- Check polynomial examples against the supported algebraic fragment.
-->

# MODEL 0.6 • Algebra and Proof Construction

Install the dependencies as described in README.md.  The standard library handles concrete integer
operations.  SymPy processes symbolic polynomials.  Z3 checks the logical obligations.  The
interpreter reads expressions through the MODEL grammar.  It does not execute Python text in an
ontology.

- [An Algebra Experiment](#an-algebra-experiment)
- [Integer Operations](#integer-operations)
- [Writing Proofs](#writing-proofs)
- [Test the Reasoning](#test-the-reasoning)
- [Compatibility](#compatibility)

## An Algebra Experiment

```text
ontology: Roots
version: 0.6

symbols:
  x: Real
  n: Integer

algebra:
  expanded: expand((x - 2) * (x - 3))
  factored: factor(x^2 - 5*x + 6)
  combined: simplify(3*x + x - 2*x)
  roots: solve(x^2 - 5*x + 6 = 0, x)
  interval: solve(x^2 - 5*x + 6 ≤ 0, x)
  real: solve(x^2 = 2, x)
  integer: solve(n^2 = 2, n)
```

Run this as a .model file.  The first equation has roots 2 and 3.  The inequality includes both
endpoints.  Change ≤ to < and the solution becomes the open interval (2, 3).  Compare the two
square-root problems.  The real domain admits two solutions while the integer domain admits none.

| Feature | Meaning |
| --- | --- |
| symbols | Module-local algebraic indeterminates. Use Natural, Integer, Rational or Real, or ℕ, ℤ, ℚ or ℝ. Naturals include zero. |
| expand, simplify, factor | Transform polynomials in one or more symbols with exact rational coefficients. MODEL compares the expanded difference to zero before displaying the result. |
| solve | Solve a univariate polynomial comparison over the selected symbol's domain. Use =, ≠, <, ≤, > or ≥. |
| algebra | Named output calculations. Refer to declared symbols and numeric constants. Output labels are not variables or logical premises. |

Use explicit multiplication.  Polynomial powers must have integer exponents from 0 through 100.
Division requires a nonzero constant.  Keep expressions small because expansion may generate many
terms.  The solver can return exact radicals and symbolic sets.  Interval(a,b) is closed,
Interval.open(a,b) excludes both endpoints, and EmptySet has no members.  Solving an equation uses
SymPy.  For a separately checked identity, put a quantified statement under theorems, as in
examples/algebra/polynomials.model.

## Integer Operations

```text
ontology: Clock
version: 0.6

evaluate:
  hour: mod(10 + 5, 12)
  before_zero: mod(-1, 12)
  common_factor: gcf(48, 180)
  common_multiple: lcm(48, 180)

theorems:
  clock: congruent(15, 3, 12)
  common: divides(12, 48) ∧ divides(12, 180)
  repeated: ∀ ?n: Integer. congruent(?n + 12, ?n, 12)
```

- gcf and gcd are synonyms.  GCF and LCM take at least two concrete integers and return nonnegative
  results.  The all-zero GCF and an LCM with any zero argument are zero.
- divides(d,n) means n = d·k for some integer k.  This convention makes divides(0,0) true and
  divides(0,5) false.
- mod(n,m) returns the unique residue from 0 through m − 1. congruent(a,b,m) checks whether m
  divides a − b.  Both require a positive constant integer modulus.
- Use these operations in evaluate or mathematical formulas.  Divisibility and modular operations
  accept integer quantified variables.  GCF and LCM require concrete values.

## Writing Proofs

Give a single-line formula lemma or theorem a matching entry under strategies.  Optional steps are
propositions to be checked in order.

```text
ontology: Consecutive
version: 0.6

theorems:
  even: ∀ ?n: Natural. divides(2, ?n * (?n + 1))

strategies:
  even:
    method: induction
    steps:
      - (?n + 1) * (?n + 2) = ?n * (?n + 1) + 2 * (?n + 1)
      - divides(2, 2 * (?n + 1))
      - divides(2, ?n * (?n + 1) + 2 * (?n + 1))
```

Write `even: induction` instead of the nested method and steps when no intermediate claims are
needed.  Without a strategy, the 0.4 entailment check applies.

| Method | What MODEL checks |
| --- | --- |
| direct | For P ⇒ Q, assume P locally and establish Q. Otherwise establish the claim directly. |
| contradiction | Assume the negated goal locally and establish that no assignment satisfies the assumptions. |
| contraposition | For P ⇒ Q, assume ¬Q and establish ¬P. |
| induction | Establish P(0), then establish P(n+1) for an arbitrary n ≥ 0 given P(n). |

Induction uses the natural numbers beginning at zero.  The base case must succeed before the
induction hypothesis becomes available.  For the example, the product at the next step differs from
the current product by 2(n+1), an even number.  Thus adding it preserves evenness.  The interpreter
applies the induction principle after Z3 establishes both obligations.

Use an outer universal binder over Natural, Integer or Real for user-written steps.  A step can
reference that bound variable.  Induction requires Natural.  The other methods also support
automatic checks without intermediate steps.  Contraposition requires an implication.  A strategy
attaches to a named formula goal in the current module.  Algebra symbols such as x do not bind
logical variables such as ?x.  Keep algebra calculations and proof variables separate.

Local assumptions and intermediate facts are removed at the end of each attempt.  Only a successful
lemma is added to the subsequent theory.  Each checked line reports the obligation discharged by Z3.
MODEL does not expose the solver's internal proof or produce an independently replayable proof
certificate.  In a contradiction argument, a solver may establish inconsistency immediately.

## Test the Reasoning

1. Change the induction claim to ∀ ?n: Natural.  ?n > 0.  The base case fails.
2. Change the claim to ∀ ?n: Natural.  ?n = 0 and remove the explicit steps.  The base succeeds and
   the successor case fails.
3. Restore the original claim but replace the first step with ?n = 1.  MODEL rejects the supplied
   argument even though the claim is true.
4. In the divisibility example compare the contrapositive of an implication with its converse.
   Reversing an implication need not preserve truth.

PROVED means the plan succeeded.  A failed obligation is marked NOT ESTABLISHED or INCONCLUSIVE.  If
the premises entail the negation of the original goal, the result is REFUTED.  Otherwise a failed
plan is UNPROVED.  The run command returns exit code 1 for unsuccessful proofs and 2 for invalid
input.  The check command validates declarations, plan shapes and premise consistency without
attempting the proof steps.

## Compatibility

Use version 0.6 for these features.  Imports can reference typed versions 0.3 through 0.6.
Calculations and strategies are local to the entry module.  Native formatting preserves their
blocks.  The interpreter also continues to run 0.1–0.5 files.  Controlled English remains limited to
its existing sentence templates.  The examples are intended for small trusted inputs.
