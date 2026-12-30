<!--
category.md
model/docs/math

Copyright © 2026 Dagitali LLC.  All rights reserved.

Category theory examples and formal checks.

Maintainer Notes
- Verify composition examples against the declared domains and codomains.
-->

# Category Theory

- [Compose Two Arrows](#compose-two-arrows)
- [Check a Larger Diagram](#check-a-larger-diagram)
- [Which Laws Are Checked?](#which-laws-are-checked)
- [Proof Vocabulary and Scope](#proof-vocabulary-and-scope)

## Compose Two Arrows

If `f` takes A to B and `g` takes B to C, their composite takes A to C.  Write `f then g` in
application order.  In mathematical notation this is \(g \circ f\).

```model
ontology: Triangle
version: 1
imports:
  cat: std.category
categories:
  Path:
    objects:
      A: idA
      B: idB
      C: idC
    morphisms:
      f: A -> B
      g: B -> C
      fg: A -> C
    composition:
      f then g: fg
prove:
  - Path is_a cat.VerifiedCategory
  - f_then_g cat.result fg
  - idA_then_f cat.result f
  - f_then_idB cat.result f
```

This example needs just one explicit composite.  Naming `idA` under A declares the identity arrow
from A to itself.  MODEL supplies the identity compositions.  The six arrows give ten composable
pairs and fifteen composable triples.

## Check a Larger Diagram

The [complete example] contains two categories.  Chain has four objects and a path of three
successive arrows.  Toggle has one object and two arrows, `keep` and `flip`.

```sh
model category --help
model category report examples/math/category.model
model category compose examples/math/category.model f then g
model category table examples/math/category.model Toggle
model prove examples/math/category.model
```

Start `model` and use `:load examples/math/category.model` to try these commands interactively.

| REPL input | Result |
| --- | --- |
| `:category compose f then g` | `f then g = fg` |
| `:category compose fg then h` | `fg then h = fgh` |
| `:category compose f then gh` | `f then gh = fgh` |
| `:category compose g then f` | Rejected because the endpoints do not match |
| `:category table Toggle` | All four products, including `flip then flip = keep` |
| `:ask flip is_a cat.Isomorphism` | Proved because `flip` is its own two-sided inverse |

## Which Laws Are Checked?

1. **Composition.** Each composable pair has one result with the correct source and target.  Every
   nonidentity pair with matching endpoints needs an explicit entry, even when only one arrow has
   the required type.  An arrow can share its endpoints with another arrow and still have a distinct
   name.
2. **Identities.** For `f: A -> B`, the right identity law gives `idA then f: f` and the left
   identity law gives `f then idB: f`.  Explicit entries must agree.
3. **Associativity.** For every composable triple, MODEL compares `(f then g) then h` with
   `f then (g then h)`.  Both paths must give the same named arrow.

To see a failure, make a copy of the complete example.  Add `alt: A -> D` under Chain's morphisms
and change only `f then gh: fgh` to `f then gh: alt`.  The endpoints still match.  Running
`model category report` with that file reports the witness.

```text
associativity fails. (f then g) then h = fgh, but f then (g then h) = alt
```

An invalid category prevents the file from loading.  The command exits with status 2.  Use
`:help category` for interactive commands.

## Proof Vocabulary and Scope

The checker emits `TotalComposition`, `LeftIdentity`, `RightIdentity`, and `Associativity` as law
facts for a valid declaration.  The [standard ontology] combines them to derive `VerifiedCategory`.
Each pair has a generated name such as `f_then_g` with `first`, `second`, and `result` relations.
Avoid identifiers that collide with these generated names.  Morphisms also expose `source`,
`target`, and `morphism_of`.  The `inverse_of` relation requires both composites to be the
appropriate identities.

A discrete category needs only an object mapping.  Use `objects: []` for the empty category.
Multiple categories can share a file with distinct names for all their objects and arrows.  Use the
`categories` block to define the complete finite table.  Additional logical assertions outside the
block do not extend that table.

For \(m\) arrows, the checker may store \(m^2\) pairs and visit \(m^3\) triples in a one-object
category.  Use small finite examples.  Certificates replay logical deductions from embedded
premises.  Checking the source reruns the finite enumeration.  Each result concerns the declared
structure.

[REPL transcript] · [Proof guide] · [Roadmap]

[Roadmap]: ../../ROADMAP.md
[complete example]: ../../examples/math/category.model
[REPL transcript]: ../../examples/repl/category.repl
[standard ontology]: ../../modellang_core/stdlib/category.model
[Proof guide]: ../logic/proofs.md
