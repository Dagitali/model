<!--
README.md
model/docs/discovery

Copyright © 2026 Dagitali LLC.  All rights reserved.

Candidate generation, refutation, and discovery history.

Maintainer Notes
- Keep generated candidates separate from proved facts.
-->

# Discovery

Start in the extracted MODEL directory and run `uv sync`.  The examples use local data and
deterministic candidate generation.  Discovery never appends a theorem, premise, or fact to your
ontology.

To learn rules from examples and answer follow-up questions, see [interactive learning].

- [Replay a Refutation](#replay-a-refutation)
- [Select the Search](#select-the-search)
- [Read the Evidence](#read-the-evidence)
- [Sequence Discovery](#sequence-discovery)
- [Query Historical Discoveries](#query-historical-discoveries)

## Replay a Refutation

```sh
uv run model discover examples/discovery/initial.model --prove --explain
uv run model refute examples/discovery/geometry.model --explain
```

The [first revision] has one rectangle, a square tile.  Every observed rectangle is square.  The
ontology allows other rectangles, so the first-order result for the converse is UNKNOWN.

The [second revision] adds a rectangular panel of width 4 and
height 3.  The equal-sides rule gives every square of width 4 a height of 4.  Height is functional.
Calling the panel a square would therefore force 3 = 4.  MODEL checks that the universal statement
is impossible, then checks that this particular panel violates it.  Removing the rule would leave a
missing classification and would no longer justify the refutation.

The same example verifies that being a square is equivalent to being both a rectangle and a rhombus.
The forward direction uses two hierarchy edges.  The reverse uses the explicit intersection axiom.
Remove that axiom to see why a shared subclass alone is insufficient.

## Select the Search

```yaml
discover:
  scope: Quadrilateral
  relationships:
    - implication
    - equivalence
    - inheritance
    - symmetry
    - transitivity
conjectures:
  rectangle_is_square:
    statement: ∀ ?shape. Rectangle(?shape) ⇒ Square(?shape)
    strategy: automatic
```

Use these sections in an ontology that defines the referenced symbols.  Scope
includes a local class and its descendants through single-premise class implications.  Omitting
scope includes all local classes.  Scope alone selects implication and equivalence.  The generator
considers ordered class pairs, unordered equivalences, and intersections of two direct parents of a
common child.  Inheritance restricts the search to reachable ancestors.  When both implication and
inheritance are selected, a single row carries the inheritance flag.  [Connections] tests symmetry
and transitivity for local binary relations with the same domain and range inside the scope.

Named conjectures accept closed first-order formulas and the optional `automatic` strategy.  MODEL
compares parsed formulas by structure, ignoring the spelling of bound variables.  The conjecture
above matches the generated implication with `?x` in place of `?shape`.  The single result carries
the name `rectangle_is_square` and the observed support.  In the second revision, one of the two
observed rectangles is a square.  Naming the same formula twice is an error.

Each plan allows up to 500 distinct logical goals.  With implication alone, 22 classes generate 462
ordered implications.  Naming one of those implications still leaves room for 38 additional goals.
Narrow the scope or select fewer kinds for larger ontologies.

```sh
uv run model discover examples/discovery/geometry.model --ask 'What relationships can you discover between squares, rectangles, rhombuses and parallelograms?'
uv run model discover examples/discovery/relations.model --prove --json
```

The English template accepts “between” or “among” and requires at least two distinct classes in the
plan’s scope.  Names match without regard to case and may have an added `s` or `es`.  It checks only
candidates whose class list is contained in the selection.  Unknown and ambiguous names produce
errors.  Use `--json` for structured output.  The Python equivalent is
`modellang_core.discover(source, question=question)`.  Without a question, proof checking defaults
to off.  Pass `prove=True` to check all candidates in the plan.

## Read the Evidence

The table describes logical goals.  For a polynomial linked to a recurrence, see
[Sequence Discovery](#sequence-discovery).

| Status | Meaning |
| --- | --- |
| PROPOSED | An unchecked candidate lacks full observational support or has no observations. |
| SUPPORTED | At least one case was observed and every observed case matches. |
| REDUNDANT | A direct single-premise class implication is already present. |
| PROVED | Adding the negated statement to consistent premises is unsatisfiable. |
| REFUTED | Adding the statement itself to consistent premises is unsatisfiable. |
| UNKNOWN | Both outcomes remain possible, or the solver could not decide. |

`discover` and `conjecture` generate candidates.  Add `--prove` to check logical claims with the
existing Z3 prover.  `refute` performs these checks and displays refutations only.  `--explain`
shows evidence and solver dependencies where available.  Named counterexamples are sought for
single-variable universal statements.  A general refutation can succeed without a named witness.
Solver timeouts can affect results, and different valid premise sets may be reported.

Observations come from the Horn closure of the revision.  For implication, trials are known members
of the antecedent and support counts those also in the consequent.  Equivalence compares
intersection to union.  Symmetry counts reversed edges and transitivity counts completed two-edge
paths.  Confidence is the exact support-to-trials fraction, undefined for zero trials.  Arbitrary
named formulas without a matching generator have no sample statistic.  Proof checks use the linked
first-order premises separately.  A confidence of one alone cannot establish a universal claim.

## Sequence Discovery

```sh
uv run model conjecture examples/discovery/sequences.model --explain
```

[Triangular numbers] start at index 1.  The seven supplied terms have constant second difference 1.
The inferred recurrence adds n to the preceding term, and the polynomial is n(n + 1)/2.  Both
predict 36.  All three patterns remain SUPPORTED even with `--prove`.  Infinitely many continuations
fit a finite prefix.  The [induction example] supplies a base case and recurrence for the same
sequence.  Run `uv run model discover examples/induction/triangular.model --prove --explain` to see
the polynomial proved by induction while the other two patterns remain SUPPORTED.

The following recurrence fits the same seven terms but gives 756 at index 8, where the polynomial
predicts 36.  MODEL reports REFUTED with this counterexample.  An open induction step alone leaves
the result UNKNOWN.

```sh
uv run model refute examples/induction/divergent.model --explain
```

Provide at least two integers under each named sequence's `values`.  The optional
`discover.sequences` mapping selects sequences and methods.  By default all three methods run.
Finite differences require at least two identical entries across a constant level, up to degree six.
Recurrences include polynomial increments, geometric ratios, and sums of two preceding terms.
Unsupported patterns produce no rows.

## Query Historical Discoveries

```sh
uv run model db query examples/discovery/examples.modeldb 'DISCOVER CONJECTURES FROM Geometry AS OF 1'
uv run model db query examples/discovery/examples.modeldb 'DISCOVER CONJECTURES FROM Geometry'
uv run model db query examples/discovery/examples.modeldb 'DISCOVER IMPLICATIONS FROM Geometry WHERE confidence >= 0.95 ORDER BY support DESC'
uv run model db query examples/discovery/examples.modeldb 'DISCOVER ALL FROM Patterns'
```

Database import runs formal checks for the entry plan and stores the results in the same transaction
as the ontology revision.  Results include observations, statements, attempts, supporting premise
labels, and available witnesses.  Queries identify the revision and recording time.  JSON exports
include discoveries.  Reverting copies the original evidence into a new revision.

Select ALL, CONJECTURES (explicitly named claims), IMPLICATIONS, EQUIVALENCES, INHERITANCE,
SYMMETRY, or TRANSITIVITY.  Optional clauses in order are AS OF revision, WHERE confidence >=
decimal, ORDER BY support or confidence with ASC or DESC, and LIMIT count.  Both planning and
execution accept limits from 1 to 1,000,000.  For example, `LIMIT 2` requests at most two
discoveries.  Ordering defaults to ascending.  Rows with an undefined sort key come last in either
direction.  A confidence threshold excludes undefined confidence values.  A threshold of 0.95 can
still return UNKNOWN claims.

[second revision]: ../../examples/discovery/geometry.model
[first revision]: ../../examples/discovery/initial.model
[Connections]: ../../examples/discovery/relations.model
[Triangular numbers]: ../../examples/discovery/sequences.model
[induction example]: ../../examples/induction/triangular.model
[interactive learning]: learning.md
