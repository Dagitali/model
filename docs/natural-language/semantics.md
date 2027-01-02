<!--
semantics.md
model/docs/natural-language

Copyright © 2026 Dagitali LLC.  All rights reserved.

Contextual meaning and reference resolution in controlled language.

Maintainer Notes
- Use the same dictionary when comparing translations.
-->

# From Controlled Language to Meaning

MODEL uses a contextual grammar for English and Spanish.  Use one complete sentence per line.  Names
such as Ada, Bea, and Desk are case-sensitive identifiers.  Labels such as pupil and student are
interchangeable when the dictionary maps them to the same class.  Use the same dictionary on both
sides of a comparison.

- [Compare Two Accounts](#compare-two-accounts)
- [Resolve References Deliberately](#resolve-references-deliberately)
- [Quantification and Exceptions](#quantification-and-exceptions)
- [Time and Space](#time-and-space)
- [Uncertainty](#uncertainty)
- [Review Machine Suggestions](#review-machine-suggestions)
- [Check an AI-Generated Claim](#check-an-ai-generated-claim)
- [Compatibility and Python API](#compatibility-and-python-api)

## Compare Two Accounts

Run these commands after `uv sync` from the project root.

```sh
uv run model compare examples/semantics/campus.en.txt examples/semantics/campus.es.txt --lang en --to es
uv run model normalize examples/semantics/campus.en.txt
uv run model encode examples/semantics/campus.en.txt --semantic --name Campus > campus.model
uv run model decode campus.model --lang es
uv run model translate examples/semantics/scene.es.txt --semantic --lang es --to en
uv run model prove examples/semantics/scene.model
```

The first command compares the complete English and Spanish accounts.  The two result lists show
statements unique to each side.  Exit code zero means the comparison ran successfully.  Read the
equivalent Boolean for the result.

Normalization resolves references in input order, canonicalizes inverse expressions and symmetric
membership statements, includes required spatial and temporal types, removes duplicates, and sorts
rows.  Each row contains the mode, subject, predicate, and object.  For example, “Bea is a pupil”
and “Bea es un estudiante” both yield the following row.

```json
["fact", "Bea", "isa", "Student"]
```

A question uses ask and a tentative classification uses possible or likely.  A universal exception
has mode except:Bea.  Some A are B and some B are A have the same existential meaning.  No A is B
also permits reversal.  All A are B and some A are not B preserve direction.

Compare checks equality of normalized statements within the selected vocabulary.  It does not search
for arbitrary logical equivalence, infer synonyms from unlabeled text, or compare arbitrary
theories.  For example, adding a logically redundant assertion can change the comparison.  Use diff
for ontology graphs within the graph exchange profile.

## Resolve References Deliberately

| Input | Interpretation |
| --- | --- |
| Ada is a teacher. Then on the next line, She is a person. | The previous affirmative fact named only Ada. |
| The student is a person. | Exactly one individual must have been identified as a student in this paragraph. |
| Here diamond means rhombus. | Narrow the existing dictionary sense for following sentences in this document. |
| S is a diamond [Gemstone]. | Resolve this single occurrence explicitly. |
| Bea is mentored by Ada. | Same direction as Ada mentors Bea. Include their teacher and student types. |

Subject pronouns resolve only when the immediately preceding affirmative fact identifies exactly one
individual.  A blank line clears pronoun and description context.  A direct class assertion supplies
a description.  The parser never guesses a referent from gender or imports facts from outside the
text.  Unsupported references and ambiguous labels produce errors.  Use explicit names across
paragraph boundaries.

## Quantification and Exceptions

| Controlled English | Logical reading |
| --- | --- |
| Every student is a person. | ∀x (Student(x) ⇒ Person(x)) |
| No student is a teacher. | ∀x (Student(x) ⇒ ¬Teacher(x)) |
| There exists a student who is a teacher. | ∃x (Student(x) ∧ Teacher(x)) |
| Not every student is a teacher. | ∃x (Student(x) ∧ ¬Teacher(x)) |
| Every student except Bea is a teacher. | ∀x ((Student(x) ∧ x ≠ Bea) ⇒ Teacher(x)) |
| Ada is distinct from Bea. | Ada ≠ Bea |
| Ada does not mentor Bea. | ¬mentors(Ada, Bea) |

The exception alone makes no claim about Bea's membership.  The solver allows different names to
denote the same individual.  To apply an exception rule to another student, include a distinction
when it matters.

Try `uv run model prove examples/semantics/campus.model`.  The first question is proved and the
second is UNKNOWN, so this teaching example intentionally exits with status 1.  Replace “Not every
person is a student” in the English input with “Not every student is a teacher” and encode it again.
The second answer changes to REFUTED because Bea must now be the counterexample.

## Time and Space

| Forward reading | Inverse reading | Canonical fact |
| --- | --- | --- |
| A occurs before B. | B follows A. | A before B |
| A is inside B. | B contains A. | A inside B |
| A is left of B. | B is to the right of A. | A leftOf B |

Event ordering is transitive and irreflexive.  The compiler emits the corresponding rule and axiom.
A cycle fails consistency checking.  Spatial facts are directional and use one shared frame of
reference.  Spatial transitivity, coordinates, dates, durations, and time zones are outside this
grammar.  Positive facts type their two arguments as Event or Object.  Questions and denials do not
assert those memberships.  Reserve before, inside, and leftOf for these meanings in custom
dictionaries.

## Uncertainty

“Bea might be a teacher” and “Bea is probably a teacher” use different qualitative labels.  Each
line below shows one allowed form.

```yaml
uncertain:
  claim_1: possible Bea is_a Teacher
  claim_2: likely Ada is_a Student
```

Individuals and classes must be declared.  Records appear in the IR and survive formatting and
translation.  They supply no positive or negative proof premise.  No numerical probability is
assigned.  The provenance score annotates an asserted fact, which still participates in proofs.
Strict graph export rejects pending statements.  Explicit --project can omit them with a warning.

## Review Machine Suggestions

The supplied adapter is a deterministic demonstration.  It makes no network requests.  For a
model-backed provider see [the local adapter instructions].  Only run trusted adapter programs.
They receive the submitted text and vocabulary.

```sh
uv run model suggest examples/semantics/review.txt --semantic --adapter examples/semantics/demo_adapter.py > proposals.json
uv run model review proposals.json --accept 2 > selected.model
uv run model decode selected.model --lang es
```

Inspect the original text, proposed sentence, and normalized row before accepting.  Numbers are
one-based.  Use --accept 1,2 for both proposals.  The second proposal alone produces a pending
statement about Bea.  Unselected rows are excluded.  Review re-parses selected sentences, compares
their normalized rows, reapplies the suggestion checks, and validates the combined ontology.  It
never runs the provider.  The report is editable and carries no authentication.  Preserve the
original materials.  For prose the parser cannot recognize, a human must check whether the proposed
paraphrase is faithful.  Proposals should be self-contained and use explicit names.

## Check an AI-Generated Claim

Use the offline adapter to preview a rule, a fact, and a proposed conclusion.  Inspect the saved
report before deciding which translations preserve the original wording.

```sh
uv run model suggest examples/semantics/claims.txt --adapter examples/semantics/demo_adapter.py > claims.json
cat claims.json
```

The report shows `translation_status` as `PENDING` and `proof_status` as `NOT_RUN`.  The rule says
every square is a rectangle.  The fact says S is a square.  Row 3 proposes that S is a rectangle.

```sh
uv run model review claims.json --accept 2,3 --claim 3
uv run model review claims.json --accept 1,2,3 --claim 3
```

Both calls report `APPROVED` for the selected translations.  The first returns `UNKNOWN` because the
rule is absent.  The second returns `PROVED` with rows 1 and 2 as premises.  `REFUTED` means the
premises establish the opposite.  `INCONCLUSIVE` means the solver could not decide in its budget.
Read `proof_status` to determine the outcome.  A successful command means the check ran.

Include the target in `--accept`.  With `--claim`, MODEL checks that row as a separate obligation in
a temporary theory and returns JSON.  A duplicate premise cannot supply the claim itself.  Questions
and uncertain statements cannot serve as supporting premises.  Decisions and verdicts written into
the input report grant no approval.  Use the exact report you inspected and keep the adapter
separate from the decision about which rows to trust.

Without `--claim`, review compiles all selected rows in their original roles.  To save just the two
approved premises, run `uv run model review claims.json --accept 1,2 > premises.model`.

## Compatibility and Python API

Use `--semantic` with `encode`, `translate`, or `suggest` for discourse resolution and semantic
templates.  The adapter rewrites “Squares count as rectangles” as “Every square is a rectangle.” The
proposed sentence needs no flag.  Both encoding modes write `version: 1`.  The `normalize`,
`compare`, and `review` commands already use semantic parsing.

Python callers can use `compile_text(text, semantic=True)`,
`translate(text, "en", "es", semantic=True)`, `normalize(text)`, `compare(left, right, "en", "es")`,
and `review(report_json, "2", "Example")` from `modellang_core.natural_language.translation`.  To
check a claim directly in Python, use the same saved report and explicit selections.

```python
from pathlib import Path

from modellang_core.natural_language.translation import review_claim

report = Path("claims.json").read_text(encoding="utf-8")
result = review_claim(report, "1,2,3", claim=3)
print(result["translation_status"], result["proof_status"])
```

[the local adapter instructions]: README.md
