<!--
README.md
model/examples

Copyright © 2026 Dagitali LLC.  All rights reserved.

Runnable MODEL examples and their expected results.

Maintainer Notes
- Run commands from the repository root and check the reported verdicts.
- Preserve source headers and relative import paths.
-->

# MODEL Examples

Follow the [installation guide], then run these commands from the repository root.  If you installed
with `uv sync`, use `uv run model` in place of `model`.

- [Quickstart](#quickstart)
- [Examples by Task](#examples-by-task)
- [Interpret an Unknown Result](#interpret-an-unknown-result)

## Quickstart

```sh
model prove examples/standard.model
```

Look for five `PROVED` results.  Open the [standard example] to compare each claim with its
supporting rules.  The [worked examples] walk through interactive sessions and longer proofs.

## Examples by Task

| Example | Command | Expected result |
| --- | --- | --- |
| [Order release] | `python examples/enterprise/orders.py` | Compare three fictional orders with the [Node.js and container instructions]. |
| [Modus tollens] | `model explain examples/logic/modus-tollens.model` | Derive ¬P from ¬Q and P → Q |
| [Affirming the consequent] | `model explain examples/logic/affirming-the-consequent.model` | P can be false while Q and P → Q are true |
| [Book records] | `model import examples/interop/rows/books.csv --mapping examples/interop/rows/mapping.json` | 14 facts with row citations, including an explicit denial for Handbook |
| [Ontology dictionary] | `model check examples/language/mice.model` | Animal vocabulary with zero facts and zero rules |
| [Controlled English] | `model prove examples/advanced/mice.model` | Jerry is small and Tom chases Jerry |
| [First-order countermodels] | `model prove examples/logic/counterexamples.model` | PROVED, UNKNOWN, and REFUTED in order (exit status 1) |
| [Restricted quantifiers] | `model prove examples/logic/quantifiers.model` | Existence and uniqueness of a small mouse |
| [Fixed-arity predicates] | `model prove examples/logic/between.model` | Endpoint symmetry and class membership |
| [Reasoning profiles] | `model infer prove examples/logic/profiles.model Sunny` | UNKNOWN despite probability one (exit status 1) |
| [Modus ponens] | `model prove examples/logic/propositions.model` | Five proofs, including Q from P and P → Q |
| [Explicit negation] | `model prove examples/negation.model` | Two proofs, including the claim that Tile is not a circle |
| [Local imports] | `model run examples/modules/gallery.model` | Three proofs using imported declarations |
| [Proof search] | `model search examples/search/geometry.model --goal tile_shape` | Proofs of `Geometry.square_polygon` and `Geometry.tile_shape` |
| [Formula deductions] | `model verify examples/proofs/deductions.modelproof` | Four claims verified by natural deduction, resolution, equality, and finite set rules |
| [Certificate replay] | `model verify examples/proofs/squares.modelproof` | One verified claim under the embedded premises |
| [Finite probability] | `model run examples/probability/dice.model` | An exact mean of `7/2` |
| [SI units] | `model prove examples/sciences/si.model` | Six proofs about units of measurement |

To compare two ways of writing the same ontology, run `model run examples/shapes.model` and
`model run examples/shapes_table.model`.  Both the [list layout] and the [table layout] return `R`
and `S` with four sides each.

Keep each example's language header when copying it.  For [local imports], copy the entire
`examples/modules/` directory so the two imports under `lib/` still resolve.  See the
[science guides] for more examples using standard modules.

## Interpret an Unknown Result

```sh
model run examples/legacy/unknown.model
```

The [counterexample] says every square is a rectangle and `R` is a rectangle.  Those premises leave
open whether `R` is a square.  Expect two `UNKNOWN` results and exit status 1.  Compare this with
[explicit negation], where a rule establishes the negative claim.

[installation guide]: ../README.md#installation
[worked examples]: ../README.md#worked-examples
[Node.js and container instructions]: ../SDK.md#check-an-order-release
[science guides]: ../docs/science/README.md
[Controlled English]: advanced/mice.model
[Order release]: enterprise/orders.model
[Book records]: interop/rows/books.csv
[Ontology dictionary]: language/mice.model
[counterexample]: legacy/unknown.model
[Affirming the consequent]: logic/affirming-the-consequent.model
[Fixed-arity predicates]: logic/between.model
[First-order countermodels]: logic/counterexamples.model
[Modus tollens]: logic/modus-tollens.model
[Reasoning profiles]: logic/profiles.model
[Modus ponens]: logic/propositions.model
[Restricted quantifiers]: logic/quantifiers.model
[Local imports]: modules/gallery.model
[Explicit negation]: negation.model
[Finite probability]: probability/dice.model
[Formula deductions]: proofs/deductions.model
[Certificate replay]: proofs/squares.modelproof
[SI units]: sciences/si.model
[Proof search]: search/geometry.model
[list layout]: shapes.model
[table layout]: shapes_table.model
[standard example]: standard.model
