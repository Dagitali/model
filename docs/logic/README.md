<!--
README.md
model/docs/logic

Copyright © 2026 Dagitali LLC.  All rights reserved.

Propositional and first-order logic declarations and inference examples.

Maintainer Notes
- Keep conclusions consistent with the stated premises.
-->

# Propositional and First-Order Logic

Start with [named propositions](#named-propositions) to reason about statements that are true or
false.  For predicates and quantifiers over individuals, see
[Four Kinds of Statement](#four-kinds-of-statement).

Use Python 3.13 or later.  Install MODEL and its Z3 dependency with `python -m pip install .` in a
virtual environment at the repository root.  Run the commands below from that directory.

- [Named Propositions](#named-propositions)
- [Explaining Arguments](#explaining-arguments)
- [Truth Tables](#truth-tables)
  - [Validity, Satisfiability, and Equivalence](#validity-satisfiability-and-equivalence)
  - [Normal Forms](#normal-forms)
- [Four Kinds of Statement](#four-kinds-of-statement)
- [Fixed-Arity Predicates](#fixed-arity-predicates)
- [Restricted Quantifiers and Unique Existence](#restricted-quantifiers-and-unique-existence)
- [Operators](#operators)
  - [Compact Grammar](#compact-grammar)
- [Meaning of a Result](#meaning-of-a-result)
  - [Universal Instantiation and Countermodels](#universal-instantiation-and-countermodels)
- [Try a Missing Premise](#try-a-missing-premise)
- [Interaction with Existing Features](#interaction-with-existing-features)

## Named Propositions

Run `model prove examples/logic/propositions.model` to try modus ponens.  The first result uses both
named axioms to prove `Q`.  To ask for just that conclusion, run
`model infer prove examples/logic/propositions.model Q`.

```model
ontology: ModusPonens
version: 1

propositions:
  - P
  - Q

axioms:
  premise: P
  implication: P → Q

theorems:
  conclusion: Q
```

Declaring a proposition leaves its truth value open.  Remove `premise` and the conclusion becomes
`UNKNOWN`.  Restore it and add `conflict: not Q` under `axioms` to see the consistency check reject
the premises.  Each proposition needs a unique name.  Use `lib.P` for a proposition declared by an
imported module with alias `lib`.  The constants `true` and `false` need no declaration.

Use strict declarations for named propositions.  Importing `std.logic` supplies classes such as
`Proposition` and `TrueStatement`.  Declaring an individual of one of those classes does not
introduce a Boolean name for use in a formula.

## Explaining Arguments

Run `model explain` on a propositional file to see how each lemma or theorem follows from the
axioms, or to find an assignment that makes every axiom true and the conclusion false.  Include at
least one lemma or theorem.  Keep ground proof requests and induction proofs in separate files.  Use
`model prove` for quantified formulas.

```sh
model explain examples/logic/propositions.model
model explain examples/logic/modus-tollens.model
model explain examples/logic/affirming-the-consequent.model
```

| Argument | Step 1 | Step 2 | Conclusion | Why |
| --- | --- | --- | --- | --- |
| Modus ponens | P | P → Q | Q | P is true, so the implication requires Q to be true. |
| Modus tollens | ¬Q | P → Q | ¬P | If P were true, Q would have to be true, contradicting step 1. |
| Affirming the consequent | Q | P → Q | P does not follow | Q can be true even when P is false. |

For the last argument, the first counterexample is **P = false, Q = true**.  Both premises hold.
The only way to falsify P → Q is to make P true and Q false.  The assignment P = true, Q = true also
satisfies the premises, so neither P nor ¬P follows.  This is why `model prove` reports `UNKNOWN`
for P while `model explain` calls the argument `INVALID`.

Each numbered deduction cites its supporting steps.  A truth-table check covers conclusions outside
the named rules.  MODEL checks each claim independently against the axioms, including imported
axioms.  A proposed lemma is never assumed.  Inconsistent premises are rejected.

MODEL orders propositions by their beginner labels, then tries false before true with the rightmost
input changing fastest.  Imported names use the declaring namespace.  For example, if `lib` refers
to namespace `Base` and there are no axioms, the first counterexample to `A iff lib.P` is
`A = false, Base.P = true`.  With `--level formal`, a local `A` in namespace `Local` appears as
`Local.A`.  The assignment stays the same.

Use `--max-rows N` with a positive integer to change the default limit of 1,024 assignments per
argument.  The limit counts all distinct propositions in the axioms and the current conclusion
before filtering assignments.

A completed explanation returns exit code 0 even when it shows a counterexample.  Invalid input or
an exceeded limit returns 2.  Use `model explain FILE --json` to receive the explanation text in the
`explanation` field.  LaTeX explanations require Horn proofs.

For structured results, use `model counterexample FILE` or `model trace FILE`.  Both report a
falsifying assignment for an invalid argument.  The trace also includes the steps.  If the row limit
is exceeded, both exit with 0 and return `INCONCLUSIVE` without partial results.  Look for that
top-level status before reading the individual verdicts in `results`.

The [proof guide] covers portable Horn proofs and selected formula deductions.

## Truth Tables

Use `model truth-table` to evaluate a propositional formula under every assignment.  MODEL checks
the file for consistency first.  The table includes assignments that disagree with its axioms.  For
example, the axioms above prove `Q`, but `P → Q` is false when `P` is true and `Q` is false.

```sh
model truth-table examples/logic/propositions.model 'P → Q' --max-rows 4
```

| P | Q | P → Q |
| --- | --- | --- |
| false | false | true |
| false | true | true |
| true | false | false |
| true | true | true |

The result is a **contingency** because both truth values occur.  A **tautology** such as
`P or not P` is always true.  A **contradiction** such as `P and not P` is always false.

Columns list the distinct propositions used in the expression in case-sensitive lexical order.  Rows
start with all values false.  The rightmost input changes fastest.  A constant has one row and no
input columns.  Add `--json` for `variables`, `rows`, and `classification`.  Each row ends with the
formula result after the input values.

If `a` and `z` import the same module, `z.P` alone keeps the label `z.P`.  The expression
`z.P xor a.P` is a contradiction with one input column and two rows.  MODEL uses the lexically first
spelling in the expression (`a.P` here), regardless of import order.

Each additional proposition doubles the row count.  The default limit of 1,024 rows allows ten
distinct propositions.  Use `--max-rows N` to set a positive integer limit.  If the table would
exceed it, MODEL reports the required size and limit before generating any rows.  Reduce the number
of inputs or raise the limit if you have enough memory for the full table.

### Validity, Satisfiability, and Equivalence

A formula is **valid** if every assignment makes it true and **satisfiable** if at least one
assignment makes it true.  Two formulas are **equivalent** if they agree on every assignment to the
propositions used by either formula.  These checks use the same declarations and row limit as the
truth table.

```sh
model truth-table examples/logic/propositions.model 'P → Q' --analyze
model truth-table examples/logic/propositions.model 'P → Q' --equivalent-to '¬P ∨ Q' --json
```

The second command reports `{"valid": false, "satisfiable": true, "equivalent": true}`.  The first
two fields describe the input formula.  Both expressions are false only when P is true and Q is
false.  Comparing with `Q → P` instead returns `equivalent: false` and the first counterexample in
row order, `{"P": false, "Q": true}`.  Counterexample labels use spellings from both formulas.
Normal forms use only spellings from the first formula.

### Normal Forms

Use `--cnf` for conjunctive normal form and `--dnf` for disjunctive normal form.  Either flag or
`--equivalent-to` implies `--analyze`.  Conversion applies only to the first formula.

```sh
model truth-table examples/logic/propositions.model 'P → Q' --cnf --dnf --max-terms 3
```

```text
Valid: false
Satisfiable: true
CNF: ¬P ∨ Q
DNF: (¬P ∧ ¬Q) ∨ (¬P ∧ Q) ∨ (P ∧ Q)
```

Each false row contributes one CNF clause.  Each true row contributes one DNF term.  Tautologies and
contradictions reduce to `true` and `false`.  Other formulas can have shorter equivalent forms.  The
default limit is 256 clauses or terms per form.  Set `--max-terms N` to a positive integer.  For
example, `--max-terms 2` rejects the DNF above and reports that three terms are required.  An
exceeded limit returns exit code 2 without a partial report.  A completed analysis returns exit code
0 even if the formula is unsatisfiable or the comparison finds a counterexample.

## Four Kinds of Statement

```model
ontology: Shapes
version: 1

classes:
  - Rectangle
  - Rhombus

individuals:
  - S

definitions:
  Square(?x): Rectangle(?x) ∧ Rhombus(?x)

axioms:
  specimen: Rectangle(S) ∧ Rhombus(S)

lemmas:
  classification: Square(S)

theorems:
  existence: ∃ ?x. Square(?x)
  inclusion: ∀ ?x. Square(?x) ⇒ Rectangle(?x)
```

| Section | Contract |
| --- | --- |
| definitions | Introduces a fresh unary class. The body is necessary and sufficient for membership. |
| axioms | Adds a named premise. MODEL checks consistency with the rest of the theory. |
| lemmas | Checks each claim in order. A proved lemma becomes a named premise for later proofs in the run. |
| theorems | Checks each claim against the available premises. By default, proving a theorem does not add it as a premise. |

With the `automatic` strategy, a proved theorem becomes available to later goals in the same run.
For example, `model prove examples/search/geometry.model` uses the proved `square_polygon` theorem
to establish `tile_shape`.  [Automatic search] can reuse proved claims.  Each claim in a
[formula certificate][proof guide] starts from the named axioms alone.

A definition D(?x) with body F expands to ∀ ?x.  D(?x) ⇔ F.  Its parameter is bound implicitly.
Refer to base classes and earlier definitions only.  Do not predeclare D under classes.  Definitions
cannot refer to themselves.  Axioms, lemmas, and theorems require closed formulas with no free
variables.  Give each statement one line.  The order of evaluation is definitions, axioms, lemmas,
and then theorems, regardless of section order.

## Fixed-Arity Predicates

Declare one type per argument, in order.  In this example the second point lies between the other
two.  The symmetry axiom exchanges the endpoints and keeps the middle point fixed.

```model
ontology: Geometry
version: 1

classes:
  - Point
individuals:
  - A
  - B
  - C
predicates:
  Between: [Point, Point, Point]

axioms:
  given: Between(A, B, C)
  symmetry: ∀ ?x, ?y, ?z. Between(?x, ?y, ?z) ⇒ Between(?z, ?y, ?x)

theorems:
  reverse: Between(C, B, A)
  middle: Point(B)
```

Run `model prove examples/logic/between.model`.  The symmetry axiom proves `reverse`.  The signature
proves `middle` because every true call implies class membership for its arguments.  Try
`model infer prove examples/logic/between.model 'Between(A, C, B)'` to see why changing the middle
point gives `UNKNOWN`.

Replace `Between(C, B, A)` with `Between(C, B)` in the theorem.  MODEL points to that call and
reports `Between expects 3 arguments, got 2`.  A class position accepts a declared individual or a
bound variable.  Scalar positions require literals, as in `Reading: [Point, Natural, Boolean]` and
`Reading(A, 0, true)`.  Use `PositiveInteger` to exclude zero.

Use these predicates in first-order formulas.  Keep using `relations` and `attributes` for binary
Horn facts, rules, and queries.  Use `propositions` for names with no arguments.

## Restricted Quantifiers and Unique Existence

Run `model prove examples/logic/quantifiers.model` to prove that Jerry is small and that exactly one
mouse is small.

```model
ontology: Mice
version: 1

classes:
  - Mouse
  - Small
individuals:
  - Jerry

axioms:
  size: ∀ ?x: Mouse. Small(?x)
  witness: Mouse(Jerry)
  at_most_one: ∀ ?x, ?y: Mouse. ?x = ?y

theorems:
  instance: Small(Jerry)
  some: ∃ ?x: Mouse. Small(?x)
  exactly_one: ∃! ?x: Mouse. Small(?x)
```

A universal restriction means “if this individual is a mouse, then it is small.” An existential
restriction requires an individual that is both a mouse and small.  With no mice, the universal
statement holds and the existential statement fails.

The restriction after a list applies to every variable in that list.  Here `at_most_one` says that
any two mice are equal.  Together with `witness` and `size`, this proves `exactly_one`.  Removing
either premise below changes the result to `UNKNOWN` for a different reason.

- Without `witness`, there could be no mice at all.
- Without `at_most_one`, Jerry could be the only mouse or there could be another, unnamed mouse.

Two names alone also need not denote different individuals.

Use `∃! ?x. Mouse(?x)` for exactly one mouse or `∃! ?x: Mouse. Small(?x)` for exactly one small
mouse.  The latter allows other mice that are not small.  Unique existence binds one variable.  Nest
quantifiers to express a separate uniqueness requirement for each individual.

For example, given only `Mouse(Jerry)`, both `∃! ?x. Mouse(?x)` and `exists! ?x in Mouse. true`
return `UNKNOWN`.  Jerry establishes existence, but the premises allow a second mouse.

## Operators

| Meaning | Symbol | Alternatives |
| --- | --- | --- |
| Universal | ∀ ?x. | forall ?x. |
| Existential | ∃ ?x. | exists ?x. |
| Unique existence | ∃! ?x. | exists! ?x. |
| Class restriction | ?x: C | ?x ∈ C, ?x in C, ?x element_of C |
| Equal | = | |
| Unequal | ≠ | != |
| Negation | ¬ | not |
| Conjunction | ∧ | and |
| Exclusive disjunction | ⊕ | xor, XOR |
| Disjunction, inclusive | ∨ | or |
| Implication | ⇒ | →, ->, =>, implies |
| Biconditional | ⇔ | ↔, ≡, <->, <=>, iff, equivalent |

Use ?x, ?y after a quantifier to bind multiple variables.  The scope extends as far right as
possible within the current parentheses.  Nested binders must use fresh names.  Parenthesize a
quantified operand when its scope should end before the next operator.  Precedence from tightest to
loosest is atomic comparisons, negation, conjunction, exclusive disjunction, inclusive disjunction,
implication, and biconditional.  Implication associates right.  Other binary connectives associate
left.  `P xor Q` holds when exactly one operand is true.  `P iff Q` holds when both agree.

Predicate calls use C(a) for class membership and R(a,b) for relationships or attributes.  Native
forms such as a is_a C and a has_a R b are also accepted.  Use explicit quantifiers in single-line
formula theorems.  Structured given/prove blocks and tabular Horn theorems retain their previous
implicit universal closure.  Keep those alternative theorem layouts separate from a single-line
formula block.  Avoid operator words as identifiers in formulas.

### Compact Grammar

```ebnf
formula     = implication, { "⇔", implication } ;
implication = disjunction, [ "⇒", implication ] ;
disjunction = exclusive, { "∨", exclusive } ;
exclusive   = conjunction, { "⊕", conjunction } ;
conjunction = primary, { "∧", primary } ;
primary     = atom | "(", formula, ")" | "¬", primary
            | ("∀" | "∃"), variable, { ",", variable }, [ restriction ], ".", formula
            | "∃!", variable, [ restriction ], ".", formula ;
restriction = (":" | "∈" | "in" | "element_of"), name ;
atom        = name | "true" | "false"
            | name, "(", term, { ",", term }, ")"
            | term, ("=" | "≠"), term
            | term, "is_a", name | term, [ "has_a" ], name, term ;
term        = variable | name | numeral | "true" | "false" ;
variable    = "?", identifier ;
name        = identifier, [ ".", identifier ] ;
```

Identifiers, imports, numeric syntax, and relationship declarations follow [the module guide].  In this
grammar, quantified variables range over individuals.  Compare like sorts.  Attribute values can be
literal Booleans or numerals.

For example, with class `A` declared, `∀ ?x. ∃ ?x. A(?x)` reuses a bound variable.  MODEL reports
`expected fresh bound variable, found ?x`.  Use a distinct name for the inner variable, as in
`∀ ?x. ∃ ?y. A(?y)`.

Single-line axioms, lemmas, and theorems also accept [mathematical expressions].  The domain in
`∀ ?x: Natural. ?x = ?x` selects numeric quantification.  Use `∀ ?x ∈ {1, 2}. ?x = ?x` to quantify
over a finite set.

## Meaning of a Result

The table below describes named formula checks in `model prove`.  A counterexample to an argument
makes `model explain` report `INVALID`.  That alone does not establish `REFUTED` for the conclusion.
If the premises also allow the conclusion to be true, its status is `UNKNOWN`.

MODEL uses classical first-order logic with equality over a nonempty domain.  There can be unnamed
individuals.  Two individual names may denote the same object unless their difference follows from
the premises.  No domain closure or unique-name assumption is added.  If every known object is a
rectangle, it still need not follow that every possible object is a rectangle.

The solver first checks the premises for consistency.  Given consistent premises T and a goal G, it
tests T ∧ ¬G and, if needed, T ∧ G.

| Result | Interpretation |
| --- | --- |
| PROVED | No model of the premises falsifies the goal. |
| REFUTED | No model of the premises satisfies the goal. |
| UNKNOWN | There are models of the premises on both sides of the question. |
| INCONCLUSIVE | The solver could not settle at least one necessary check. |

For a first-order theorem G with consistent premises T, MODEL first looks for a counterexample.  If
either check times out or is canceled, MODEL returns **INCONCLUSIVE** with the solver reason and
the configured limit per check.  **UNKNOWN** requires a model on each side.
Proving the opposite requires showing that the premises and the goal cannot both hold.  A proved
opposite is reported as `REFUTED` for named theorems and lemmas and `DISPROVED` for ground
questions.

```mermaid
flowchart TD
    A{"Can T and ¬G both hold?"}
    A -->|No| P["PROVED"]
    A -->|Undecided| I["INCONCLUSIVE"]
    A -->|Yes| B{"Can T and G both hold?"}
    B -->|No| R["REFUTED"]
    B -->|Undecided| I
    B -->|Yes| U["UNKNOWN"]
```

An inconsistent theory stops execution before any goal is reported as proved.  The support printed
after a proof or refutation is a solver-reported subset of supporting premises.  It may vary across
runs and need not be minimal.  It is not an independently checked proof certificate.  The solver has
a five-second budget per satisfiability call.  Unrestricted first-order reasoning is undecidable.
The consistency check may itself be inconclusive.

### Universal Instantiation and Countermodels

Run `model prove examples/logic/counterexamples.model`.  The file contains three theorems and
intentionally exits with status 1 because only the first follows.

- **PROVED** — Every mouse is small.  Substitute Jerry for `?x` in the universal rule to obtain
  `Mouse(Jerry) ⇒ Small(Jerry)`.  This step is universal instantiation.  The premise
  `Mouse(Jerry)` then lets us conclude `Small(Jerry)` by modus ponens.
- **UNKNOWN** — Does every small individual have to be a mouse?  One model includes a small
  individual `@1` for which `Mouse(@1)` is false.  Another model can have just Jerry, with both
  properties true.  The first model shows why the converse fails to follow.  The second shows
  why its negation also fails to follow.
- **REFUTED** — The explicit premise `¬Cat(Jerry)` rules out `Cat(Jerry)` in every model.
  Ask `model infer prove examples/logic/counterexamples.model 'Cat(Jerry)'` to see the
  corresponding ground verdict, `DISPROVED`.

A countermodel report shows up to 12 observations from one interpretation.  Labels such as `@1`
identify individuals within that interpretation and may refer to unnamed objects.  Neither the
labels nor the observations become facts.  The display can vary between runs.  When the solver
cannot settle a required check, MODEL withholds the countermodel.

## Try a Missing Premise

Run `model run examples/logic/geometry.model`, then remove the `separation` axiom in a copy and run
MODEL on that copy.  The lemma `Geometry.example` still proves that S is a square.  The theorems
`Geometry.distinct` and `Geometry.disjoint` now return `UNKNOWN`.  Restore `separation` and add
`conflict: Circle(S)` under `axioms` to trigger an inconsistent-premises error.

Run `model run examples/logic/mentors.model` to see why a proof can establish the existence of two
distinct people with just one named individual.  The query returns `Mentors.Ada` because it projects
only the student.  The mentor variable is existentially quantified and needs no name.

## Interaction with Existing Features

- Imports require typed modules.  The linker checks declarations before proving claims.  Imported
  definitions and axioms contribute to the shared theory.  Imported lemmas, theorems, and commands
  are never assumed or executed by the entry file.
- Snapshot validation still runs on the materialized facts and Horn closure before classical
  reasoning.  Counts refer to distinct stored values.  Axiom-only consequences and equality aliases
  do not change snapshot cardinalities.  Cardinalities do not become logical axioms.  Domain and
  range signatures do constrain the classical theory.
- Facts and Horn rules are also passed to the solver.  The initial inferred count describes the Horn
  closure alone.  The check command verifies the snapshot and consistency.  The run command
  additionally attempts obligations, ground proofs, and queries.
- Queries return entailed rows, projecting only named individuals, known numeric literals, and
  Boolean values.  They do not enumerate unnamed witnesses.  At most 10,000 candidate tuples per
  projection are accepted.  Each may require a solver check.  Use small examples.
- The ir command exports the linked formula trees without solving.  The format command preserves
  formula sections and can convert eligible data sections to tables.  Keep the output beside the
  input when relative imports are present.
- Exit status 0 means success.  Status 1 indicates unproved obligations.  Status 2 indicates an
  input, schema, dependency, consistency, or query error.  Basic controlled English covers a subset
  of MODEL.

[the module guide]: ../language/modules.md
[mathematical expressions]: ../math/README.md#arithmetic-and-quantification
[proof guide]: proofs.md#formula-deductions
[Automatic search]: search.md#request-a-strategy-in-source
