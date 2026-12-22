<!--
README.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Project overview, installation, examples, and documentation entry points.

Maintainer Notes
- Keep examples aligned with the CLI and the features they demonstrate.
- Keep local links and documented behavior consistent with repository sources.
- Keep badge targets aligned with package metadata and workflow filenames.
- Use workflow links until GitHub serves public status badges for both workflows.
- Keep the package, import, and executable names distinct in installation examples.
- Check the release version and installation instructions against package metadata.
-->

# MODEL 0.1.0

[![Release 0.1.0][release badge]][release notes]
[![Python 3.13+][Python badge]][Python support]
[![MIT License][license badge]][MIT License]
[![CI workflow][CI badge]][CI workflow]
[![PR Gates workflow][PR gates badge]][PR gates workflow]

**Mathematical Ontology Decoder/Encoder Language**

Start with the [user manual], [release report], [migration policy]
or [language reference].  Keep existing file headers.  Run `model self-test` after installation.

MODEL describes relationships, derives facts, solves polynomial problems and checks named
mathematical claims.  The source distribution includes a Python package, a command-line interface,
nineteen standard ontologies, a VS Code extension and a versioned language specification.

New to MODEL?  Jump to [Installation](#installation) and the [Quickstart](#quickstart).

Browse the [documentation index] or [get help].  Contributors can start with [development setup] and
the [architecture map].  Report suspected vulnerabilities [privately].

- [Getting Started](#getting-started)
- [At a Glance](#at-a-glance)
- [Release Status](#release-status)
- [Features](#features)
  - [Unified Reasoning](#unified-reasoning)
  - [Information Theory](#information-theory)
  - [Fuzzy Logic](#fuzzy-logic)
  - [Knowledge and Belief](#knowledge-and-belief)
  - [Causal Inference](#causal-inference)
  - [Public SDK](#public-sdk)
  - [Category Theory](#category-theory)
  - [Computer Science](#computer-science)
  - [Astronomy](#astronomy)
  - [Meteorology](#meteorology)
  - [Geology](#geology)
  - [Biology](#biology)
  - [Chemistry](#chemistry)
  - [Classical Mechanics](#classical-mechanics)
  - [SI Units and Dimensional Analysis](#si-units-and-dimensional-analysis)
- [Architecture](#architecture)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quickstart](#quickstart)
  - [Ask MODEL a Question](#ask-model-a-question)
- [Configuration](#configuration)
  - [Automation Contracts](#automation-contracts)
  - [Hosted Settings Audit](#hosted-settings-audit)
- [Worked Examples](#worked-examples)
  - [Keep the Subject in Context](#keep-the-subject-in-context)
  - [Investigate an Unknown Answer](#investigate-an-unknown-answer)
  - [Construct a Proof Interactively](#construct-a-proof-interactively)
  - [Explore a Knowledge Graph](#explore-a-knowledge-graph)
  - [Transfer a Theorem Across Domains](#transfer-a-theorem-across-domains)
  - [Build an Ontology from a Document](#build-an-ontology-from-a-document)
  - [Translate and Verify Lean 4 Declarations](#translate-and-verify-lean-4-declarations)
  - [Find a Proof](#find-a-proof)
  - [Prove Formulas by Induction](#prove-formulas-by-induction)
  - [Discover and Test Conjectures](#discover-and-test-conjectures)
  - [Reason About Uncertainty](#reason-about-uncertainty)
  - [Explore Possible Worlds](#explore-possible-worlds)
  - [Explore Time and Context](#explore-time-and-context)
  - [Translate and Compare English Statements](#translate-and-compare-english-statements)
  - [Define Classes and Explain a Conclusion](#define-classes-and-explain-a-conclusion)
  - [Query an Ontology](#query-an-ontology)
  - [Explore Proofs in VS Code](#explore-proofs-in-vs-code)
- [Language Tools](#language-tools)
  - [Resolve and Build a Package](#resolve-and-build-a-package)
  - [Compare Meanings](#compare-meanings)
  - [Check a Proof](#check-a-proof)
  - [Explore the Knowledge Graph](#explore-the-knowledge-graph)
- [From Two Languages to One Proof](#from-two-languages-to-one-proof)
- [A First Proof](#a-first-proof)
- [Command Reference](#command-reference)
- [Reasoning Examples](#reasoning-examples)
  - [Algebra and Proof Construction](#algebra-and-proof-construction)
  - [Mathematical Structures](#mathematical-structures)
  - [First-Order Logic](#first-order-logic)
  - [Core Examples and Regression Suite](#core-examples-and-regression-suite)
  - [Typed Modules](#typed-modules)
  - [One Ontology, Two Layouts](#one-ontology-two-layouts)
- [Converting Files](#converting-files)
- [Design Boundaries](#design-boundaries)
  - [Limits](#limits)
- [Project Names](#project-names)
  - [Possible Future Package Structure](#possible-future-package-structure)
- [Development](#development)
- [Support MODEL](#support-model)
- [PyPI Publication](#pypi-publication)
- [License](#license)
- [Contributing](#contributing)
- [Documentation](#documentation)
  - [User Documentation](#user-documentation)
  - [Community Health](#community-health)
  - [Maintainer Docs](#maintainer-docs)
- [References](#references)

## Getting Started

- Review the supported toolchain in [Requirements](#requirements).
- Install MODEL from a checkout or wheel as described in [Installation](#installation).
- Run the [Quickstart](#quickstart) from the project root to check an existing ontology.
- Try [Ask MODEL a Question](#ask-model-a-question) for an interactive session.
- Review [Configuration](#configuration) for file versions, dependencies and editor settings.
- Follow [Development](#development) and [development setup] to work on MODEL itself.

## At a Glance

| Goal | Where to begin |
| --- | --- |
| Check declarations and prove five claims | Run `model lint` and `model prove` as shown in the [Quickstart](#quickstart). |
| Trace the rules behind an answer | Enter `Why?` after a question in the [REPL][REPL guide]. |
| Distinguish a disproved claim from an unknown one | Follow the [first ontology tutorial]. |
| Explore a subject area | Choose an example from the [scientific ontology previews]. |
| Call MODEL from Python | Start with the [SDK guide] and the [API reference]. |

Try [explicit negation] with `model run examples/negation.model` or replay a scripted conversation
with `model < examples/repl/negation.repl`.

## Release Status

[MODEL v0.1.0][release notes] provides a typed Python SDK in `modellang-core` and improves
Windows support for environment setup and proof exports.  Use Python 3.13 or later and import
the SDK with `from modellang_core import v1`.  Preserve the source headers in the examples.

Review the [changelog] and [release notes archive] for compatibility changes, migration guidance,
and rollback instructions.

Follow the [installation instructions](#installation) to install `modellang-core` from the checkout
or a built wheel.  The package named `model` on the Python package indexes belongs to a different
project.

## Features

### Unified Reasoning

Use `model infer` to prove a claim, compute a value or select rows.  For example,
`model infer prove examples/reasoning.model Sunny --world Clear` returns the supporting world fact.
Add `--json` to use the same result as the Python and Node.js SDKs.  See [Unified reasoning] for
supported engines and cross-domain examples.

### Information Theory

Run `model information report examples/probability/information.model` to see how a partial
observation reduces uncertainty about a fair bit.  The [information theory guide] covers paired
distributions, Boolean events and exact proofs.

### Fuzzy Logic

Run `model fuzzy degree examples/math/fuzzy.model Warm at 24` to measure how well 24°C fits the
example's definition of warmth.  The [fuzzy logic guide] covers membership functions, logical
operators and alpha cuts.

### Knowledge and Belief

Try `model modal ask examples/modal/agents.model Actual 'Alice knows (Bob believes not Raining)'`.
The [knowledge and belief guide] shows how MODEL evaluates nested claims and
explains why a belief can be false.

### Causal Inference

Try `model causal report examples/probability/causal.model`, then
`model causal effect examples/probability/causal.model Shop Promotion on Sale`.  The
[causal inference guide] explains why a 50-point observed gap becomes a 20-point modeled effect in
this fictional example.

### Public SDK

Use `from modellang_core import v1` in Python or install the bundled Node.js client.  Both expose
`check`, `ask` and `select`.  See the [SDK guide] for examples, the `model sdk` JSON Lines protocol
and conformance tests.

### Category Theory

Run `model category compose examples/math/category.model f then g` and
`model category report examples/math/category.model`.  The [category theory guide] shows how MODEL
checks both identity laws, tests every composable triple and recognizes isomorphisms.

### Computer Science

Run `model computer-science trace examples/sciences/computer_science.model Lookup` to inspect each
binary search probe.  The [computer science guide] explains how to supply an
index trace and prove the outcome of a particular search.

### Astronomy

Trace the Moon's orbit with `model astronomy orbit examples/sciences/astronomy.model Moon`.  Use
`model astronomy light-time 1 au` to compute a one-way travel time in vacuum.  See the
[astronomy guide] for the distinction between a direct orbit and membership in a larger system.

### Meteorology

Try `model meteorology compare examples/sciences/meteorology.model Local with Reference`.  See how
two sources express the same station pressure in different units and time zones in the
[meteorology guide].

### Geology

Try `model geology time 155 ± 3 Ma` and `model prove examples/sciences/geology.model`.  The
[geology guide] shows how a section can establish which layer is older even when measured ages
overlap.

### Biology

Try `model run examples/sciences/biology.model` or
`model biology lineage examples/sciences/biology.model Luna`.  In the REPL, load the file and ask
`Is MuscleCell part of LunaHeart?` followed by `Why?`.  See [Biology] for taxonomic ranks, direct
components and nested anatomical relationships.

### Chemistry

Try `model chemistry count 'Ca(OH)2'`, `model chemistry balance 'Fe + O2 -> Fe2O3'` or
`model run examples/sciences/chemistry.model`.  Inside MODEL use `:help chemistry`.  See the
[chemistry guide] for formula-based proofs, mass conversions and stoichiometry.

### Classical Mechanics

Try `model physics check 'F = m*a'`, `model physics laws` or
`model run examples/sciences/physics.model`.  In the REPL use `:help physics`.  The [physics guide]
explains the difference between dimensional checks and proof obligations.  See the [roadmap] for
delivered and planned releases.

### SI Units and Dimensional Analysis

Try `model si convert 1 km to m`, `model si check N against 'kg*m/s^2'` and
`model run examples/sciences/si.model`.  Inside the REPL type `:help si`.  Read the [SI guide] and
the [release roadmap][roadmap].  For measurement scripts, see the [new command grammar].

## Architecture

The CLI, Python SDK and editor share a language engine.  It parses an ontology, resolves imports and
checks declarations before evaluating queries or proving claims.  The Node.js client calls
`model sdk` over JSON Lines.  VS Code sends editor requests to `model lsp`.  See the
[architecture map] to trace a request through the implementation.

## Requirements

Run the examples from the extracted MODEL directory with Python 3.13 or newer and uv.  The first
sync needs access to the dependency packages.  Contributors running the quality checks need Python
3.13 or 3.14.  See [development setup] for the full toolchain.

## Installation

```sh
uv sync
uv run model --version
```

For an isolated command available outside this directory, use `uv tool install .` from source.
See the [user manual] for installation from a downloaded wheel.  With pip, run
`python3 -m pip install .` in a virtual environment.  The source launcher is `python3 model.py`.
See [Project Names](#project-names) for the distribution, import and executable names.

## Quickstart

```sh
uv run model lint examples/standard.model
uv run model prove examples/standard.model
```

The last command proves five claims using five standard imports.

### Ask MODEL a Question

Run `model` after installing the CLI, or `uv run model` in this directory.  Enter these lines one at
a time.

```text
Every square is a rectangle.
Every rectangle is a quadrilateral.
Tile is a square.
Is Tile a quadrilateral?
Why?
```

MODEL shows its formal translation, proves the claim and explains both rule applications.  Try
`Is every rectangle a square?` to see what remains unknown.

Use `model --help` for an overview, `model repl --help` for examples and `model prove --help` for
proof options.  Use `-h` as the short option.
Inside the REPL, enter `:help` for commands, `:help retract` for a topic or `:quit` to exit.  The
explicit `model repl [FILE]` entry point remains available.

See the [REPL guide] for controlled English, native syntax, undo and proof mode.  The
[VS Code guide] covers live proof diagnostics, interactive graphs, guided construction and the
integrated terminal.

## Configuration

| To change | Where to look |
| --- | --- |
| Syntax and validation for an ontology | Its `version` header and the [migration policy] |
| An ontology project's dependencies | `model.toml` and the resolved versions in `model.lock`. See [Ontology packages]. |
| The executable VS Code starts | `model.serverPath` in User Settings. See [VS Code setup]. |

Installing a newer CLI leaves existing ontology headers intact.  The [configuration reference] also
covers Python dependencies, repository checks and automation.

### Automation Contracts

See [CI] and [PR Gates] for the checks each workflow runs.  After `make setup`, run
`make guardrails` to check workflow references and the inputs passed to local actions.  For a setup
failure, compare the workflow's `with` block with the [Python setup inputs].  Run `make workflows`
with actionlint installed to check workflow syntax.

### Hosted Settings Audit

Local checks cannot confirm which jobs GitHub requires for a merge or which publishers the package
indexes trust.  Use the [hosted settings checklist] to compare live settings with the [workflow map]
before changing branch rules or publishing a release.

## Worked Examples

The [example index] pairs runnable files with commands and expected results, including a case where
the available evidence leaves a question open.

### Keep the Subject in Context

```text
A square is a rectangle.
It has four equal sides.
Is it also a rhombus?
```

Here “it” means an arbitrary square.  The answer is UNKNOWN until a rule connects the two properties
to Rhombus.  Try `uv run model < examples/repl/context.repl` in a POSIX shell to see that proof and
a clarification between two individuals.  Use `:context` to inspect the current subject and session
aliases.

### Investigate an Unknown Answer

After an UNKNOWN answer, type `:learn`.  MODEL tests possible premises on a copy.  Check each
proposal against your domain before using `:approve 1`, or dismiss the list with `:reject`.  Type
`Why?` to see which approved premises the proof uses.  Run
`uv run model < examples/repl/learning.repl` in a POSIX shell for the [guided example].

Preview the consequences of removing an approved assumption with `:impact 1`.  Use `:retract 1` to
apply the change and `:undo` to restore it.  Try `uv run model < examples/repl/revision.repl` to see
how an independent proof keeps one conclusion valid.  See [Revising assumptions].

### Construct a Proof Interactively

```sh
uv run model construct examples/construct/geometry.model
```

Try `choices`, `apply as_rhombus` and `hint`.  Use `next` to take one verified step or `undo` to try
another path.  The [guided proof tutorial] covers all goals, saved sessions and replayable
certificates.

### Explore a Knowledge Graph

Open the [interactive comparison] in a browser or generate your own offline snapshot.

```sh
uv run model explore examples/search/geometry.model -o geometry.html
```

Select a fact or theorem and trace its premises.  The [explorer guide] covers
navigation, proof statuses, comparisons and JSON export.  MODEL extends native atoms with explicit
negation while retaining existing version headers.

### Transfer a Theorem Across Domains

MODEL compares two ontologies and checks whether the target proves each mapped premise and
translated claim.  Try [the analogy guide] to see why removing one subclass relationship
blocks two transfers.

```sh
uv run model analogy verify examples/analogy/transfer.model
uv run model prove examples/analogy/translated.model
```

### Build an Ontology from a Document

[Document processing] reads English text, Markdown and Word documents.  Review proposed statements, then
check the evidence behind an inferred fact.

```sh
uv run model document review examples/documents/geometry.md
uv run model document build examples/documents/geometry.md --name Geometry --review examples/documents/geometry.decisions.json --strict -o reviewed.model
uv run model document trace reviewed.model --against examples/documents/geometry.md
uv run model discover reviewed.model --prove
uv run model db why examples/documents/examples.modeldb Geometry 'Tile has_a sides 4'
```

### Translate and Verify Lean 4 Declarations

[Lean interchange] translates a subset of mathematical declarations in both directions.  Import and export
use Python.  Verification and round trips also need Lean 4 on PATH.  The verification report lists
the axioms used by each generated proof.

```sh
uv run model lean roundtrip examples/lean/shapes.model
uv run model lean import examples/lean/counting.lean
uv run model lean verify examples/lean/arithmetic.model
```

### Find a Proof

[Proof search] selects premises, constructs intermediate lemmas and rechecks each successful step in a
fresh solver.  Add `automatic` under `strategies` for a named goal, or use the search command
directly.

```sh
uv run model search examples/search/geometry.model --goal tile_shape
uv run model prove examples/search/arithmetic.model
uv run model db search examples/search/examples.modeldb Logic --at 1
```

### Prove Formulas by Induction

[Inductive reasoning] checks polynomial formulas against explicitly defined recurrences and proves identities
on recursive structures.  The triangular example reuses a polynomial generated by the discovery
engine.

```sh
uv run model prove examples/induction/triangular.model
uv run model prove examples/induction/trees.model
uv run model db induction examples/induction/examples.modeldb Triangular --at 1
```

### Discover and Test Conjectures

[Conjecture discovery] generates candidates from a class hierarchy, binary relations or integer sequences.
Compare what the observations suggest with what the premises entail.

```sh
uv run model discover examples/discovery/geometry.model --prove --explain
uv run model refute examples/discovery/geometry.model --explain
uv run model conjecture examples/discovery/sequences.model --explain
uv run model db query examples/discovery/examples.modeldb 'DISCOVER CONJECTURES FROM Geometry AS OF 1'
```

### Reason About Uncertainty

[Probability reasoning] computes exact probabilities, updates a binary hypothesis from evidence and checks
probability identities across all distributions over up to ten Boolean events.

```sh
uv run model run examples/probability/weather.model
uv run model probability explain examples/probability/manufacturing.model 'posterior(Manufacturing)' --digits 6
uv run model prove examples/probability/identities.model
```

### Explore Possible Worlds

[Modal logic] checks claims at a world and laws on an entire finite frame.  Compare what is true now
with what must be true at every accessible world.

```sh
uv run model prove examples/modal/weather.model
uv run model modal ask examples/modal/weather.model Alternative 'actually Raining'
uv run model modal roundtrip 'Alice might be a teacher.'
```

### Explore Time and Context

MODEL supports [timelines, spatial relations and local assumptions].  The example database
records a correction to an enrollment date.  Add AS OF 1 after Education to inspect the earlier
revision.

```sh
uv run model db query examples/temporal/education.modeldb 'SELECT ?x FROM Education WHERE ?x is_a Student AT 2020-01-01'
uv run model prove examples/temporal/geometry.model
uv run model understand examples/temporal/alice.txt --report
```

### Translate and Compare English Statements

The [advanced English guide] covers paraphrases, quantifiers, references, mathematical constraints and
counterexamples.

```sh
uv run model understand examples/advanced/socrates.txt --report
uv run model prove examples/advanced/mathematics.model
uv run model equivalent examples/advanced/strong.txt examples/advanced/weak.txt
```

### Define Classes and Explain a Conclusion

MODEL supports [class definitions and controlled English].  Try a short argument about squares,
then verify the class hierarchy and inherited properties in the geometry example.

```sh
uv run model encode --concepts examples/concepts/classes.txt --name Shapes > shapes.model
uv run model reason shapes.model
uv run model prove examples/concepts/geometry.model
uv run model roundtrip examples/concepts/classification.model
```

### Query an Ontology

MODEL can upgrade an existing database to shared proof storage.  Run
`uv run model db migrate examples/database/routes.modeldb upgraded.modeldb` to try it on the bundled
schema 1 example.  Add `--keep-order` to preserve exact proof step numbers.

The [database guide] walks through two stored revisions, a recursive route query and the proof of a
newly reachable destination.

```sh
uv run model db query examples/database/shared.modeldb 'SELECT ?end FROM Routes WHERE A direct+ ?end'
```

### Explore Proofs in VS Code

Follow the [VS Code guide] to install the CLI and matching VSIX.  Open `examples/proofs/squares.model`
and click the proof link above the theorem to review the derivation.  The guide also covers
diagnostics, Unicode completion, formatting, navigation, refactoring and the stdio server.

## Language Tools

MODEL v0.1.0 provides one language for packages, meaning comparisons, proofs and knowledge graphs.
Use `version: 1` in every `.model` file.  The number identifies the file format independently
of the MODEL release.  Declarations are strict by default.  Add `declarations: implicit` for
basic blocks and tables that introduce names as they use them.

### Resolve and Build a Package

```sh
uv run model sync projects/lesson --frozen --offline
uv run model test projects/lesson
uv run model docs projects/lesson
uv run model build projects/lesson
```

[Ontology packages] explains how the example shares a dependency between two packages, resolves
versions, checks integrity and installs a portable archive.

### Compare Meanings

```sh
uv run model compare examples/semantics/campus.en.txt examples/semantics/campus.es.txt --to es
uv run model encode examples/semantics/scene.en.txt --semantic > scene.model
uv run model prove scene.model
uv run model decode scene.model --lang es
```

Read [From controlled language to meaning] for pronouns, word senses, temporal and spatial
statements, exceptions, uncertain claims and the review workflow.

### Check a Proof

```sh
uv run model explain examples/proofs/squares.model
uv run model prove examples/proofs/squares.model --certificate
uv run model verify examples/proofs/squares.modelproof --against examples/proofs/squares.model
uv run model prove examples/proofs/foundations.model
```

See [Proof construction and replay] for explicit scripts, the standalone kernel, portable artifacts,
Lean 4 export and the limits of each proof method.

### Explore the Knowledge Graph

Open the [interactive geometry example] in a browser or run the proof locally.

```sh
uv run model prove examples/interop/geometry.model
uv run model export examples/interop/geometry.model --format toon > geometry.toon
uv run model import geometry.toon > copy.model
uv run model diff examples/interop/geometry.model copy.model
uv run model graph copy.model > geometry.html
```

[Graph exchange] covers persistent URIs, equivalence, evidence, comparison and the supported RDF,
OWL, JSON-LD and TOON representations.

## From Two Languages to One Proof

```sh
uv run model encode examples/language/shapes.en.txt --lang en --name Shapes > english.model
uv run model encode examples/language/shapes.es.txt --lang es --name Shapes > spanish.model
uv run model prove english.model
uv run model decode english.model --lang es
uv run model translate examples/language/people.en.txt --lang en --to es
```

Both encodings produce the same program.  Read [Natural language] for supported sentence forms,
custom dictionaries, ambiguity handling and the optional local chat adapter.

## A First Proof

Save as square.model.

```text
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

## Command Reference

| Command | Result |
| --- | --- |
| `model run FILE` | Validate and execute calculations, proofs and queries. |
| `model prove FILE` | Verify entry-file lemmas, theorems and ground proof requests. Skip calculations in the output and skip queries. No proof obligations is an input error. |
| `model check FILE` | Check the snapshot and premise consistency without attempting requested proofs. |
| `model lint FILE [--json]` | Parse, link and check declarations. Report the first input error or all entry-file style warnings. Does not run solver checks. Finite calculations may be evaluated during compilation. |
| `model format FILE [--table]` | Emit normalized source to stdout. Use a different output filename. |
| `model ir FILE` | Print the linked intermediate representation as JSON. |
| `model encode FILE [--name NAME]` | Use `--lang en` or `--lang es` for typed output. Omit language options for basic English input. |
| `model translate FILE --lang en --to es` | Validate, translate and verify statement recovery. |
| `model suggest FILE --adapter PATH` | Request a review-only JSON proposal from a trusted adapter. |
| `model decode FILE` | Render typed statements with `--lang en` or `--lang es`. Basic statements decode to English. |

Use `-` for standard input without imports.  Exit codes are 0 for success, 1 for warnings or unproved
goals and 2 for invalid input, missing dependencies or consistency failures.  Diagnostics use
one-based Unicode columns.  E001 identifies errors.  When no precise token is available, the
location points to the affected declaration or the start of the file for a global error.  W001 flags
trailing spaces, W002 an alias with no direct reference, W003 self-inclusion and W004 a repeated
fact.  An unreferenced import can still contribute premises.

## Reasoning Examples

Use `python3 model.py` or `uv run model` for these examples.

### Algebra and Proof Construction

```sh
python3 model.py run examples/algebra/polynomials.model
python3 model.py run examples/algebra/divisibility.model
python3 model.py run examples/algebra/induction.model
```

[ALGEBRA.md] covers symbolic calculations, exact solution sets, integer operations, four proof
methods and examples of unsuccessful proofs.  Try changing the induction example to a false
assertion.  Use run to test each proof.  The check command checks inputs and consistency only.

### Mathematical Structures

Run these examples after installing Z3.  They build from finite sets to functions, relations and
quantified arithmetic.

```sh
python3 model.py run examples/math/sets.model
python3 model.py run examples/math/functions.model
python3 model.py run examples/math/relations.model
python3 model.py run examples/math/numbers.model
```

[MATHEMATICS.md] covers mathematical expressions.  Use evaluate for calculated values and
theorems for claims.  The finite evaluator uses exact fractions.  Numeric quantifiers over infinite
domains go to Z3.  Use check for consistency and run to test the claims.

### First-Order Logic

```sh
python3 model.py check examples/logic/geometry.model
python3 model.py run examples/logic/geometry.model
python3 model.py run examples/logic/mentors.model
```

[LOGIC.md] explains quantifiers, equality, connectives, definitions, axioms, lemmas, theorems and
solver outcomes.  Try removing one axiom from the geometry example and see which conclusions still
follow.  The first-order examples use Z3 locally.

### Core Examples and Regression Suite

```sh
python3 model.py run examples/shapes.model
python3 model.py run examples/shapes_table.model
python3 model.py run examples/sets.model
python3 model.py run examples/numbers.model
python3 -m unittest -v
```

### Typed Modules

Start with a self-contained example, then run a project spanning three files.

```sh
python3 model.py check examples/modules/reading.model
python3 model.py run examples/modules/gallery.model
python3 model.py ir examples/modules/gallery.model
```

The gallery imports a geometry vocabulary and a catalog.  It checks a required positive side count
for every polygon and at least one polygon per collection.  A proof uses both modules and the final
query lists the two exhibits.  See [MODULES.md] for the syntax, import boundaries, verification
stages and declaration rules.

### One Ontology, Two Layouts

Save this as demo.model.

```text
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

## Converting Files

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
period-terminated statements or `--table` for tables.  The Python function `model.encode` returns
period-terminated statements that the CLI converts to blocks by default.

`model format` drops comments, flattens class trees and groups commands by purpose.  It can change
proof order and generated rule labels.  It preserves user-named rules except for reserved
`english_N` labels on simple English patterns.  With `--table`, it uses tables for eligible blocks.

`model ir` emits JSON for inspection with sorted facts and named rules.  It omits source lines.
This is an output format only.

## Design Boundaries

An `UNKNOWN` answer leaves a claim open.  To see how evidence changes an answer, compare the
[examples of uncertainty and explicit negation][example index].  For supported proof certificates,
the [standalone verifier] can replay the proof independently of the engine that produced it.

### Limits

Use small trusted inputs.  Inference and finite enumeration can be expensive.  Solver support lists
are not independently verified proof certificates.  See [References](#references) for semantic and
size limits.

## Project Names

The GitHub repository is `Dagitali/model`.  The Python distribution is `modellang-core`, the import
is `modellang_core`, and the executable is `model`.

One installation provides both terminal commands and the Python API.  The arrows show how each
public name reaches the installed code.  Use the distribution name when installing and the
underscore form when importing.

```mermaid
flowchart TD
    D["Install modellang-core"] --> M["model"]
    D --> L["model-lsp"]
    D --> P["import modellang_core"]
    M --> C["cli.main"]
    L --> S["server.serve"]
    C --> R["REPL with no arguments"]
    C --> A["Requested subcommand"]
    S --> E["Language server"]
    P --> V["Python SDK v1"]
```

### Possible Future Package Structure

Today one Python distribution, `modellang-core`, includes all six capabilities.  The names below
describe potential boundaries within this repository or across separate projects.  Only the core
package is built today.  The command names remain `model` and `model-lsp`.

| Distribution | Responsibility |
| --- | --- |
| `modellang-core` | Language implementation and reasoning engine |
| `modellang-cli` | Command-line interface and REPL |
| `modellang-sdk` | Programmatic interfaces |
| `modellang-lsp` | Language server |
| `modellang-stdlib` | Standard ontologies |
| `modellang-lean` | Lean interoperability |

## Development

From the MODEL checkout, install the locked development tools and run the local checks.

```sh
make setup
make check
```

Make selects the managed environment for `make test` and `make check` without requiring activation.
For Markdown changes, run `make docs` to check links, headers, headings and contents labels.  See
[repository tools] for Python version and environment overrides and [development setup] for the
editor and optional Lean checks.

## Support MODEL

Help reproduce a bug by sharing the smallest ontology that demonstrates it, the exact command and
the output of `model --version`.  For proof issues, include the assumptions and expected verdict.
Review [what to include] before posting to the [issue forms].

For a feature request, check the [roadmap] and include an example of the behavior you want.  See
[ways to contribute] to submit a test, example or documentation fix.

## PyPI Publication

A push to `develop` triggers a [TestPyPI rehearsal] that publishes and verifies a development
build.  Stable releases go to GitHub before PyPI.  See the [PyPI publication guide] for
publisher setup, eligible tags and recovery after a partial upload.

## License

MODEL is licensed under the [MIT License].  The [bundled client licenses] cover third-party
dependencies in the VS Code extension.  See [distribution readiness] for release checks.

## Contributing

Follow the [contributing guide] for branch routing and review.  Use the [test layout] to select
checks for a change or reproduce a single failure.  Review the [workflow map] before changing
automation and record user-visible changes in the [changelog].

## Documentation

### User Documentation

- Start with the [user manual] for everyday commands or browse the [documentation index].
- Follow the [REPL guide] for interactive sessions.
- Check the [language reference] for syntax and validation rules.
- Use the [configuration reference] for project, editor, and automation settings.
- Read the [SDK guide] and [API reference] to call MODEL from Python.

### Community Health

See [Support MODEL](#support-model) for bug reports.  Follow the [Code of Conduct] in project
discussions and report security concerns [privately].

### Maintainer Docs

| Task | Guides |
| --- | --- |
| Trace a public interface | [Architecture map], [source inventory] |
| Select tests and interpret missed branches | [Testing guide], [change impact map], [test layout], [coverage summaries] |
| Set up a checkout | [Developer onboarding], [repository tools] |
| Work with a coding agent | [Agent instructions], [engineering guidance] |
| Review a documentation change | [File policies], [repository guardrails] |
| Update Popo or review workflow permissions | [Adoption playbook], [repository safety] |
| Check release evidence | [Release playbook], [release contracts], [release notes archive] |

## References

- [Language specification][language reference] and [consolidated grammar]
- [VS Code setup]
- [Testing and release validation][development setup]
- [Engineering references] and [Python and repository tooling lessons]

[Python support]: #requirements
[CI workflow]: .github/workflows/ci.yml
[PR gates workflow]: .github/workflows/pr.yml
[advanced English guide]: ADVANCED.md
[agent instructions]: AGENTS.md
[knowledge and belief guide]: AGENTS_LOGIC.md
[ALGEBRA.md]: ALGEBRA.md
[the analogy guide]: ANALOGY.md
[architecture map]: ARCHITECTURE.md
[astronomy guide]: ASTRONOMY.md
[Biology]: BIOLOGY.md
[category theory guide]: CATEGORY.md
[causal inference guide]: CAUSAL.md
[changelog]: CHANGELOG.md
[chemistry guide]: CHEMISTRY.md
[workflow map]: CI-CD-WORKFLOWS.md
[CI]: CI-CD-WORKFLOWS.md#ci
[PR Gates]: CI-CD-WORKFLOWS.md#pr-gates
[Code of Conduct]: CODE_OF_CONDUCT.md
[migration policy]: COMPATIBILITY.md
[computer science guide]: COMPUTER_SCIENCE.md
[class definitions and controlled English]: CONCEPTS.md
[guided proof tutorial]: CONSTRUCTION.md
[contributing guide]: CONTRIBUTING.md
[ways to contribute]: CONTRIBUTING.md#ways-to-contribute
[database guide]: DATABASE.md
[standalone verifier]: DESIGN.md#keep-verification-independent
[development setup]: DEVELOPMENT.md
[distribution readiness]: DEVELOPMENT.md#distribution-readiness
[Conjecture discovery]: DISCOVERY.md
[Document processing]: DOCUMENTS.md
[VS Code guide]: EDITOR.md
[explorer guide]: EXPLORER.md
[fuzzy logic guide]: FUZZY.md
[geology guide]: GEOLOGY.md
[Inductive reasoning]: INDUCTION.md
[information theory guide]: INFORMATION.md
[Graph exchange]: INTEROPERABILITY.md
[Lean interchange]: LEAN.md
[guided example]: LEARNING.md
[MIT License]: LICENSE
[LOGIC.md]: LOGIC.md
[user manual]: MANUAL.md
[MATHEMATICS.md]: MATHEMATICS.md
[meteorology guide]: METEOROLOGY.md
[Modal logic]: MODAL.md
[MODULES.md]: MODULES.md
[Natural language]: NATURAL_LANGUAGE.md
[Ontology packages]: PACKAGES.md
[physics guide]: PHYSICS.md
[Probability reasoning]: PROBABILITY.md
[Proof construction and replay]: PROOFS.md
[Unified reasoning]: REASONING.md
[release report]: RELEASE.md
[REPL guide]: REPL.md
[Revising assumptions]: REPL.md#revising-assumptions
[roadmap]: ROADMAP.md
[scientific ontology previews]: SCIENCES.md
[SDK guide]: SDK.md
[Proof search]: SEARCH.md
[privately]: SECURITY.md
[From controlled language to meaning]: SEMANTICS.md
[SI guide]: SI.md
[new command grammar]: SI.md#measurement-grammar
[get help]: SUPPORT.md
[what to include]: SUPPORT.md#what-to-include
[timelines, spatial relations and local assumptions]: TEMPORAL.md
[configuration reference]: docs/CONFIGURATION.md
[Python setup inputs]: docs/CONFIGURATION.md#automation-settings
[documentation index]: docs/README.md
[repository tools]: docs/REPOSITORY_TOOLS.md
[API reference]: docs/api/README.md
[change impact map]: docs/architecture/change-impact-map.md
[coverage summaries]: docs/coverage-summaries.md
[engineering guidance]: docs/engineering.md
[file policies]: docs/file-policies.md
[repository guardrails]: docs/guardrails.md
[hosted settings checklist]: docs/hosted-audit.md
[adoption playbook]: docs/playbooks/adopt-popo.md
[PyPI publication guide]: docs/publishing.md
[TestPyPI rehearsal]: docs/publishing.md#rehearse-on-testpypi
[release contracts]: docs/release-contracts.md
[release notes archive]: docs/releases/README.md
[release notes]: docs/releases/v0.1.0.md
[repository safety]: docs/repository-safety.md
[source inventory]: docs/source-inventory.md
[first ontology tutorial]: docs/tutorials/first-ontology.md
[VS Code setup]: editors/vscode/README.md
[bundled client licenses]: editors/vscode/THIRD_PARTY.md
[example index]: examples/README.md
[interactive comparison]: examples/explorer/transfer.html
[interactive geometry example]: examples/interop/geometry.html
[Engineering references]: https://github.com/Dagitali/engineering/blob/main/REFERENCES.md
[Developer onboarding]: https://github.com/Dagitali/engineering/blob/main/development/onboarding.md
[Python and repository tooling lessons]: https://github.com/Dagitali/engineering/blob/main/learnings/python-and-repository-tooling.md
[Release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[Testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
[issue forms]: https://github.com/Dagitali/model/issues/new/choose
[CI badge]: https://img.shields.io/badge/CI-workflow-2088FF.svg?logo=github
[PR gates badge]: https://img.shields.io/badge/PR%20Gates-workflow-2088FF.svg?logo=github
[license badge]: https://img.shields.io/badge/license-MIT-green.svg
[Python badge]: https://img.shields.io/badge/python-3.13%2B-blue.svg
[release badge]: https://img.shields.io/badge/release-0.1.0-blue.svg
[language reference]: spec/SPEC.md
[explicit negation]: spec/SPEC.md#explicit-negation-and-three-outcomes
[consolidated grammar]: spec/model.ebnf
[test layout]: tests/README.md
