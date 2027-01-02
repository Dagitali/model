<!--
worked-examples.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Worked examples, command reference, and reasoning techniques.

Maintainer Notes
- Order examples by prerequisite knowledge within each subject.
- Run checkout examples from the repository root.
- Keep file paths and expected results synchronized with the example index.
-->

# MODEL Worked Examples

Start with the [quickstart] for an interactive proof.  For the examples below, open a checkout or
extracted source archive and run `uv sync` from its root.  Run commands from that directory.  If the
environment is inactive, use `uv run model` for `model` and `uv run python` for `python3`.  Choose a
fresh filename for generated output to avoid overwriting existing files.

The [example index] pairs runnable files with commands and expected results, including a case where
the available evidence leaves a question open.

Follow the sections in order or start with a familiar subject.  The first examples use everyday
relationships and measurements.  Later examples ask you to choose assumptions, compare models, and
verify general claims.

- [Foundations](#foundations)
  - [Geometry and Everyday Reasoning](#geometry-and-everyday-reasoning)
    - [A First Proof](#a-first-proof)
    - [Define Classes and Explain a Conclusion](#define-classes-and-explain-a-conclusion)
    - [Keep the Subject in Context](#keep-the-subject-in-context)
    - [Investigate an Unknown Answer](#investigate-an-unknown-answer)
    - [One Ontology, Two Layouts](#one-ontology-two-layouts)
  - [Biology and Earth Science](#biology-and-earth-science)
    - [Biology](#biology)
    - [Geology](#geology)
    - [Meteorology](#meteorology)
  - [Physics and Chemistry](#physics-and-chemistry)
    - [SI Units and Dimensional Analysis](#si-units-and-dimensional-analysis)
    - [Classical Mechanics](#classical-mechanics)
    - [Astronomy](#astronomy)
    - [Chemistry](#chemistry)
  - [Algebra and Algorithms](#algebra-and-algorithms)
    - [Algebra and Proof Construction](#algebra-and-proof-construction)
    - [Trace a Binary Search](#trace-a-binary-search)
- [Applied Reasoning](#applied-reasoning)
  - [Mathematics and Logic](#mathematics-and-logic)
    - [Mathematical Structures](#mathematical-structures)
    - [Propositional Logic](#propositional-logic)
    - [First-Order Logic](#first-order-logic)
    - [Construct a Proof Interactively](#construct-a-proof-interactively)
    - [Check a Proof](#check-a-proof)
    - [Prove Formulas by Induction](#prove-formulas-by-induction)
  - [Probability and Uncertainty](#probability-and-uncertainty)
    - [Fuzzy Logic](#fuzzy-logic)
    - [Reason About Uncertainty](#reason-about-uncertainty)
  - [Language and Meaning](#language-and-meaning)
    - [From Two Languages to One Proof](#from-two-languages-to-one-proof)
    - [Translate and Compare English Statements](#translate-and-compare-english-statements)
    - [Compare Meanings](#compare-meanings)
    - [Build an Ontology from a Document](#build-an-ontology-from-a-document)
  - [Computer Science and Data Management](#computer-science-and-data-management)
    - [Explore a Knowledge Graph](#explore-a-knowledge-graph)
    - [Query an Ontology](#query-an-ontology)
    - [Explore Time and Context](#explore-time-and-context)
    - [Unified Reasoning](#unified-reasoning)
    - [Exchange Knowledge Graphs](#exchange-knowledge-graphs)
- [Advanced Topics](#advanced-topics)
  - [Information and Causality](#information-and-causality)
    - [Information Theory](#information-theory)
    - [Causal Inference](#causal-inference)
  - [Modal Logic](#modal-logic)
    - [Explore Possible Worlds](#explore-possible-worlds)
    - [Knowledge and Belief](#knowledge-and-belief)
  - [Abstract Mathematics and Automated Reasoning](#abstract-mathematics-and-automated-reasoning)
    - [Category Theory](#category-theory)
    - [Discover and Test Conjectures](#discover-and-test-conjectures)
    - [Find a Proof](#find-a-proof)
    - [Transfer a Theorem Across Domains](#transfer-a-theorem-across-domains)
    - [Translate and Verify Lean 4 Declarations](#translate-and-verify-lean-4-declarations)
- [Language Tools](#language-tools)
  - [Explore Proofs in VS Code](#explore-proofs-in-vs-code)
  - [Converting Files](#converting-files)
  - [Public SDK](#public-sdk)
  - [Typed Modules](#typed-modules)
  - [Resolve and Build a Package](#resolve-and-build-a-package)
  - [Core Examples and Regression Suite](#core-examples-and-regression-suite)
- [Command Reference](#command-reference)
- [Design Boundaries](#design-boundaries)
  - [Limits](#limits)
- [References](#references)

## Foundations

Start with a single fact or measurement.  Predict the result, run the command, and compare your
prediction with the evidence MODEL reports.

### Geometry and Everyday Reasoning

#### A First Proof

Save this example as `square.model`.

```model
ontology: Demo
version: 1

imports:
  geo: std.geometry

instances:
  S: geo.Square

theorems:
  four_sides: geo.sides(S, 4)
```

Run `uv run model prove square.model`.  A square is a rectangle and a rhombus, both subclasses of
quadrilateral.  The imported ontology gives every quadrilateral four sides.  Try changing 4 to 5.
With no uniqueness or exclusion axiom, that new claim is UNKNOWN.

#### Define Classes and Explain a Conclusion

MODEL supports [class definitions and controlled English].  Try a short argument about squares, then
verify the class hierarchy and inherited properties in the geometry example.

```sh
uv run model encode --concepts examples/concepts/classes.txt --name Shapes > shapes.model
uv run model reason shapes.model
uv run model prove examples/concepts/geometry.model
uv run model roundtrip examples/concepts/classification.model
```

#### Keep the Subject in Context

Start `uv run model` and enter these statements one at a time.

```text
A square is a rectangle.
It has four equal sides.
Is it also a rhombus?
```

Here “it” means an arbitrary square.  The answer is UNKNOWN until a rule connects the two properties
to Rhombus.  Try `uv run model < examples/repl/context.repl` in a POSIX shell to see that proof and
a clarification between two individuals.  Use `:context` to inspect the current subject and session
aliases.

#### Investigate an Unknown Answer

After an UNKNOWN answer, type `:learn`.  MODEL tests possible premises on a copy.  Check each
proposal against your domain before using `:approve 1`, or dismiss the list with `:reject`.  Type
`Why?` to see which approved premises the proof uses.  Run
`uv run model < examples/repl/learning.repl` in a POSIX shell for the [guided example].

Preview the consequences of removing an approved assumption with `:impact 1`.  Use `:retract 1` to
apply the change and `:undo` to restore it.  Try `uv run model < examples/repl/revision.repl` to see
how an independent proof keeps one conclusion valid.  See [Revising assumptions].

#### One Ontology, Two Layouts

Save this example as `demo.model`.

```model
ontology: Geometry
version: 1
declarations: implicit

is_a:
  Square: Rectangle
  Rectangle: Quadrilateral

has_a:
  Quadrilateral:
    side_count: 4

instances:
  S: Square

theorems:
  four_sides:
    given: ?x is_a Square
    prove: ?x has_a side_count 4

proofs:
  - S has_a side_count 4
```

Run `python3 model.py run demo.model`.  The theorem checks an arbitrary square.  The proof checks S.
Delete the instances and proofs sections and the universal theorem still succeeds.  Delete the
Rectangle-to-Quadrilateral relationship and the theorem becomes UNKNOWN.

Replace the is_a block with the following table for the same result.

```text
is_a{subclass,superclass}:
  Square,Rectangle
  Rectangle,Quadrilateral
```

For multiple inheritance use `Square: [Rectangle, Rhombus]`.  Each parent contributes its rules.  In
examples/shapes.model, the number of right angles comes from Rectangle and the number of equal sides
comes from Rhombus.

### Biology and Earth Science

#### Biology

Try `model run examples/sciences/biology.model` or
`model biology lineage examples/sciences/biology.model Luna`.  In the REPL, load the file and ask
`Is MuscleCell part of LunaHeart?` followed by `Why?`.  See [Biology] for taxonomic ranks, direct
components, and nested anatomical relationships.

#### Geology

Try `model geology time 155 ± 3 Ma` and `model prove examples/sciences/geology.model`.  The
[geology guide] shows how a section can establish which layer is older even when measured ages
overlap.

#### Meteorology

Try `model meteorology compare examples/sciences/meteorology.model Local with Reference`.  See how
two sources express the same station pressure in different units and time zones in the
[meteorology guide].

### Physics and Chemistry

#### SI Units and Dimensional Analysis

Try `model si convert 1 km to m`, `model si check N against 'kg*m/s^2'`, and
`model run examples/sciences/si.model`.  Inside the REPL type `:help si`.  Read the [SI guide] and
the [release roadmap][roadmap].  For measurement scripts, see the [new command grammar].

#### Classical Mechanics

Try `model physics check 'F = m*a'`, `model physics laws`, or
`model run examples/sciences/physics.model`.  In the REPL use `:help physics`.  The [physics guide]
explains the difference between dimensional checks and proof obligations.  See the [roadmap] for
delivered and planned releases.

#### Astronomy

Trace the Moon's orbit with `model astronomy orbit examples/sciences/astronomy.model Moon`.  Use
`model astronomy light-time 1 au` to compute a one-way travel time in vacuum.  See the
[astronomy guide] for the distinction between a direct orbit and membership in a larger system.

#### Chemistry

Try `model chemistry count 'Ca(OH)2'`, `model chemistry balance 'Fe + O2 -> Fe2O3'`, or
`model run examples/sciences/chemistry.model`.  Inside MODEL use `:help chemistry`.  See the
[chemistry guide] for formula-based proofs, mass conversions, and stoichiometry.

### Algebra and Algorithms

#### Algebra and Proof Construction

Use `python3 model.py` or `uv run model` for these examples.

Start by factoring `x^2 - 5*x + 6`.  Compare the factors with the solutions of the quadratic
equation.  Then move from individual calculations to divisibility and induction.

```sh
python3 model.py run examples/algebra/polynomials.model
python3 model.py run examples/algebra/divisibility.model
python3 model.py run examples/algebra/induction.model
```

[The algebra guide] covers symbolic calculations, exact solution sets, integer operations, four proof
methods, and examples of unsuccessful proofs.  Try changing the induction example to a false
assertion.  Use run to test each proof.  The check command checks inputs and consistency only.

#### Trace a Binary Search

Run `model computer-science trace examples/sciences/computer_science.model Lookup` to inspect each
binary search probe.  The [computer science guide] explains how to supply an index trace and prove
the outcome of a particular search.

## Applied Reasoning

These examples use variables, sets, relations, and probability.  Follow a proof step by step, then
try changing a premise or a piece of evidence.

### Mathematics and Logic

#### Mathematical Structures

Run these examples after installing Z3.  They build from finite sets to functions, relations, and
quantified arithmetic.

```sh
python3 model.py run examples/math/sets.model
python3 model.py run examples/math/functions.model
python3 model.py run examples/math/relations.model
python3 model.py run examples/math/numbers.model
```

[The mathematics guide] covers mathematical expressions.  Use evaluate for calculated values and theorems
for claims.  The finite evaluator uses exact fractions.  Numeric quantifiers over infinite domains
go to Z3.  Use check for consistency and run to test the claims.

#### Propositional Logic

Both files assume `P → Q`.  The first also assumes `P`, and the second assumes `Q`.  Which premise
lets you derive a new conclusion?

```sh
uv run model explain examples/logic/propositions.model
uv run model explain examples/logic/affirming-the-consequent.model
uv run model truth-table examples/logic/propositions.model 'P → Q' --max-rows 4
```

The first explanation derives `Q` by modus ponens.  The second shows why `P` does not follow.  Set
`P` to false and `Q` to true.  Both premises hold, but the proposed conclusion is false.

The truth table includes all four assignments, even those excluded by the axioms.  The implication
is false only when `P` is true and `Q` is false.  See [logic guide] for equivalence and normal forms.

#### First-Order Logic

```sh
python3 model.py check examples/logic/geometry.model
python3 model.py run examples/logic/geometry.model
python3 model.py run examples/logic/mentors.model
```

The first-order examples use Z3 locally.  Try removing one axiom from a copy of the geometry example
and see which conclusions still follow.  Then compare these two ways to reason about mice.

```sh
uv run model understand examples/advanced/mice.txt --report
uv run model prove examples/advanced/mice.model
uv run model prove examples/logic/quantifiers.model
```

The English question “Is Jerry small?” becomes a goal.  The first proof applies the rule for all
mice to Jerry.  The quantified example goes further by proving that exactly one mouse is small.
Remove `at_most_one` from a copy and run it again.  Jerry still establishes existence, but a second
small mouse is possible, so `exactly_one` becomes `UNKNOWN` and the command exits with status 1.

Run `uv run model prove examples/logic/counterexamples.model` to compare an open question with a
refuted claim.  A small individual could be something other than a mouse, so the converse is
`UNKNOWN`.  The explicit premise `¬Cat(Jerry)` makes `Cat(Jerry)` impossible, so that theorem is
`REFUTED`.  Expect exit status 1.  See [logic guide] for the solver checks behind these verdicts.

#### Construct a Proof Interactively

```sh
uv run model construct examples/construct/geometry.model
```

Try `choices`, `apply as_rhombus`, and `hint`.  Use `next` to take one verified step or `undo` to
try another path.  The [guided proof tutorial] covers all goals, saved sessions, and replayable
certificates.

#### Check a Proof

```sh
uv run model explain examples/proofs/squares.model
uv run model prove examples/proofs/squares.model --certificate
uv run model verify examples/proofs/squares.modelproof --against examples/proofs/squares.model
uv run model prove examples/proofs/foundations.model
```

See [Proof construction and replay] for explicit scripts, the standalone kernel, portable artifacts,
Lean 4 export, and the limits of each proof method.

#### Prove Formulas by Induction

[Inductive reasoning] checks polynomial formulas against explicitly defined recurrences and proves
identities on recursive structures.  The triangular example reuses a polynomial generated by the
discovery engine.

```sh
uv run model prove examples/induction/triangular.model
uv run model prove examples/induction/trees.model
uv run model db induction examples/induction/examples.modeldb Triangular --at 1
```

### Probability and Uncertainty

#### Fuzzy Logic

Run `model fuzzy degree examples/math/fuzzy.model Warm at 24` to measure how well 24°C fits the
example's definition of warmth.  The [fuzzy logic guide] covers membership functions, logical
operators, and alpha cuts.

#### Reason About Uncertainty

[Probability reasoning] computes exact probabilities, updates a binary hypothesis from evidence, and
checks probability identities across all distributions over up to ten Boolean events.

```sh
uv run model run examples/probability/weather.model
uv run model probability explain examples/probability/manufacturing.model 'posterior(Manufacturing)' --digits 6
uv run model prove examples/probability/identities.model
```

### Language and Meaning

#### From Two Languages to One Proof

```sh
uv run model encode examples/language/shapes.en.txt --lang en --name Shapes > english.model
uv run model encode examples/language/shapes.es.txt --lang es --name Shapes > spanish.model
uv run model prove english.model
uv run model decode english.model --lang es
uv run model translate examples/language/people.en.txt --lang en --to es
```

Both encodings produce the same program.  Read [Natural language] for supported sentence forms,
custom dictionaries, ambiguity handling, and the optional local chat adapter.

#### Translate and Compare English Statements

The [advanced English guide] covers paraphrases, quantifiers, references, mathematical constraints,
and counterexamples.

```sh
uv run model understand examples/advanced/socrates.txt --report
uv run model prove examples/advanced/mathematics.model
uv run model equivalent examples/advanced/strong.txt examples/advanced/weak.txt
```

#### Compare Meanings

```sh
uv run model compare examples/semantics/campus.en.txt examples/semantics/campus.es.txt --to es
uv run model encode examples/semantics/scene.en.txt --semantic > scene.model
uv run model prove scene.model
uv run model decode scene.model --lang es
```

Read [From controlled language to meaning] for pronouns, word senses, temporal and spatial
statements, exceptions, uncertain claims, and the review workflow.

#### Build an Ontology from a Document

[Document processing] reads English text, Markdown, and Word documents.  Review proposed statements,
then check the evidence behind an inferred fact.

```sh
uv run model document review examples/documents/geometry.md
uv run model document build examples/documents/geometry.md --name Geometry --review examples/documents/geometry.decisions.json --strict -o reviewed.model
uv run model document trace reviewed.model --against examples/documents/geometry.md
uv run model discover reviewed.model --prove
uv run model db why examples/documents/examples.modeldb Geometry 'Tile has_a sides 4'
```

### Computer Science and Data Management

#### Explore a Knowledge Graph

Open the [interactive analogy] in a browser or generate your own offline snapshot.

```sh
uv run model explore examples/search/geometry.model -o geometry.html
```

Open `geometry.html`.  In Proofs, select `tile_shape` and choose **View proof tree** to trace the
conclusion to its premises.  In the [ontology comparison], follow the lost support for Jerry’s
mammal membership to the changed rule.  The [explorer guide] covers navigation, proof statuses,
comparisons, and JSON export.

#### Query an Ontology

MODEL can upgrade an existing database to shared proof storage.  Run
`uv run model db migrate examples/database/routes.modeldb upgraded.modeldb` to try it on the bundled
schema 1 example.  Add `--keep-order` to preserve exact proof step numbers.

The [database guide] walks through two stored revisions, a recursive route query, and the proof of a
newly reachable destination.

```sh
uv run model db query examples/database/shared.modeldb 'SELECT ?end FROM Routes WHERE A direct+ ?end'
```

#### Explore Time and Context

MODEL supports [timelines, spatial relations and local assumptions].  The example database records a
correction to an enrollment date.  Add AS OF 1 after Education to inspect the earlier revision.

```sh
uv run model db query examples/temporal/education.modeldb 'SELECT ?x FROM Education WHERE ?x is_a Student AT 2020-01-01'
uv run model prove examples/temporal/geometry.model
uv run model understand examples/temporal/alice.txt --report
```

#### Unified Reasoning

Use `model infer` to prove a claim, compute a value, or select rows.  For example,
`model infer prove examples/reasoning.model Sunny --world Clear` returns the supporting world fact.
Add `--json` to use the same result as the Python and Node.js SDKs.  See [Unified reasoning] for
supported engines and cross-domain examples.

#### Exchange Knowledge Graphs

Use this round trip to check what survives when you export a graph and import it again.

Open the [interactive geometry example] in a browser or run the proof locally.

```sh
uv run model prove examples/interop/geometry.model
uv run model export examples/interop/geometry.model --format toon > geometry.toon
uv run model import geometry.toon > copy.model
uv run model diff examples/interop/geometry.model copy.model
uv run model graph copy.model > rdf-geometry.html
```

[Graph exchange] covers persistent URIs, equivalence, evidence, comparison, and the supported RDF,
OWL, JSON-LD, and TOON representations.  For tabular data, try [structured results].  The book
example traces an explicit denial to a CSV cell and shows why an empty cell leaves a question
unanswered.

## Advanced Topics

Compare what a model predicts with what its assumptions justify.  For the formal proofs, look
for the premises that make a result hold and test what happens when one changes.

### Information and Causality

#### Information Theory

Run `model information report examples/probability/information.model` to see how a partial
observation reduces uncertainty about a fair bit.  The [information theory guide] covers paired
distributions, Boolean events, and exact proofs.

#### Causal Inference

Try `model causal report examples/probability/causal.model`, then
`model causal effect examples/probability/causal.model Shop Promotion on Sale`.  The
[causal inference guide] explains why a 50-point observed gap becomes a 20-point modeled effect in
this fictional example.

### Modal Logic

#### Explore Possible Worlds

[Modal logic] checks claims at a world and laws on an entire finite frame.  Compare what is true now
with what must be true at every accessible world.

```sh
uv run model prove examples/modal/weather.model
uv run model modal ask examples/modal/weather.model Alternative 'actually Raining'
uv run model modal roundtrip 'Alice might be a teacher.'
```

#### Knowledge and Belief

Try `model modal ask examples/modal/agents.model Actual 'Alice knows (Bob believes not Raining)'`.
The [knowledge and belief guide] shows how MODEL evaluates nested claims and
explains why a belief can be false.

### Abstract Mathematics and Automated Reasoning

#### Category Theory

Run `model category compose examples/math/category.model f then g` and
`model category report examples/math/category.model`.  The [category theory guide] shows how MODEL
checks both identity laws, tests every composable triple, and recognizes isomorphisms.

#### Discover and Test Conjectures

[Conjecture discovery] generates candidates from a class hierarchy, binary relations, or integer
sequences.  Compare what the observations suggest with what the premises entail.

```sh
uv run model discover examples/discovery/geometry.model --prove --explain
uv run model refute examples/discovery/geometry.model --explain
uv run model conjecture examples/discovery/sequences.model --explain
uv run model db query examples/discovery/examples.modeldb 'DISCOVER CONJECTURES FROM Geometry AS OF 1'
```

#### Find a Proof

[Proof search] selects premises, constructs intermediate lemmas, and rechecks each successful step
in a fresh solver.  Add `automatic` under `strategies` for a named goal, or use the search command
directly.

```sh
uv run model search examples/search/geometry.model --goal tile_shape
uv run model prove examples/search/arithmetic.model
uv run model db search examples/search/examples.modeldb Logic --at 1
```

#### Transfer a Theorem Across Domains

MODEL compares two ontologies and checks whether the target proves each mapped premise and
translated claim.  Try [the analogy guide] to see why removing one subclass relationship blocks two
transfers.

```sh
uv run model analogy verify examples/analogy/transfer.model
uv run model prove examples/analogy/translated.model
```

#### Translate and Verify Lean 4 Declarations

[Lean interchange] translates a subset of mathematical declarations in both directions.  Import and
export use Python.  Verification and round trips also need Lean 4 on PATH.  The verification report
lists the axioms used by each generated proof.

```sh
uv run model lean roundtrip examples/lean/shapes.model
uv run model lean import examples/lean/counting.lean
uv run model lean verify examples/lean/arithmetic.model
```

## Language Tools

MODEL provides one language for packages, meaning comparisons, proofs, and knowledge graphs.  Use
`version: 1` in every `.model` file.  The number identifies the file format independently of the
MODEL release.  Declarations are strict by default.  Add `declarations: implicit` for basic blocks
and tables that introduce names as they use them.

### Explore Proofs in VS Code

Follow the [VS Code guide] to install the CLI and matching VSIX.  Open
`examples/proofs/squares.model` and click the proof link above the theorem to review the derivation.
The guide also covers diagnostics, Unicode completion, formatting, navigation, refactoring, and the
stdio server.

### Converting Files

```sh
python3 model.py encode examples/geometry.txt --name Geometry > encoded.model
python3 model.py decode encoded.model
python3 model.py format examples/shapes.model --table > table.model
python3 model.py format table.model > hierarchy.model
python3 model.py format examples/legacy/sets.model > migrated.model
python3 model.py ir examples/shapes.model > shapes.json
```

Use a different output path from the input.  Shell redirection truncates the destination first.  Use
`-` for standard input.  The English encoder defaults to indented blocks.  Use `--legacy` for
period-terminated statements or `--table` for tables.  The Python function `modellang_core.encode`
returns period-terminated statements that the CLI converts to blocks by default.

`model format` drops comments, flattens class trees, and groups commands by purpose.  It can change
proof order and generated rule labels.  It preserves user-named rules except for reserved
`english_N` labels on simple English patterns.  With `--table`, it uses tables for eligible blocks.

`model ir` emits JSON for inspection with sorted facts and named rules.  It omits source lines.
This is an output format only.

### Public SDK

Use `from modellang_core import v1` in Python or install the bundled Node.js client.  Both expose
`check`, `ask`, `select`, and `infer`.  See the [SDK guide] for the order policy example, JSON Lines
protocol, local REST and MCP services, and conformance tests.

### Typed Modules

Start with a self-contained example, then run a project spanning three files.

```sh
python3 model.py check examples/modules/reading.model
python3 model.py run examples/modules/gallery.model
python3 model.py ir examples/modules/gallery.model
```

The gallery imports a geometry vocabulary and a catalog.  It checks a required positive side count
for every polygon and at least one polygon per collection.  A proof uses both modules and the final
query lists the two exhibits.  See [the module guide] for the syntax, import boundaries, verification
stages, and declaration rules.

### Resolve and Build a Package

```sh
uv run model sync projects/lesson --frozen --offline
uv run model test projects/lesson
uv run model docs projects/lesson
uv run model build projects/lesson
```

[Ontology packages] explains how the example shares a dependency between two packages, resolves
versions, checks integrity, and installs a portable archive.

### Core Examples and Regression Suite

The runtime installation is enough for the four examples.  The last command adds the test
dependencies for pytest.  For the full contributor checks, including Popo, run `make setup` and
`make check` from a Git checkout.

```sh
python3 model.py run examples/shapes.model
python3 model.py run examples/shapes_table.model
python3 model.py run examples/sets.model
python3 model.py run examples/numbers.model
uv run --group test python -m pytest -v
```

## Command Reference

| Command | Result |
| --- | --- |
| `model guide --json` | List commands, language topics, queries, a sample ontology, and the default truth-table row limit. |
| `model guide logic [--json]` | Inspect implication syntax, aliases, semantics, and two examples with expected outcomes. The JSON includes the signature and example source. |
| `model guide [TOPIC] --run [--json]` | Check both examples for a language topic or all 14 when omitted. An expected rejection passes. A mismatch exits with 1 and an invalid topic exits with 2. |
| `model map [FILE]` | List standard modules and namespaces, or the entry namespace and direct imports of a file. |
| `model show [FILE] NAME` | Locate one declaration. Qualify ambiguous names, for example `StdGeometry.Square`. |
| `model find [FILE] TEXT` | Search bundled terms or the declarations and labels in a file and its direct imports. |
| `model references FILE NAME` | List editor locations for uses of one resolved name. |
| `model type [FILE] EXPR` | Inspect a formula or evaluable math expression in context. Without a file, inspect an SI dimension such as `m*m`. |
| `model signature [FILE] NAME` | Inspect a predicate or finite function in a file. Try `model signature implies --json` for a Boolean operator. |
| `model dependencies FILE [CLAIM]` | Show certificate inputs, proof steps, and the support used by each selected claim. |
| `model capabilities` | List routing engines, solver availability, and the default truth-table row limit. |
| `model operators [NAME]` | List Boolean signatures, aliases, and precedence or select one connective. |
| `model grammar [--header VERSION]` | Export source EBNF for header `1` or `0.1.0`. Add `--json` to wrap the grammar text with its header and format. |
| `model schema` | Print the JSON Schema for the common fields of a checked ontology. |
| `model describe FILE` | Print the checked ontology as JSON, including resolved declarations. |
| `model trace FILE [--max-rows N]` | Show propositional steps and results as JSON. For supported Horn proofs, omit the row limit to emit a replayable certificate. |
| `model counterexample FILE [--max-rows N]` | Check each propositional conclusion. Return a falsifying assignment for an invalid argument or the count of satisfying premise assignments for a valid one. |
| `model run FILE` | Validate and execute calculations, proofs, and queries. |
| `model prove FILE` | Verify entry-file lemmas, theorems, and ground proof requests. Skip calculations in the output and skip queries. No proof obligations is an input error. |
| `model prove FILE --certificate` | Write a replayable certificate for a supported Horn proof or formula deduction. |
| `model verify PROOF [--against SOURCE] [--json]` | Replay the certificate. With `--against`, the payload must match the regenerated certificate, including the proof steps. |
| `model construct SOURCE --check PROOF` | Check a derivation against the source obligations. Alternative valid steps are allowed. |
| `model search FILE [--goal NAME] [--budget N] [--json]` | Run [Proof search] with a solver budget per goal. A refuted or unresolved goal exits with 1. |
| `model infer OPERATION FILE EXPRESSION` | Use `prove`, `select`, or `evaluate` for a single request. See [Unified reasoning] for engine selection and result fields. |
| `model explain FILE [--json]` | Show Horn proof steps or check propositional arguments. Use `--level formal` for formal output, `--format latex` for Horn proofs, or `--max-rows N` to bound propositional enumeration. |
| `model truth-table FILE EXPRESSION [--max-rows N] [--json]` | List every assignment and classify a quoted propositional formula. The default limit is 1,024 rows. |
| `model truth-table FILE EXPRESSION --analyze [--equivalent-to FORMULA]` | Check validity, satisfiability, and optional equivalence. Show a counterexample if the formulas disagree. |
| `model truth-table FILE EXPRESSION [--cnf] [--dnf] [--max-terms N]` | Choose one or both normal forms. Each implies analysis and defaults to a limit of 256 clauses or terms per form. |
| `model verify-dictionaries DIR_OR_ARCHIVE [--trust POLICY] [--sha256 HEX]` | Verify locked dictionaries offline using a policy from `--trust` or `MODEL_TRUST_FILE`. Use `--sha256` only with an archive. |
| `model dictionary [QUERY] [--module std.NAME] [--json]` | Search standard terms by name or label. Omit the query to list entries. |
| `model dictionary --define NAME [--module std.NAME] [--json]` | Show one declaration and its source location. A missing or ambiguous name exits with status 2. |
| `model dictionary --project DIR [QUERY] [--module pkg.NAME] [--define] [--json]` | Search locked dictionary labels, aliases, and inflections offline. Use `--define` for a single exact match. |
| `model check FILE [--json]` | Check premise consistency and report classes forced to be empty without attempting requested proofs. |
| `model diagnose FILE [--json]` | Validate premises and report source revisions, ranges, and reviewable candidates. |
| `model explain-error CODE [--json]` | Explain a diagnostic code such as `E103`. |
| `model fix FILE [--dry-run] [--safe] [--format] [--operators] [--json]` | Preview by default. Use `--safe` to write whitespace and selected style changes after a resolved-program comparison. A reviewed spelling requires `--choice NAME --revision SHA256`. |
| `model lint FILE` | Parse, link, and check declarations. Choose `--json` for an array or `--toon` for tabular diagnostics. Report the first input error or all entry-file style warnings. Does not run solver checks. Finite calculations may be evaluated during compilation. |
| `model format FILE [--table]` | Emit normalized source to stdout. Use a different output filename. |
| `model ir FILE` | Print the linked intermediate representation as JSON. |
| `model encode FILE [--name NAME]` | Use `--lang en` or `--lang es` for typed output. Omit language options for basic English input. |
| `model translate FILE --lang en --to es` | Validate, translate, and verify statement recovery. |
| `model sdk` | Process trusted JSON Lines requests on standard streams. |
| `model sdk --rest PORT` | Serve inline requests on loopback. Set `MODEL_SERVICE_TOKEN` first. |
| `model sdk --mcp` | Serve inline requests over private standard streams. |
| `model suggest FILE --adapter PATH` | Request a review-only JSON proposal from a trusted adapter. |
| `model review claims.json --accept 1,2,3 --claim 3` | Test approved translation 3 against premises 1 and 2. |
| `model decode FILE` | Render typed statements with `--lang en` or `--lang es`. Basic statements decode to English. |

Use `-` for standard input without imports where supported.  `model construct` requires a source
path.  Exit codes are 0 for success, 1 for lint warnings or unproved goals, and 2 for invalid
input, missing dependencies, or consistency failures.
A completed `review --claim` exits with 0.  Read `proof_status` for the verdict, even when
`translation_status` is `APPROVED`.
A completed `explain` or `truth-table` report exits with 0 even when it shows a counterexample.
In the [affirming the consequent example](#propositional-logic), `explain` reports `INVALID`,
while `prove` reports `UNKNOWN` and exits with 1.

For propositional arguments, `trace` and `counterexample` exit with 0 on a completed report.
Inspect each entry in `results` for `VALID` or `INVALID`.  If the assignment count exceeds the
limit, the report instead has a top-level `INCONCLUSIVE` status and no `results`.  The same limit
causes `explain` to exit with 2.  The default is 1,024 assignments per conclusion.

`diagnose` exits with 0 for a clean input, 1 for warnings, or 2 for an error.  Its JSON object
contains the entry file's `revision` and a `diagnostics` array.  A `fix` preview can exit with 0
even when the source needs manual review.  Rerun `diagnose` after applying a change.

Source diagnostics use one-based Unicode columns.  E001 identifies errors.  When no precise token
is available, the location points to the affected declaration or the start of the file for a
global error.  W001 flags trailing whitespace, W002 an alias with no direct reference, W003
self-inclusion, and W004 a repeated fact.  An unreferenced import can still contribute premises.

Nonempty TOON lint output pairs the existing `diagnostics` table with a `repairs` table in the same
row order.  The latter includes a reason code, start and exclusive end positions, expected kind,
JSON-encoded candidates, source revision, and review policy.  Use the repair range for edits.  The
original diagnostic may point to the enclosing declaration.  Clean output stays `diagnostics[0]:`.

## Design Boundaries

An `UNKNOWN` answer leaves a claim open.  To see how evidence changes an answer, compare the
[examples of uncertainty and explicit negation][example index].  For supported proof certificates,
the [standalone verifier] can replay the proof independently of the engine that produced it.

### Limits

Use small trusted inputs.  Inference and finite enumeration can be expensive.  Solver support lists
are not independently verified proof certificates.  See [References](#references) for semantic and
size limits.

## References

- [Language specification][language reference] and [consolidated grammar]
- [VS Code setup]
- [Testing and release validation][development setup]
- [Engineering references] and [Python and repository tooling lessons]

[standalone verifier]: ../DESIGN.md#keep-verification-independent
[development setup]: ../DEVELOPMENT.md
[quickstart]: ../README.md#quickstart
[roadmap]: ../ROADMAP.md
[SDK guide]: ../SDK.md
[VS Code setup]: ../editors/vscode/README.md
[example index]: ../examples/README.md
[ontology comparison]: ../examples/explorer/changes.html
[interactive analogy]: ../examples/explorer/transfer.html
[interactive geometry example]: ../examples/interop/geometry.html
[language reference]: ../spec/SPEC.md
[consolidated grammar]: ../spec/model.ebnf
[the analogy guide]: analogy/README.md
[Conjecture discovery]: discovery/README.md
[guided example]: discovery/learning.md
[Ontology packages]: distribution/README.md
[Document processing]: documents/README.md
[VS Code guide]: editor/README.md
[Engineering references]: https://github.com/Dagitali/engineering/blob/main/REFERENCES.md
[Python and repository tooling lessons]: https://github.com/Dagitali/engineering/blob/main/learnings/python-and-repository-tooling.md
[guided proof tutorial]: interactive/construction.md
[explorer guide]: interactive/explorer.md
[Revising assumptions]: interactive/repl.md#revising-assumptions
[Graph exchange]: interop/README.md
[structured results]: interop/README.md#structured-results
[Lean interchange]: interop/lean.md
[the module guide]: language/modules.md
[logic guide]: logic/README.md
[knowledge and belief guide]: logic/agents.md
[fuzzy logic guide]: logic/fuzzy.md
[Modal logic]: logic/modal.md
[Proof construction and replay]: logic/proofs.md
[Proof search]: logic/search.md
[timelines, spatial relations and local assumptions]: logic/temporal.md
[The mathematics guide]: math/README.md
[The algebra guide]: math/algebra.md
[category theory guide]: math/category.md
[causal inference guide]: math/causal.md
[Inductive reasoning]: math/induction.md
[information theory guide]: math/information.md
[Probability reasoning]: math/probability.md
[Natural language]: natural-language/README.md
[advanced English guide]: natural-language/advanced.md
[From controlled language to meaning]: natural-language/semantics.md
[class definitions and controlled English]: ontology/concepts.md
[Unified reasoning]: reasoning/README.md
[astronomy guide]: science/astronomy.md
[Biology]: science/biology.md
[chemistry guide]: science/chemistry.md
[geology guide]: science/geology.md
[meteorology guide]: science/meteorology.md
[physics guide]: science/physics.md
[SI guide]: science/si.md
[new command grammar]: science/si.md#measurement-grammar
[database guide]: storage/README.md
[computer science guide]: tech/computer-science.md
