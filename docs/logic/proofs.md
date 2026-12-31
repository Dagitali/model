<!--
proofs.md
model/docs/logic

Copyright © 2026 Dagitali LLC.  All rights reserved.

Proof construction, certificates, and replay.

Maintainer Notes
- Verify replay examples with the independent kernel where supported.
-->

# Proof Construction and Replay

- [Prove a Theorem About Squares](#prove-a-theorem-about-squares)
- [Try It](#try-it)
- [Logical Contract](#logical-contract)
- [Formula Deductions](#formula-deductions)
- [Trust Boundary](#trust-boundary)
- [File Formats](#file-formats)
- [Lean 4](#lean-4)
- [Broader Proof Strategies](#broader-proof-strategies)
- [Mathematical Library](#mathematical-library)

## Prove a Theorem About Squares

Start with [squares.model].  Its two named rules say every square is a rectangle and every rectangle
is a quadrilateral.  Its theorem concerns an arbitrary object, so it requires no example square.

```yaml
theorems:
  square_is_quadrilateral:
    given:
      - ?x is_a Square
    prove:
      - ?x is_a Quadrilateral
    proof:
      - apply: square_is_rectangle
      - apply: rectangle_is_quadrilateral
      - qed
```

## Try It

Run from the project root with Python 3.13 or later.  After installing the package you can omit the
uv run prefix.  The example directory includes generated artifacts for inspection.  Repeating the
commands replaces the corresponding files.

```sh
uv sync
uv run model explain examples/proofs/squares.model
uv run model explain examples/proofs/squares.model --level formal
uv run model explain examples/proofs/squares.model --format latex > proof.tex
uv run model compile examples/proofs/squares.model
uv run model prove examples/proofs/squares.model --certificate
uv run model verify examples/proofs/squares.modelproof
uv run model verify examples/proofs/squares.modelproof --against examples/proofs/squares.model
uv run model verify examples/proofs/squares.modellock --against examples/proofs/squares.model
python3 -IS modellang_core/kernel.py examples/proofs/squares.modelproof
```

The last command runs the checker with Python's isolated mode and site packages disabled.  Copy only
kernel.py and a certificate to replay on another machine.  Keep an independently obtained source
tree for checking the intended assumptions.

## Logical Contract

The Horn fragment uses signed, function-free rules.  An atom is a triple of predicate,
subject, and object.  Class membership uses isa as its predicate and the class name as its last
component.  Ground facts contain no variables.  Rules have a nonempty conjunction of literals as
premises and one conclusion.  Every variable in the conclusion must occur in the premises.

A literal is an atom or its explicit negation.  The certificate encodes the sign in the predicate,
so `isa` and `¬isa` require different evidence.  Missing evidence for a positive claim never proves
its negation.  The kernel rejects a claim if its replay contains both signs of the same atom.

In [negation.model], the rule `exclude` derives that Tile is not a circle.  The rule `record` uses
that negative premise together with Tile's membership in Square.  The two proof requests produce two
claims.  The query is outside the certificate.

```sh
uv run model prove examples/negation.model --certificate
uv run model verify examples/negation.modelproof --against examples/negation.model
python3 -IS modellang_core/kernel.py examples/negation.modelproof
```

For a rule with premises B₁ … Bₙ and conclusion H, a step supplies an earlier row for each premise.
The checker requires one simultaneous substitution σ such that every supplied row is exactly σ(Bᵢ).
It then requires the new row to equal σ(H).  This preserves entailment at each step.  The checker
starts a fresh context for each claim and only accepts if the goal occurs in that context after
replay.  It treats variables from the claim's assumptions as arbitrary fixed symbols.  Universal
generalization is valid because the initial facts are ground and the rule variables are local to
each application.

A named apply step selects a local rule or a namespace-qualified rule.  It must yield exactly one
distinct new conclusion.  The last result must be the goal.  A lone qed suffices for a goal already
available.  Omit proof to use automatic forward chaining.  Scripts are validated during parsing.
The formatter keeps scripted theorems hierarchical even with --table.  Theorems never become axioms.

## Formula Deductions

Run these commands from the repository root.  The [deduction example] has four claims.  The last
command needs only the kernel file, the [saved deductions], and Python 3.13 or later.

```sh
uv run model prove examples/proofs/deductions.model --certificate
uv run model verify examples/proofs/deductions.modelproof --against examples/proofs/deductions.model
python3 -IS modellang_core/kernel.py examples/proofs/deductions.modelproof
```

| Claim | Replay |
| --- | --- |
| `both` | From P and P → Q, derive Q by modus ponens. Combine P and Q by conjunction introduction. |
| `resolved` | Resolve R ∨ S and ¬S ∨ T on S. The remaining disjuncts give R ∨ T. |
| `reverse` | Reverse A = B and B = C by symmetry. Chain C = B and B = A to obtain C = A. |
| `same_set` | Check membership for every element in each direction. The two inclusions establish equality by extensionality. |

The kernel also checks reiteration, Boolean truth, modus tollens, conjunction elimination,
disjunction introduction, equivalence of two proved formulas, XOR with false on the right, unit
resolution, and reflexive equality.  Set elements must be literal nonnegative integers written in
decimal without leading zeros.  The empty set needs no membership witnesses.

For formula certificates, keep ground proof requests, projections, and induction obligations in
separate files.  Each lemma or theorem starts with the named axioms alone.  Earlier lemmas supply no
additional premises during replay.

Generation searches for up to 256 new formulas per claim.  The kernel accepts at most 64
levels of formula nodes.  A missing derivation or exhausted limit leaves the claim unverified.  For
example, Q and P → Q do not justify P.  Use `model prove` for the native verdict and `model explain`
for a propositional counterexample.

## Trust Boundary

| Command | What success establishes |
| --- | --- |
| check | Well-formed input, script validation, and the applicable consistency checks |
| prove | The requested obligations succeeded using the native engine and, for typed formulas, Z3 |
| explain | MODEL completed a Horn explanation or a propositional argument check. Read the verdict to see whether the argument is valid. |
| prove --certificate | Every goal has a replayable signed Horn proof or formula deduction |
| verify | The embedded claims follow from the embedded premises |
| verify PROOF --against SOURCE | The certificate matches the regenerated manifest digest, premises, claims, and derivations |
| verify LOCK --against SOURCE | The module manifest matches the source and its imports. No proof is replayed. |
| compile | The source passed input checks and MODEL wrote an inspection IR and module manifest |

For either proof format, choose the check according to the evidence available.  A certificate alone
can establish a derivation.  Checking that it belongs to a particular source also requires the
source file.

```mermaid
flowchart TD
    S["Source and imports"] --> P["model prove --certificate"]
    P --> C["Proof certificate"]
    C --> V["model verify"]
    V --> R["Claims follow from embedded premises"]
    C --> A["model verify --against"]
    S --> A
    A --> M["Replay and compare with regenerated source evidence"]
```

Standalone replay checks logical consequence under the supplied premises.  It checks embedded Horn
provenance when present and rejects opposing signs in a Horn derivation.  It cannot establish
general consistency, truth, or authorship.  Anyone can change premises and recompute the checksum.
Use `--against` with a trusted source.  Even a comment edit changes the manifest.  The manifest
covers decoded UTF-8 source with normalized line endings, source headers, namespaces, and transitive
imports, including bundled modules.  The separate `uv.lock` pins Python dependencies.

Use `model prove` for solver-backed claims.  For [propositional arguments], `model explain` checks
each conclusion against the axioms and prints a deduction or a counterexample.  A completed
explanation exits with code 0 even when the argument is `INVALID`.  Keep these requests separate
from Horn proof requests.  Only Horn explanations support `--format latex`.

Queries, general numeric computations, type constraints, and solver checks are outside replay.  A
failed generation can leave artifacts from an earlier run, so check the exit status before using
them.  The [Lean guide] describes the separate export and verification workflow.

## File Formats

All files use UTF-8.  The generated artifacts and saved drafts are JSON.

| Suffix | Meaning |
| --- | --- |
| .model | Editable ontology, proof requests, and optional scripts |
| .modelir | Linked inspection form identical to model ir, with statements, rules, commands, and metadata |
| .modellock | MODEL-lock/1 records module identities, versions, normalized source digests, and import edges |
| .modelproof | `MODEL-Horn/1` or `MODEL-Deduction/1` with an embedded source lock digest and SHA-256 payload checksum |
| .modelsession | MODEL-session/1 records the source lock, focused goal, and steps for each obligation. Resume it with [proof construction]. |

In `MODEL-Deduction/1`, the payload contains `lock`, ordered `axioms` (name and formula pairs), and
`claims`.  Each claim has a name, goal, and nonempty steps.  A step contains a built-in rule name,
zero-based references to axioms or earlier steps in this claim, and a conclusion.  The last
conclusion must equal the goal.  Recomputing the checksum after changing a premise reference cannot
make an invalid inference pass.  Use `--against` to detect changes to the premises themselves.

In `MODEL-Horn/1`, each claim contains a name, given atoms, a goal, and a list of steps.  A step
contains the rule key, a list of zero-based row indices, and the conclusion.  Number global facts
first, then this claim's assumptions, then its derived rows.  A rule value pairs its premise array
with its head.  The checksum covers compact Python JSON with sorted keys, ASCII escapes, and no
separator whitespace.  See the bundled [certificate].

For Horn proofs using packaged dictionaries, `payload.provenance.manifest.modules` records the
package behind each imported namespace, including its digest.  Use a step’s rule key to look up the
exact implication in `payload.rules` and its dictionary namespaces in `payload.provenance.rules`.
For example, Jerry’s `Lesson.mammal_animal` rule uses both `Rodents` and `Fauna`.  Follow its
premise index back to the earlier derivation.  For a global fact, use the same zero-based index in
`payload.provenance.facts` to find the source label and referenced dictionaries.

Formula deductions carry the source manifest digest in `lock` but omit the Horn provenance tables.
For dictionary-backed Horn proofs, use `model verify PROOF --against SOURCE` with `MODEL_TRUST_FILE`
to compare the evidence with the locked sources and check dictionary publishers.  Regenerate earlier
dictionary certificates to include these source bindings.

## Lean 4

```sh
uv run model export examples/proofs/squares.model --format lean > Proof.lean
lean Proof.lean
```

The [generated theorem] quantifies over an arbitrary type D.  Classes are unary predicates and
properties are binary predicates.  Each used premise is an explicit parameter.  Each step is a Lean
application with a typed intermediate result.  The output requires no Mathlib, placeholders,
external axioms, or custom tactics.  Constants, including numbers, are abstract elements of D.  This
validates the logical chain without assigning arithmetic meaning to its constants.  Lean is optional
and runs separately.

## Broader Proof Strategies

Run `uv run model prove examples/proofs/strategies.model` to see the seven approaches.  Each solver
obligation must succeed before the reasoning continues.  Steps in a solver strategy are distinct
from named Horn rule applications.

| Strategy | Obligation |
| --- | --- |
| direct | Establish the conclusion under the antecedent |
| contradiction | Derive inconsistency from the negation |
| contraposition | Establish the negated antecedent under the negated conclusion |
| induction | Check P(0) and P(n) implying P(n+1) for natural n |
| cases | Check the zero and nonzero branches of a universal numeric claim |
| structural_induction | Check P(0) for an empty tree, then P(l) and P(r) implying P(l+r+1) for nonnegative subtree sizes |
| Omit the strategy | Let the native engine select automatic deduction |

The two new strategies accept a single universal numeric binder without intermediate steps.
Structural induction is specialized to natural-valued binary-tree sizes.  Every natural size occurs,
as can be seen by repeatedly adding one node with an empty right subtree.  Arbitrary recursive
datatypes are outside this release.

## Mathematical Library

Run `uv run model prove examples/proofs/foundations.model` for fifteen checked examples.  The
[module inventory] lists all nineteen standard imports.  These are small reusable models.  The
algebra hierarchy classifies structures without verifying their full operation laws.  The number
theory module uses finite digit sets.

| Operation | Meaning |
| --- | --- |
| compose(f,g) | Apply g then f. The codomain of g must be contained in the domain of f. |
| inverse(f) | Reverse a finite bijection. Reject missing or repeated outputs. |
| probability(p,A) | Sum the masses of an event within a finite sample space. Require nonnegative masses totaling exactly one. |
| expectation(p), variance(p) | Exact first moment and second central moment for numeric outcomes |
| mean(t), population_variance(t) | Arithmetic mean and variance with divisor n over a nonempty numeric tuple, retaining duplicates |

Use parenthesized expressions for compound comparisons.  In mathematical expressions the following
pairs normalize to the same operator.

| Text | Symbol |
| --- | --- |
| forall, exists | ∀, ∃ |
| implies, iff | ⇒, ⇔ |
| element_of, subset_of | ∈, ⊆ |
| union, intersection | ∪, ∩ |
| divides | ∣ |
| equivalent | ≡ |

Here ≡ means logical equivalence.  Use congruent(a,b,m) for modular congruence and the equivalent
section for ontology alignment.  The original divides(a,b) function remains available.

[negation.model]: ../../examples/negation.model
[deduction example]: ../../examples/proofs/deductions.model
[saved deductions]: ../../examples/proofs/deductions.modelproof
[generated theorem]: ../../examples/proofs/squares.lean
[squares.model]: ../../examples/proofs/squares.model
[certificate]: ../../examples/proofs/squares.modelproof
[module inventory]: ../../spec/SPEC.md
[proof construction]: ../interactive/construction.md#resume-and-verify
[Lean guide]: ../interop/lean.md
[propositional arguments]: README.md#explaining-arguments
