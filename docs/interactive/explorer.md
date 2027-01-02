<!--
explorer.md
model/docs/interactive

Copyright © 2026 Dagitali LLC.  All rights reserved.

Interactive exploration of ontology graphs.

Maintainer Notes
- Verify graph controls against the generated viewer.
-->

# Interactive Knowledge Graphs

- [Explore the Offline Examples](#explore-the-offline-examples)
- [Generate a Snapshot](#generate-a-snapshot)
- [Compare Ontology Versions](#compare-ontology-versions)
- [Reading the Graph](#reading-the-graph)
- [Python and Graph Data](#python-and-graph-data)
- [Verification](#verification)

## Explore the Offline Examples

Open any of these files in a browser directly from the extracted project.  The HTML contains the
graph, styles, and controls.  It works offline.

| File | Try this |
| --- | --- |
| [Version comparison] | Follow the lost support for the theorem about mice to the changed Animals module. |
| [Geometry] | In Inferences, select Tile is a Polygon and choose Trace upstream. Follow the four subclass steps from Square. |
| [Jerry] | In Proofs, open the proof tree for Jerry and follow the mammal rule to its two dictionaries. |
| [Verified comparison] | In Proofs, select the living_tree transfer and trace upstream. Compare the rules behind the two proofs. |
| [Blocked comparison] | Inspect the same transfer. The education ontology lacks the rule that students are people. The translation remains UNKNOWN. |

## Generate a Snapshot

From the MODEL project root, choose a new output filename.

```sh
uv sync
uv run model sync projects/jerry --frozen --offline
uv run model explore projects/jerry/src/main.model -o jerry.html
uv run model explore examples/search/logic.model -o logic.html
uv run model explore examples/logic/affirming-the-consequent.model -o converse.html
uv run model explore examples/analogy/transfer.model -o comparison.html
uv run model explore examples/search/geometry.model --json -o geometry.json
uv run model explore examples/negation.model -o negation.html
uv run model explore examples/math/category.model -o category.html
```

Without `-o` the command writes to standard output.  Exit code 0 means the snapshot was generated
successfully.  A blocked comparison remains explorable.  Use `model analogy verify` or `model prove`
for a pass/fail gate.  Invalid input and file errors return 2.  The command never overwrites a file
supplied with `-o`.

## Compare Ontology Versions

Compare two native first-order ontologies with the same entry namespace.  Each input resolves
imports relative to its own location.  For a package update, keep separate project directories with
their original locks and run `model sync PROJECT --frozen --offline` in each prepared workspace.
Two copies of the entry file that share one updated dependency cannot reconstruct the old version.

```sh
uv run model explore examples/explorer/before/lesson.model --compare examples/explorer/after/lesson.model -o changes.html
uv run model explore examples/explorer/before/lesson.model --compare examples/explorer/after/lesson.model --json
```

Open `changes.html` and select `Lesson.all_mice` in Comparison.  Follow the missing rule
`Animals.mouse_mammal` back to Animals to compare the two source digests.  The lesson itself is
unchanged.  Jerry’s mammal and animal memberships also lose support.  The remaining mammal-to-animal
rule suggests a missing premise for Jerry, but the explorer never asserts it.  The other tabs show
the updated ontology.

The JSON `comparison` object includes changed module pins, claim changes, unresolved ground
goals with candidate premises, and separate checks for each version.

- **Changes** cover differences in ground Horn closure, explicit ground proofs, and named
  first-order goals.  MODEL rechecks both sides against the full premises, so an alternative proof
  can preserve a conclusion.  A removed goal or a rewritten statement is distinct from loss of proof
  for an unchanged claim.  An undeclared ground symbol is marked UNDECLARED.
- **Evidence** shows one set of supporting premises.  UNKNOWN means neither side follows.
  REFUTED requires evidence for the opposite.  INCONCLUSIVE never establishes a loss.
  Missing premises identify removed or modified supports.  Candidate premises are bounded
  backward-search suggestions for open ground claims, not guaranteed repairs.
- **Redundant rules** follow from the remaining premises when tested one at a time.  In this
  example either duplicate rule can be removed individually.  Removing both changes the theory.
- **Empty classes** cannot have a member under the premises.  The two axioms about Myth force
  it to be empty.  A class with no known members can still admit one.

Use `model diff` for RDF statement differences.  This comparison does not enumerate arbitrary
first-order consequences or compare specialized solver results.

## Reading the Graph

Arrows run from supporting information toward consequences in the reasoning views.  Select a node by
clicking or using Tab and Enter.  The inspector shows its full text, status, and links.  Following
an inspector link clears the search and scope filters to reveal its destination.  Search checks
names, kinds, scopes, statuses, and evidence text.  Scope and search filter nodes before tracing, so
clear them to follow a complete path.  Neighbors shows one hop in either direction.  Upstream and
downstream follow every reachable link in the chosen direction.  Drag the background to pan.  Use
the wheel or zoom buttons for detail.  Fit recenters the visible graph and Reset clears filters.

| View | Meaning |
| --- | --- |
| Comparison | With `--compare`, inspect changed claims, previous evidence, missing premises, and changed sources. Check each version for empty classes and redundant rules. |
| Ontology | Named propositions, class inclusion, membership, explicit facts, and domain → predicate → range for declared signatures. General rules can appear in the reasoning views. |
| Inferences | Assertions and their forward-chaining consequences. Each derived fact displays the first replayed derivation. All parents of one rule application are needed together. |
| Proofs | Propositional and first-order proof search with selected supports, including prior lemmas when used. Steps appear in the inspector when available. Open or refuted goals have no incoming proof supports. In analogy plans, the original and translated checks feed a transfer decision. Its two incoming arrows are checks, even when the transfer is blocked. |
| Proof trees | Premises and local assumptions feed intermediate steps, which establish proved conclusions. Reused lemmas share a node. |
| Dependencies | Arrows point from an imported module or dictionary to its importer and show the local alias. |
| Analogies | Correspondences from a plan and their target obligations. The status on a mapped symbol describes the entire mapping. A `checked in` link identifies a symbol mentioned in the obligation. Inspect the obligation for the selected evidence. |

In [Jerry], select the conclusion in Proofs.  Under **Premises**, choose the mouse fact or either
rule to jump directly to it in Proof trees.  The list shows each distinct leaf once, including local
assumptions when used.  To follow the intermediate steps instead, select **View proof tree** on the
conclusion.  On `mammal_animal`, use **Sources** to inspect the Lesson module and its Rodents and
Fauna dictionaries in Dependencies.  Check the version and digest of each dictionary.  Return to the
proof tree with **Back** and trace Jerry’s mammal membership to the mouse fact.  From a derived fact
in Inferences, **View proof tree** traces its Horn parents directly.

The source digest identifies the exact text used for this snapshot, including unsaved editor
changes.  The MODEL format version describes the syntax.  Imported packages also show their locked
version and package digest.  Dictionary metadata includes the publisher and available attribution.
The import graph includes unused imports.  Individual Horn facts and rules link only to the
dictionaries they reference.

Open `converse.html` and select `P` in Ontology.  The inspector shows the qualified name
`AffirmingTheConsequent.P`.  Declaring a proposition leaves its truth value open.  In Proofs,
`converse` remains UNKNOWN because `Q` and `P → Q` do not establish `P`.

In `logic.html`, select `bird_animal` in Proofs.  The first step cites assumption 1 and shows the
assumed claim that the object is a bird.  Assumption numbers are local to each proof step.  They do
not refer to approved premises in an interactive learning session.

In the [Geometry] snapshot, trace upstream from `tile_shape` in Proofs.  Select the Fact node to see
the declaring namespace, source line, and qualified statement.  The namespace identifies where the
fact came from.  Its kind stays Fact even when the ontology is named `rule`.

In `negation.html`, select `3` in Ontology.  It is the numeric value in the negative assertion about
Tile's side count.  In `category.html`, search Inferences for `A is an object of Chain`.  The short
label uses the domain's wording.  The inspector retains the qualified names.

Repeated requests for the same goal share one proof node and one set of steps.  For example, listing
`Tile is_a Polygon` twice under `proofs` in the geometry example shows one goal in the Proofs view.

Empty views are omitted.  If every view is empty, `explore` raises `ValueError` and the CLI
returns 2.  The explorer covers object relationships, named propositions, Horn
closure, proof-search goals, and analogy plans.  It does not visualize every specialized solver or
enumerate alternative proofs.  The layout is intended for small and medium graphs.  Cycles and dense
graphs can have overlapping links.  Use the inspector for every labeled connection.

Snapshots embed ontology names, statements, and proof details.  Regenerate after edits and review
before sharing.  The older `model graph` command remains available for RDF and provenance browsing.
The explorer reads the source header when loading an ontology.

## Python and Graph Data

```python
from pathlib import Path
from modellang_core import explore, explorer_html

data = explore(Path("examples/search/logic.model"))
html = explorer_html(data)
versions = explore(Path("examples/search/logic.model"), compare="examples/search/open.model")
for view in data["views"]:
    print(view["title"], len(view["nodes"]), len(view["edges"]))
```

Each view owns zero-based node IDs.  Each edge has source and target IDs and a label.  IDs are local
to a single snapshot.  Status at the top level describes an analogy plan only.  Inspect individual
proof statuses for an ordinary ontology.  A proved node’s `tree` points into Proof trees.  When
present, `sources` lists IDs in Dependencies, starting with the declaring source followed by
referenced dictionaries.  The optional `line` is the reported premise location in that first source.
Dependency nodes expose `namespace`, `sha256`, `formatVersion`, and optional `package` metadata.

## Verification

Run the explorer suites in the project environment.

```sh
python -m pytest tests/unit/interactive/test_u_explorer.py tests/integration/interactive/test_i_explorer.py
python -m pytest tests/unit/interactive/test_u_comparison.py tests/integration/interactive/test_i_comparison.py
```

Run `make check-release` to test graph rendering outside the checkout with both Python
distributions.  To test the controls with jsdom 21 installed, run
`node tools/test_explorer.cjs examples/explorer/transfer.html` and repeat for partial.html,
jerry.html, and changes.html.  The test executes the supplied HTML, so use only trusted examples.

[Version comparison]: ../../examples/explorer/changes.html
[Geometry]: ../../examples/explorer/geometry.html
[Jerry]: ../../examples/explorer/jerry.html
[Blocked comparison]: ../../examples/explorer/partial.html
[Verified comparison]: ../../examples/explorer/transfer.html
