<!--
temporal.md
model/docs/logic

Copyright © 2026 Dagitali LLC.  All rights reserved.

Temporal, contextual, and spatial reasoning examples.

Maintainer Notes
- Preserve interval boundaries and the scope of assumptions.
-->

# Time, Context, and Spatial Reasoning

- [What Did We Know About Alice?](#what-did-we-know-about-alice)
- [Declare a History](#declare-a-history)
- [Compare Intervals](#compare-intervals)
- [Isolate Assumptions](#isolate-assumptions)
- [Spatial Rules](#spatial-rules)
- [Temporal English](#temporal-english)

## What Did We Know About Alice?

Run `uv sync` from the repository root.  The [example database] contains two revisions of the same
ontology.  The [first] records enrollment starting September 2021.  The [correction] moves that date
back to September 2018.

```sh
db=examples/temporal/education.modeldb
uv run model db history "$db" Education
uv run model db query "$db" 'SELECT ?person FROM Education AS OF 1 WHERE ?person is_a Student AT 2020-01-01'
uv run model db query "$db" 'SELECT ?person FROM Education WHERE ?person is_a Student AT 2020-01-01'
uv run model db query "$db" 'SELECT ?person FROM Education WHERE ?person is_a Teacher DURING 2024-01-01 TO 2026-01-01'
uv run model db why "$db" Education 'Alice is_a Student AT 2020-01-01' --at 2
```

The first query finds no match.  The next two return Education.Alice.  An empty result leaves
membership unknown.  The `why` command identifies the source, applicable interval, revision, and
time of recording.

**Transaction time** selects which recorded state to read.  Use `AS OF` with a revision number, or
`--at` with a revision number or an ISO timestamp carrying a UTC offset.  A timestamp includes a
revision recorded at that exact instant.  See [revision selection] for an example across time zones.
The latest revision is the default.

**Valid time** selects the days being described.  Combine the two as shown above.

AT selects one civil day.  DURING selects any match occurring on at least one day in the half-open
window.  All joined patterns and every step of a recursive path must hold together.  Results and
counts deduplicate bindings across time.  Put the time clause before ORDER BY or LIMIT.  Without a
time clause the database returns only timeless facts and their deductions.

## Declare a History

```model
ontology: Education
version: 1
timeline:
  Alice:
    Student:
      from: 2018-09-01
      until: 2022-06-01
    Teacher:
      from: 2024-09-01
      until: present
temporal:
  - Alice.Student before Alice.Teacher
```

A timeline introduces the named individual and role class if needed.  A role can participate in
ordinary inheritance and Horn rules.  Each individual and role has one contiguous interval.  Dates
have Gregorian day precision.  A start is inclusive, an end exclusive.  The marker present denotes
an ongoing interval with no specified end.  Its projection continues into future queries until a
revision changes it.  Write `from` and `until` in either order, or use `at` alone for a single day.
Timeless assertions apply every day.  Avoid asserting a dated role again as a timeless fact.

Use `model lint FILE --json` to locate invalid dates.  For example, changing the enrollment date
above to `2018-02-29` reports `E001` on the `from` field.  An empty or reversed interval points to
the exclusive `until` boundary.

At import, MODEL partitions the calendar at every change and verifies the closure of each interval.
It saves those proofs in the revision's intermediate representation.  Dated queries use SQLite JSON
functions to read the relevant intervals.  The plan omits the snapshot payload.  Storage and
validation cost grow with the number of date boundaries and each closure's size.  Use modest
histories.  Only class membership is directly dated in this release.  Properties and relations can
follow from a dated membership through rules.

## Compare Intervals

Run `uv run model prove examples/temporal/intervals.model`.  This [example] includes leap day,
single-day intervals, and a shared boundary.  For intervals X = [a,b) and Y = [c,d), these
definitions are directional.

| Claim | Condition |
| --- | --- |
| X before Y | b < c |
| X after Y | d < a |
| X meets Y | b = c |
| X during Y | c < a and b < d |
| X overlaps Y | a < c < b < d |
| X starts Y | a = c and b < d |
| X finishes Y | c < a and b = d |
| X equals Y | a = c and b = d |

The lowercase `during` relation means strict containment.  The database `DURING` clause tests for a
nonempty intersection.  A `temporal` goal can compare a named interval from `intervals` with a
timeline entry.  For example, `Alice.Student equals Term` checks both boundaries.  The `ordering`
section accepts only `before` premises between timeline entries, such as
`Alice.Student before Alice.Teacher`.

When the dates are unknown, write `undated` alone under the role.  A date indented beneath
`undated` is an error.  Replace the marker with `at: 2024-02-29` to record a single day.
Unknown endpoints are integer day boundaries constrained by the ordering premises.  MODEL checks
consistency and uses entailment for temporal goals.  An undated entry supplies no dated membership
rows.

## Isolate Assumptions

```sh
uv run model prove examples/temporal/geometry.model
```

The [geometry example] assumes two conditional angle-sum laws for nondegenerate geodesic triangles.
Geometry supplies MetricSpace and both conditionals.  Euclidean adds ParallelPostulate.  Spherical
adds PositiveCurvature.  Each solver receives only the named context and its ancestors.  The two
angle sums follow from the supplied laws.  This example does not derive those laws from geometric
first principles.

A context needs an `extends` parent, a nonempty `assumes` list, or both.  Each field may appear
once, in either order.  The parent can be declared later in the same module.  A child inherits all
ancestor assumptions.  It does not inherit their proof requests.

Write a Boolean name, a negated name such as `¬ParallelPostulate`, or an integer comparison such as
`TriangleAngleSum = 180`.  Put a space on each side of the operator (`=`, `≠`, `<`, `>`, `≤`, or
`≥`).  A conditional takes one or more conditions joined by `∧`, followed by `⇒` and one conclusion.
Each symbol must keep the same type within a context and its inherited assumptions.  Context symbols
are separate from global ontology predicates and symbolic constraints.  The scoped `prove` mapping
assigns lists of obligations to contexts.  Use `proofs` for additional ordinary ground claims.

Run `model lint FILE --json` to locate invalid declarations.  For example, changing
`extends: Geometry` to `extends: Missing` in the geometry example reports `E001` on that `extends`
line.  Using `TriangleAngleSum` as a Boolean goal conflicts with the inherited integer comparisons
and points to the goal itself.

MODEL rejects cycles, missing parents, and inconsistent premises.  Only the entry module’s goals
appear in the proof report.  Support for a contextual proof or refutation identifies assumptions and
their owning contexts.  A solver support set need not be unique or minimal.

Context and interval goals use the same verdicts.  Each solver check has a three-second limit.

| Verdict | Meaning |
| --- | --- |
| `PROVED` | The premises entail the claim. |
| `REFUTED` | The premises entail its negation. |
| `UNKNOWN` | Both the claim and its negation are consistent with the premises. |
| `INCONCLUSIVE` | A necessary check was undecided.  MODEL prints the solver reason. |

For example, two undated intervals without ordering constraints can occur in either order.  Asking
whether one precedes the other gives `UNKNOWN`.  If a timeout prevents a decision, the output
instead reads `INCONCLUSIVE goal … (timeout)`.  An unproved goal gives `model prove` exit status 1.
If the solver cannot establish premise consistency, MODEL stops with exit status 2 before reporting
goal verdicts.

## Spatial Rules

The [spatial ontology] lists relations by domain class under `spatial`.  Each relation and its
inverse share a domain.  Both arguments must belong to that class.

```yaml
classes:
  - Place
  - Site
spatial:
  Place: [inside]
  Site: [above]
```

Here MODEL also declares `contains` for `Place` and `below` for `Site`.  Changing the second row to
`Site: [contains]` would reuse a relation already assigned to `Place`.  MODEL reports the duplicate
on the `Site` row.  Generated names also have to be available in the module's namespace.

| Relations | Rules |
| --- | --- |
| inside / contains | Transitive strict containment and its inverse |
| left_of / right_of | Transitive strict horizontal order and its inverse |
| above / below | Transitive strict vertical order and its inverse |
| adjacent_to | Symmetric, irreflexive |
| intersects / disjoint_from | Both are symmetric when declared under `spatial`. |

The last three predicates have no transitivity rule.  Unlike `inside` and `contains`, `intersects`
and `disjoint_from` are independent declarations.  Use `Place: [intersects, disjoint_from]` to
reject pairs that satisfy both, even when the facts list the two places in opposite orders.  A
predicate declared under `relations` receives no spatial rules from its name alone.

MODEL checks the materialized closure for strict-order cycles and contradictory spatial facts.  It
reasons over asserted relationships without computing coordinates or boundaries.  Run
`uv run model prove examples/temporal/spatial.model` to inspect supporting rules.

## Temporal English

```sh
uv run model understand examples/temporal/alice.txt --temporal --name AliceHistory
uv run model roundtrip examples/temporal/alice.model
echo 'Alice is currently a teacher.' | uv run model understand - --today 2026-12-21 --report
```

| Controlled sentence | Encoding convention |
| --- | --- |
| Alice was a student in 2020. | Full calendar year 2020 |
| Alice became a teacher in 2024. | January 1, 2024 onward |
| Alice was a student before becoming a teacher. | Relative order only, with no invented dates |
| Alice is currently a teacher. | One civil day, frozen at translation |
| Alice was a teacher from 2020 until 2025. | January 1, 2020 through December 31, 2024 |

Use full dates for precise boundaries.  Set `--today` to make `currently` reproducible.  Otherwise
MODEL uses the local system date.  The pronouns `he`, `she`, and `it` require exactly one previously
named individual.  `They` requires clarification even with one preceding name.

Sentences about one person's role can arrive in any date order.  MODEL merges overlapping or
adjacent periods.  A gap is an error only if it remains after the last sentence.  For example, the
third sentence below supplies the missing year.

```sh
echo 'Alice was a student in 2020. She was a student in 2022. She was a student in 2021.' | uv run model understand - --temporal --report
```

The generated timeline runs from `2020-01-01` up to, but excluding, `2023-01-01`.  Report records
stay in sentence order.  Each dated record shows the merged interval containing that observation at
the time MODEL read it.  The second record covers only 2022.  The third covers all three years.

Temporal English is a separate controlled fragment.  Keep general English, spatial rules, and
contextual assumptions in their respective inputs.  Decode and roundtrip cover programs generated by
the temporal translator.  In Python use `compile_time(text, name, today="2026-12-21")` and
`decode_time(source)`.

[correction]: ../../examples/temporal/education.model
[example database]: ../../examples/temporal/education.modeldb
[geometry example]: ../../examples/temporal/geometry.model
[first]: ../../examples/temporal/initial.model
[example]: ../../examples/temporal/intervals.model
[spatial ontology]: ../../examples/temporal/spatial.model
[revision selection]: ../storage/README.md#select-a-revision
