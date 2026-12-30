<!--
fuzzy.md
model/docs/logic

Copyright © 2026 Dagitali LLC.  All rights reserved.

Fuzzy logic and graded membership examples.

Maintainer Notes
- Preserve the stated membership values when updating conclusions.
-->

# Fuzzy Logic and Graded Membership

- [Calculate a Membership Grade](#calculate-a-membership-grade)
- [Try It](#try-it)
- [Define a Set](#define-a-set)
- [Combine Grades](#combine-grades)
- [Membership and Probability](#membership-and-probability)

## Calculate a Membership Grade

How well does a reading of 24°C fit the description “warm”?  In this example warmth peaks at 20°C
and falls linearly to zero at 30°C.  At 24°C, six of those ten degrees remain, so the grade is 6/10
or 3/5.

```model
ontology: Comfort
version: 1
fuzzy:
  Warm: triangle(10, 20, 30)
  Hot: rising(20, 30)
  Quiet:
    Library: 9/10
    Cafe: 1/2
evaluate:
  overlap: degree(Warm and Hot, 24)
prove:
  - degree(Warm, 24) = 3/5
  - degree(Warm and Hot, 24) = 2/5
  - degree(Quiet, Cafe) >= 1/2
```

## Try It

From the repository root, use the [complete example].

```sh
model fuzzy --help
model fuzzy report examples/math/fuzzy.model
model fuzzy degree examples/math/fuzzy.model 'Warm and not Hot' at 24
model fuzzy cut examples/math/fuzzy.model Warm at 1/2
model prove examples/math/fuzzy.model
```

The inclusive alpha cut returns every input whose grade is at least the threshold.  Here the answer
is [15, 25], including both endpoints.  At 1 the interval shrinks to [20, 20].  At 0 every real
input qualifies.  A cut on a rising or falling shoulder can extend to infinity.  A table cut lists
matching identifiers in sorted order.  Use one named set per cut.

At 24°C, `Warm and not Hot` has grade 3/5.  The [complete example] contains nine membership proofs
and one probability proof.  To replay the [REPL example] with its sets loaded, run

```sh
model repl examples/math/fuzzy.model < examples/repl/fuzzy.repl
```

For an interactive session, run `model`, enter `:help fuzzy`, then
`:load examples/math/fuzzy.model`, and try `:fuzzy degree Warm and Hot at 24`.

## Define a Set

| Definition | Membership |
| --- | --- |
| `rising(a, b)` | Zero through a, then rises to one at b and stays there |
| `falling(a, b)` | One through a, then falls to zero at b and stays there |
| `triangle(a, b, c)` | Zero at a, one at b, zero at c |
| `trapezoid(a, b, c, d)` | Zero at a, one from b through c, zero at d |
| Indented table | One explicit grade per named member |

Numeric shapes interpolate linearly between strictly increasing breakpoints.  Triangles and
trapezoids are zero beyond their endpoints.  Use integers, decimals, or fractions for exact
arithmetic.  Grades and thresholds must lie in [0, 1].  Every set in an expression receives the same
input.  An absent table entry is an error.  For example, replace `Cafe` with `Home` in the proof of
`degree(Quiet, Cafe) >= 1/2`.  Running `model lint FILE --json` reports `E001` on the proof bullet
with the message `unlisted fuzzy member Home`.  A grade of zero requires an explicit table entry.

## Combine Grades

| Operator in precedence order | Calculation |
| --- | --- |
| `not` or `¬` | 1 − x |
| `and` or `∧` | min(x, y) |
| `or` or `∨` | max(x, y) |

Parentheses override precedence.  At 24°C the grade for Hot is 2/5, so the conjunction takes the
smaller grade, 2/5.  The disjunction takes 3/5.  Compare grades in `prove` to obtain a verdict for
that input.  A single comparison does not prove an identity for all inputs.

## Membership and Probability

In the complete example, `degree(Warm, 24)` measures how well a known temperature fits the set.
Separately, `probability(Warm)` sums weights of worlds where the forecast event holds, giving 1/4.
The two names can coexist.  MODEL rejects expressions mixing these calculations.  See [Probability].

This release supports native `.model` syntax and the fixed operators above.  Controlled-English
`roundtrip` does not handle fuzzy expressions.

[complete example]: ../../examples/math/fuzzy.model
[REPL example]: ../../examples/repl/fuzzy.repl
[Probability]: ../math/probability.md
