<!--
advanced.md
model/docs/natural-language

Copyright © 2026 Dagitali LLC.  All rights reserved.

Passage interpretation, equivalence, and proof examples.

Maintainer Notes
- Keep tentative interpretations distinct from asserted premises.
-->

# Advanced English and Equivalence

- [From a Passage to a Proof](#from-a-passage-to-a-proof)
- [Writing Statements](#writing-statements)
- [Mathematics and Propositions](#mathematics-and-propositions)
- [Compare Two Statements](#compare-two-statements)
- [Boundaries](#boundaries)

## From a Passage to a Proof

The [Socrates passage] contains two asserted memberships, a universal rule, a tentative
interpretation, and a goal.  From the extracted project root, run these commands after `uv sync`.

```sh
uv run model understand examples/advanced/socrates.txt --report
uv run model understand examples/advanced/socrates.txt --name Philosophy > philosophy.model
uv run model prove philosophy.model
uv run model decode philosophy.model
uv run model roundtrip philosophy.model
```

MODEL resolves He to Socrates and derives that Socrates is mortal.  The musician claim stays in
uncertain.  The goal contributes no premise.  The report retains sentence numbers, wording,
referents, and status.  Derived Horn facts list the rule and premises.  Use prove for first-order
and mathematical goals.  The report does not enumerate arbitrary solver consequences.

Use `model encode --advanced` as an alternative to understand.  Pass a hyphen for standard input.
In Python, `modellang_core.compile_passage(text, name="Example")` returns the report dictionary,
including the model string.  Use `decode_passage(source)` to recover normalized English and
`equivalent(left, right)` to compare English passages.  You can also use the vocabulary translator
and the class-description grammar.

## Writing Statements

End assertions with a period and questions with a question mark.  Names use single identifiers.  The
grammar accepts multiple sentences per line.  It capitalizes the first letter of class names and
preserves individual names.  Use ordinary singular nouns for predictable spelling.  Plurals use
simple suffix rules and a small list of irregular forms including mice, geese, people, children,
men, women, teeth, feet, and oxen.  Check specialized vocabulary with `--report`.

Try `model understand examples/advanced/mice.txt --report` to inspect the source sentences and
`model prove examples/advanced/mice.model` to check the two goals.

```text
All mice are small.
Jerry is a mouse.
Is Jerry small?
Tom chases Jerry.
Does Tom chase Jerry?
```

The first question asks whether `Small(Jerry)` follows.  It adds no assertion.  Removing the first
sentence leaves the answer unknown.  The second question preserves the order of the arguments.  “Tom
chases Jerry” gives no evidence that Jerry chases Tom.

The controlled adjectives are big, small, large, tiny, tall, short, young, old, fast, slow, happy,
hungry, curious, famous, mortal, alive, dead, smart, kind, brave, strong, weak, quiet, and loud.
They denote classes and appear without an article after “is.”

Use admire, chase, follow, help, know, like, love, own, see, teach, visit, or watch after “does” or
“does not.” Use the third-person form in assertions, as in “Tom watches Jerry.” The passage compiler
declares a directed relation with `EnglishEntity` as its domain and range and records the assertion
as an axiom.  It reserves this class name in passages that use relational verbs.  Name the object
explicitly.  Decoding may express a question as a “Prove that” goal.

Each of these sentences produces the same program when the ontology name is held fixed.

- Every square is a rectangle.
- All squares are rectangles.
- A square is a kind of rectangle.
- If something is a square, then it is a rectangle.

The compiler resolves references before sorting and deduplicating statements.  For He, She, or It,
exactly one previously mentioned named subject must be available.  MODEL uses no gender guesses.
Multiple candidates or an unresolved pronoun stop compilation and identify the sentence to rewrite.
Repeat the intended name.  Plural They is unsupported.  A tentative mention is still a potential
referent.

| Sentence | Reading |
| --- | --- |
| Every A is B. | ∀x (A(x) ⇒ B(x)) |
| Some A is B. | ∃x (A(x) ∧ B(x)) |
| No A is B. | ∀x (A(x) ⇒ ¬B(x)) |
| Not every A is B. | ∃x (A(x) ∧ ¬B(x)) |
| Something is A if it is B. | ∀x (B(x) ⇒ A(x)) |
| Something is A only if it is B. | ∀x (A(x) ⇒ B(x)) |
| Something is A if and only if it is B. | ∀x (A(x) ⇔ B(x)) |
| Ada is not a student. | ¬Student(Ada) |
| Ada is either a teacher or a student. | Teacher(Ada) ∨ Student(Ada) |
| Ada may be a poet. | Tentative membership, excluded from inference |

Use “is probably” for a likely membership.  Neither possible nor likely implies a numeric
probability.  Prefix an assertion with “Prove that” for a goal.  Unsupported phrasing and
inconsistent premises produce diagnostics.  Passing validation confirms formal consistency within
solver limits.  It cannot establish the truth of the supplied premises.

## Mathematics and Propositions

In [mathematics.model] the constraints section states premises.  The goals section checks
conclusions.  Their entries have unique names and one expression per line.  Separate infix operators
with a space.  Each symbol has one sort within the module.  Symbols are free constants shared by all
entries.  Entailment must hold for every assignment satisfying the premises.

| Controlled English | MODEL | Interpretation |
| --- | --- | --- |
| x is greater than y. | `x > y` | Integers |
| x is divisible by 3. | `3 ∣ x` | Positive literal divisor |
| x belongs to A. | `x ∈ A` | Set of integers |
| A is a subset of B. | `A ⊆ B` | Equality allowed |
| x is an even integer. | `Even(x)` | Remainder modulo two is zero |
| x is a prime number. | `Prime(x)` | At least two with no divisor strictly between one and x |
| A only if B. | `A ⇒ B` | Boolean implication |
| A if B. | `B ⇒ A` | Reverse implication |
| A if and only if B. | `A ⇔ B` | Biconditional |
| Either A or B. | `A ∨ B` | Inclusive disjunction |
| Either A or B, but not both. | `A ⊕ B` | Exclusive disjunction |
| A and B. | `A ∧ B` | Conjunction |

Bare A and B in Boolean expressions denote propositions.  Use Every or Something for class
statements.  Single capital letters work as standalone propositions.  Negate one with “Not A.”
Integers can also be decimal literals with optional minus sign and no leading zeros.  Prime uses
quantified integer arithmetic, which can exceed solver limits.

## Compare Two Statements

```sh
uv run model equivalent examples/advanced/strong.txt examples/advanced/weak.txt
```

The left statement requires exactly one proposition to be true.  The right accepts either or both.
The result is IMPLIES.  The right_without_left witness sets A and B both true.

Each file denotes the conjunction of its assertions.  Both sides use a common namespace and the same
solver semantics as the compiler.  MODEL checks each side for consistency, searches for a
counterexample in each direction, then checks joint satisfiability.  The JSON response records the
checks.  A sat result has a satisfying interpretation.  An unsat result rules out that combination.
Witnesses use Z3 notation and can omit irrelevant symbols.

| Result | Meaning |
| --- | --- |
| EQUIVALENT | Each side entails the other. |
| IMPLIES | Only the left entails the right. |
| IMPLIED_BY | Only the right entails the left. |
| CONTRADICTORY | Each side is satisfiable separately and the conjunction is impossible. |
| INDEPENDENT | Both can hold together and neither entails the other. |
| UNKNOWN | An input is unsupported, ambiguous, tentative, a goal, ill-typed, or inconsistent, or the solver was inconclusive. |

Every A is B and No A is B can both hold if A is empty. Some A is B supplies an existence claim. The solver checks are evidence, not independent proof certificates. Comparison uses a three-second timeout per check.

## Boundaries

Roundtrip decodes the generated fragment and re-encodes it under the same ontology name.  It
verifies identical compiled representations.  It preserves logical content, including uncertainty
and goals.  Wording, sentence order, repeated assertions, and original pronouns can change.  Keep
--report for those details.  Arbitrary hand-written MODEL programs, imports, nested English clauses,
and unrestricted prose are outside this grammar.  The database stores signed Horn facts and their
consequences.  Graph query patterns match positive predicates.  The solver checks general quantified
claims and symbolic constraints separately.

[mathematics.model]: ../../examples/advanced/mathematics.model
[Socrates passage]: ../../examples/advanced/socrates.txt
