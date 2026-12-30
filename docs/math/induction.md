<!--
induction.md
model/docs/math

Copyright © 2026 Dagitali LLC.  All rights reserved.

Inductive reasoning and worked examples.

Maintainer Notes
- Verify the assumptions and conclusions of each induction example.
-->

# Induction

The `induction` section checks equalities for every term of a recurrence or every finite value built
from a set of constructors.  Each named proof has its own definitions.  Its result is a checked
report and does not become a global premise.  The older numeric `strategies` syntax still works.

- [Compare Discovery and Proof](#compare-discovery-and-proof)
- [From Seven Observations to a Theorem](#from-seven-observations-to-a-theorem)
- [Structural Induction](#structural-induction)
- [Inspect Stored Proofs](#inspect-stored-proofs)
- [Scope and Limits](#scope-and-limits)

## Compare Discovery and Proof

Run `uv sync` from the extracted MODEL directory.  Then compare these three commands.

```sh
uv run model discover examples/induction/triangular.model
uv run model discover examples/induction/triangular.model --prove --explain
uv run model prove examples/induction/triangular.model
```

## From Seven Observations to a Theorem

[Triangular numbers] supplies both a prefix and an independent definition.

```model
ontology: Triangular
version: 1
sequences:
  triangular:
    values: [1, 3, 6, 10, 15, 21, 28]
induction:
  triangular_formula:
    sequence: triangular
    start: 1
    base: 1
    step: previous + n + 1
```

Here `previous` means the value at index n.  The step defines the value at n + 1.  Discovery
proposes the polynomial f(n) = n(n + 1)/2.  MODEL checks the supplied terms against the recurrence,
then checks two obligations.

1. At n = 1, the formula gives 1, the declared initial value.
2. For arbitrary n ≥ 1, assume a(n) = f(n).  The recurrence gives a(n + 1) = f(n) + n + 1.
   Subtracting f(n + 1) gives zero after exact expansion.

These cases establish the formula at all indices from 1 onward.  Only the linked polynomial row
receives the proof.  Other discovery rows retain their observational status.  A sequence link
requires start 1, a unique induction definition for that sequence and a selected polynomial
candidate.  Inconsistent samples are input errors.  To supply a formula directly, replace `sequence`
with `formula` and use any nonnegative start index.

[Sum of squares] defines a(0) = 0 and a(n + 1) = a(n) + (n + 1)².  It checks the explicit formula
n(n + 1)(2n + 1)/6.

```sh
uv run model prove examples/induction/squares.model
uv run model prove examples/induction/divergent.model
```

The second command intentionally exits unsuccessfully.  The [altered recurrence] adds the product of
n − k for k from 1 through 6.  It agrees with all seven observations.  The extra term first
contributes 720 at the transition from 7 to 8, giving 756 in place of 36.  A nonzero residual of
degree d has at most d distinct roots, so the checker can locate the first failing transition by
testing at most d + 1 consecutive indices after a successful base check.

## Structural Induction

```sh
uv run model prove examples/induction/trees.model
uv run model prove examples/induction/lists.model
```

[Full binary trees] are built from a leaf or a branch with two subtrees.  Each measure supplies one
equation for every constructor.

```yaml
structures:
  Tree:
    constructors:
      Leaf: []
      Branch: [left, right]
    measures:
      leaves:
        Leaf: 1
        Branch: left.leaves + right.leaves
      branches:
        Leaf: 0
        Branch: left.branches + right.branches + 1
induction:
  leaf_count:
    structure: Tree
    claim: leaves = branches + 1
```

A leaf has one leaf and zero branches.  At a branch, let the two child branch counts be b and c.
The two independent induction hypotheses give b + 1 and c + 1 leaves.  The parent has b + c + 2
leaves and b + c + 1 branches.  This proves the claim for every finite full binary tree.

Each constructor argument denotes a child of the same structure.  Empty child lists are base
constructors.  At least one base is required.  Measure equations may refer only to measures on
immediate children.  Claims compare measures on the current value.  [Lists] illustrates the unary
case.

MODEL subtracts the two sides after substituting the constructor equations and reduces the
polynomial by the child hypotheses over the rationals.  Zero remainder suffices for that case.  When
a case remains open, MODEL checks base values and shallow examples with identical base children for
a concrete refutation.  An open symbolic case alone cannot establish falsity.  A stronger invariant
may be needed.

## Inspect Stored Proofs

```sh
uv run model db induction examples/induction/examples.modeldb Triangular --at 1
uv run model db induction examples/induction/examples.modeldb Triangular
uv run model db induction examples/induction/examples.modeldb Trees
```

Revision 1 contains the divergent recurrence.  Revision 2 contains the usual triangular recurrence.
The database returns the recorded cases and any counterexample.  In Python, use
`db.induction("Triangular", at=1)`.  Importing a revision records its verdict, including failed
attempts.  Run `model prove` for a pass/fail check.  The exit status is successful only when all
requested obligations pass.  The `check` command validates the input and does not require a
successful proof.

## Scope and Limits

- PROVED requires all cases.  REFUTED requires a concrete disagreement.  UNKNOWN indicates an
  unresolved structural claim.  OPEN identifies a case without a completed proof.
- Arithmetic supports integer literals, parentheses, unary signs, addition, subtraction,
  multiplication, division by nonzero rational constants, and powers written with ^ or **.
  Expressions use exact rational coefficients.  A recurrence step may be at most linear in
  `previous`, with polynomial coefficients in n.
- Each expression is limited to 512 characters, literal integer exponents from 0 through 12, and
  intermediate polynomial degree at most 16.  Expansion and coefficient limits also apply.  Sequence
  discovery retains its degree-six limit.
- The checker covers first-order recurrences and finite, single-type constructor trees.  It does not
  implement mutual recursion, arbitrary recursive functions, or general inequality proofs.
  Induction traces are stored in the linked IR.  Portable .modelproof certificates remain limited to
  signed Horn goals.

[altered recurrence]: ../../examples/induction/divergent.model
[Lists]: ../../examples/induction/lists.model
[Sum of squares]: ../../examples/induction/squares.model
[Full binary trees]: ../../examples/induction/trees.model
[Triangular numbers]: ../../examples/induction/triangular.model
