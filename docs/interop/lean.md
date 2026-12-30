<!--
lean.md
model/docs/interop

Copyright © 2026 Dagitali LLC.  All rights reserved.

Lean 4 interchange and external proof checking.

Maintainer Notes
- Identify which checks require an installed Lean toolchain.
-->

# Lean 4 Interchange

Use the extracted MODEL directory and run `uv sync`.  Translation needs the MODEL Python package.
Verification and round trips also require a working `lean` executable on PATH.  This release was
tested with Lean 4.24.0 and its standard environment, without Mathlib.

- [From Definitions to Kernel-Checked Proofs](#from-definitions-to-kernel-checked-proofs)
- [From Lean to MODEL](#from-lean-to-model)
- [What the Report Establishes](#what-the-report-establishes)
- [Supported Declarations](#supported-declarations)
- [Python API](#python-api)

## From Definitions to Kernel-Checked Proofs

```sh
uv run model prove examples/lean/arithmetic.model
uv run model lean export examples/lean/arithmetic.model
uv run model lean verify examples/lean/arithmetic.model
uv run model lean roundtrip examples/lean/shapes.model
```

[Arithmetic] defines two unary functions on the natural numbers.  The following example shows one of
them.

```model
ontology: Arithmetic
version: 1
natural_functions:
  twice(?n): ?n + ?n
theorems:
  double_value: ∀ ?n: Natural. twice(?n) = 2 * ?n
```

The corresponding Lean declaration is executable with Lean's built-in tactics.

```lean
namespace Arithmetic
def twice (n : Nat) : Nat := n + n
theorem double_value : ∀ n : Nat, twice n = 2 * n := by
  grind [twice]
end Arithmetic
```

A natural function takes exactly one argument.  Its definition accepts the parameter, nonnegative
integer literals, addition, multiplication, parentheses, and powers with literal exponents from 0 to
1000.  Definitions cannot call other functions.  Calls in a theorem or evaluation may be nested.
       Arguments must be expressions known to be natural, such as a natural variable or a sum of
       natural terms.  Subtraction is excluded because natural subtraction in Lean can truncate at
       zero.

The [shapes example] defines Both as the intersection of Rectangle and
Rhombus.  Compare [the generated Lean] with the source.  The kernel's
dependency report for the universal inclusion uses the two class edges.  The theorem about Tile also
depends on the membership fact.

## From Lean to MODEL

```sh
uv run model lean import examples/lean/counting.lean
uv run model prove examples/lean/counting.model
uv run model lean roundtrip examples/lean/counting.lean
```

The [handwritten Lean file] uses typed theorem arguments.  The [imported ontology] makes their
universal quantifiers explicit.  Import reads statements without running the supplied file.  Proof
bodies are discarded.  Imported theorems are obligations that can fail.  The commands above check
the MODEL claims and verify independently generated Lean proofs.

Use `-o NEW_FILE` to create a file instead of writing to standard output.  Existing paths are
protected.  For example,
`uv run model lean import examples/lean/counting.lean -o local-counting.model` creates a new
ontology.  Without a namespace the default ontology name is Imported.

Choose a command according to what you want to check.  Starting with a MODEL file, only the round
trip tests whether the supported declarations survive translation in both directions.  A successful
comparison still leaves a proof check for Lean.

```mermaid
flowchart TD
    M["MODEL source"] -->|export| E["Lean text with proposed proofs"]
    M -->|roundtrip| R["Export, reimport and export again"]
    R --> C{"Canonical declarations match?"}
    C -->|No| F["Report translation mismatch"]
    C -->|Yes| V["Run Lean on a fresh module"]
    M -->|verify| V
    V --> K["Check proof terms and inspect axiom reports"]
```

## What the Report Establishes

- Export translates declarations and emits proposed Lean proofs.  Export success alone carries no
  Lean verification status.
- Verify checks a MODEL file by running Lean on a fresh generated module with a 30-second timeout.
  Lean elaborates the generated tactics and checks their proof terms in its kernel.  MODEL requires
  a successful exit and a `#print axioms` report for every generated theorem.  Proof placeholders
  are rejected.  The JSON lists each theorem's dependencies, including any classical principles and
  domain assumptions.  A statement proved under ontology axioms remains conditional on those axioms.
- Roundtrip compares canonical generated declarations after reimport and re-export, then invokes the
  same verification.  A Lean input goes through statement import first.  This comparison covers
  declarations in the supported fragment.  It does not preserve comments, tactics, formatting, proof
  search traces, or the distinction between an exported lemma and a theorem.
- The [negative example] asserts that each natural number equals its successor.  Running
  `uv run model lean verify examples/lean/false.model` should fail.  For other inputs, tactic
  failure alone does not establish that a claim is false.

## Supported Declarations

| MODEL | Lean |
| --- | --- |
| One ontology or namespace | One optional namespace |
| Primitive class | A predicate declared with `axiom P : Entity → Prop` |
| Individual | A constant declared with `axiom a : Entity` |
| Class membership and inheritance | Numbered modelFact and modelEdge axioms |
| Defined unary class | `def P (x : Entity) : Prop := ...` |
| Unary natural polynomial | `def f (n : Nat) : Nat := ...` |
| Named premise | `axiom` |
| Named first-order lemma or theorem | `theorem` with a regenerated proof |
| Natural and Integer quantifiers | Nat and Int quantifiers |

Entity is an abstract type for the object domain.  When that domain has no named individual, the
exporter declares modelInhabited to express nonemptiness.  Reserve Entity, modelInhabited, and the
generated modelFact and modelEdge names for interchange.  Use distinct ASCII identifiers and avoid
shadowing.  Binder names lose MODEL's question mark when exported.

Start each declaration at the left margin and keep its header on one line.  Indent proof tactics
under the header.  For example, both theorems below become separate MODEL obligations.

```lean
theorem first (x : Nat) : x = x := by
  rfl
theorem second (y : Nat) : y = y := by
  rfl
```

Indenting the second theorem produces an error on line 3.  The importer accepts explicit typed
binders, unary applications, quantified formulas, negation, conjunction, disjunction, implication,
equivalence, equality, ordered comparisons, nonnegative literals, addition, multiplication, powers,
and positive literal divisors for divisibility.  Parenthesize nested applications and comparisons.
Keep object logic and arithmetic in separate formulas.  The importer is a restricted declaration
reader and cannot validate arbitrary Lean syntax or the original proof script.

Imports, arbitrary recursive definitions, custom tactics as declarations, general relations, finite
tables, real-number arithmetic, specialized induction sections, and arbitrary Lean libraries are
outside this interchange fragment.  Use the existing `model export FILE --format lean` for checked
Horn derivations.  For formula files, that command uses the Lean exporter.

## Python API

```python
from pathlib import Path
from modellang_core import export_lean, import_lean, verify_lean, lean_roundtrip

path = Path("examples/lean/shapes.model")
source = path.read_text()
lean = export_lean(source, path)
restored = import_lean(lean)
print(verify_lean(restored)["dependencies"])
print(lean_roundtrip(source, path)["verified"])
```

[Arithmetic]: ../../examples/lean/arithmetic.model
[handwritten Lean file]: ../../examples/lean/counting.lean
[imported ontology]: ../../examples/lean/counting.model
[negative example]: ../../examples/lean/false.model
[the generated Lean]: ../../examples/lean/shapes.lean
[shapes example]: ../../examples/lean/shapes.model
