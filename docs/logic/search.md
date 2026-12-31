<!--
search.md
model/docs/logic

Copyright © 2026 Dagitali LLC.  All rights reserved.

Automatic proof search and interpretation of search results.

Maintainer Notes
- Distinguish exhausted search bounds from refutations.
-->

# Automatic Proof Search

- [Search for a Geometry Proof](#search-for-a-geometry-proof)
- [Request a Strategy in Source](#request-a-strategy-in-source)
- [Run a Separate Search](#run-a-separate-search)
- [How MODEL Checks the Result](#how-model-checks-the-result)
- [Python and Database History](#python-and-database-history)

## Search for a Geometry Proof

From the repository root or the root of the extracted source archive, run `uv sync` and try a
focused search.

```sh
uv run model search examples/search/geometry.model --goal tile_shape
```

[Geometry] defines a tile as a square.  MODEL first establishes the universal theorem that every
square is a polygon.  It assumes an arbitrary square and derives three local lemmas, in order.

1. The square is a rectangle.
2. The rectangle is a parallelogram.
3. The parallelogram is a quadrilateral.

The fourth hierarchy edge establishes that the quadrilateral is a polygon.  Only four of the eight
available premises are needed.  The facts about mammals play no role.  MODEL then proves that the
tile is a polygon in one step using its membership and the verified universal theorem.  The
intermediate claims about the arbitrary square never become global facts.

The longer path proves a rule for any square.  Only after that proof succeeds does the search
combine the rule with the fact about Tile.  This is where the two goals meet.

```mermaid
flowchart TD
    S["Assume Square(x)"] --> R["Rectangle(x)"]
    R --> P["Parallelogram(x)"]
    P --> Q["Quadrilateral(x)"]
    Q --> G["Polygon(x)"]
    G --> U["square_polygon: every square is a polygon"]
    U --> T["tile_shape: Polygon(Tile)"]
    F["Square(Tile)"] --> T
```

## Request a Strategy in Source

```model
ontology: Shapes
version: 1
classes:
  Polygon:
    Rectangle:
      Square
theorems:
  inclusion: ∀ ?x. Square(?x) ⇒ Polygon(?x)
strategies:
  inclusion: automatic
```

Use `automatic` as an inline strategy on a named formula lemma or theorem.  It
takes no manual steps.  The usual `model prove` and `model run` commands invoke search for those
names.  Explicit strategies on other goals keep their existing semantics.  A proved automatic lemma
or theorem becomes available to later goals during that run.  Search does not edit the source.

## Run a Separate Search

```sh
uv run model search examples/search/logic.model --goal nonanimal --json
uv run model search examples/search/arithmetic.model
uv run model search examples/search/geometry.model --budget 1
```

Use `-` to read a self-contained ontology from standard input.  Supply a path for imports.  This
example reports UNKNOWN and exits with 1 because the premises leave the goal open.

```sh
uv run model search - --goal bird_animal --json < examples/search/open.model
```

The standalone command runs automatic search on first-order formula goals, Horn theorems, and ground
proof requests in linked first-order MODEL files.  It does not require a strategies section.  Source
validation still applies.  Use `model prove` for dedicated probability, modal, and recursive
induction sections or to check a supplied strategy.

With no filter, search visits goals in compiler order.  It may reuse earlier successful lemmas and
theorems.  For a named lemma or theorem, pass its unique short name (`tile_shape`) or qualified name
(`Geometry.tile_shape`).  For an unnamed ground request, copy the complete `name` from the JSON
report and quote it as one argument.

```sh
uv run model search examples/modules/reading.model --json
uv run model search examples/modules/reading.model --goal 'Reading.Alice is a Reading.Person'
```

Here `Person` names a class.  It cannot select the statement about Alice.  A missing or ambiguous
goal exits with code 2.  If identical requests share a name, omit `--goal` to see all of them.

A focused search tries earlier goals sharing vocabulary with the requested one, then reports only
the prerequisites actually used.  An unproved goal never supplies evidence.  Cycles in the rules
cannot prove a fact by themselves.

| Goal form | First strategy attempted |
| --- | --- |
| Universal arithmetic over Natural | Base at zero and successor by induction |
| Conjunction | Prove each conjunct |
| Boolean equivalence | Prove both implications |
| Disjunction | Split on the first alternative and its negation |
| Negated conclusion under one assumption | Contraposition |
| Other negated conclusion | Contradiction |
| Atomic membership or relation | Backward chaining with local lemmas |
| Other goals | Direct entailment |

[Logic] demonstrates lemma reuse, contraposition, and conjunction.  [Arithmetic] includes a proof
that the product of consecutive natural numbers is even.

## How MODEL Checks the Result

The prover checks consistency of the complete linked premises before search.  A contradictory
ontology is an error.  The search collects premises connected to the goal through shared logical
symbols and gives priority to previously checked lemmas and theorems.  Backward chaining matches an
atomic conclusion against implication heads whose variables can all be bound.  It searches for the
required inputs, checks each derived claim, and discards unused branches.  It explores at most 128
candidate expansions with a depth limit of 12 per goal.

Each accepted solver obligation requires two successful checks.  First the selected premises and
negated obligation must be unsatisfiable.  MODEL then takes the supporting subset identified by Z3
and repeats the check in a fresh Z3 solver with only those inputs.  The subset may contain redundant
premises.  The report is an explanation of solver checks, not a portable kernel certificate.

When a specialized strategy fails, search can try direct entailment and the full premise set within
the remaining budget.  A refutation requires the premises to entail the negation.  If the budget
runs out before replay completes, the goal stays UNKNOWN.  The geometry search with `--budget 1`
exercises this case.

For a direct first-order claim, the optional `explanation` field can show a ground instance of a
supporting universal rule or observations from a countermodel.  Only a check against the full
premises can supply a countermodel.  A failed intermediate step cannot establish one.  A timeout or
exhausted budget supplies a reason and leaves the search unresolved.

| Result | Interpretation |
| --- | --- |
| PROVED | The strategy discharged every required obligation. |
| REFUTED | The statement is inconsistent with the checked premises. |
| UNKNOWN | Neither direction was established, or a resource limit intervened. |

The default budget is 64 solver calls per attempted goal, including replays.  Use an integer
from 1 through 512.  For example, `square_polygon` takes four checks and four replays.  With
`--budget 7`, the last replay cannot run.  The report returns UNKNOWN with the reason
`solver budget exhausted`.  With `--budget 8`, the proof completes.

Each search call has a 1.5-second timeout.  Validation and initial consistency checks are separate.
A focused search may also spend a budget on each earlier candidate.  Exit codes are 0 for all
requested goals proved, 1 for an unresolved or refuted goal, and 2 for invalid input.  JSON includes
the methods attempted, number of checks, selected premise labels, assumptions, intermediate claims,
dependencies, and any reason for an unresolved result.  With `--goal`, the JSON array contains one
report with the earlier proofs it used under `prerequisites`.  Text output prints those proofs
before the requested result.

## Python and Database History

```python
from pathlib import Path
from modellang_core import search_proofs

path = Path("examples/search/geometry.model")
report = search_proofs(path.read_text(encoding="utf-8"), path, goal="tile_shape")[0]
print(report["status"], report["selected"])
```

The Python helper returns a list even when you select one goal.  It raises `ValueError` for
invalid selectors and budgets, including Boolean and fractional budgets.  Check the returned
`status` for a refutation or an unresolved search.

Importing a file with an automatic strategy records the standalone search reports for the entry's
first-order goals.  A stored report belongs to that revision.  Retrieving it does not rerun the
search.  Reports are also in JSON exports and available through `Database.search(scope, at=None)`.

```sh
uv run model db search examples/search/examples.modeldb Logic --at 1
uv run model db search examples/search/examples.modeldb Logic
```

[Revision one] says every bird is feathered.  Whether every bird is an
animal remains UNKNOWN.  Revision two adds the axiom that every feathered thing is an animal.  This
closes the proof and supplies a reusable lemma.

[Arithmetic]: ../../examples/search/arithmetic.model
[Geometry]: ../../examples/search/geometry.model
[Logic]: ../../examples/search/logic.model
[Revision one]: ../../examples/search/open.model
