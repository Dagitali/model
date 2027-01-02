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

# MODEL

[![Release][release badge]][release notes archive]
[![Python 3.13+][Python badge]][Python support]
[![MIT License][license badge]][MIT License]
[![CI workflow][CI badge]][CI workflow]
[![PR Gates workflow][PR gates badge]][PR gates workflow]

**Mathematical Ontology Decoder/Encoder Language**

MODEL is a declarative programming language for representing knowledge, deriving conclusions, and
explaining the reasoning behind them.  It combines human-readable mathematical expression with
machine-executable semantics.

Give MODEL two rules about shapes and one fact about a tile.  Ask whether the tile is a
quadrilateral, then enter `Why?` to see how the rules connect the fact to the conclusion.

- [Getting Started](#getting-started)
- [At a Glance](#at-a-glance)
- [Release Status](#release-status)
- [Features](#features)
- [Architecture](#architecture)
  - [Project Names](#project-names)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quickstart](#quickstart)
  - [Example Ontology](#example-ontology)
  - [Python SDK](#python-sdk)
  - [VS Code Integration](#vs-code-integration)
  - [Worked Examples](#worked-examples)
  - [Command Reference](#command-reference)
- [Configuration](#configuration)
  - [Automation Contracts](#automation-contracts)
  - [Hosted Settings Audit](#hosted-settings-audit)
- [Design Boundaries](#design-boundaries)
- [Development](#development)
- [Support MODEL](#support-model)
  - [Security](#security)
- [PyPI Publication](#pypi-publication)
- [License](#license)
- [Contributing](#contributing)
- [Documentation](#documentation)
  - [User Documentation](#user-documentation)
  - [Community Health](#community-health)
  - [Maintainer Docs](#maintainer-docs)

## Getting Started

1. Check the [Requirements](#requirements) and follow the [Installation](#installation) instructions.
2. Try the [Quickstart](#quickstart) to prove a claim in the interactive shell.
3. Save the [Example Ontology](#example-ontology) and run the proof from a file.

See [Configuration](#configuration) for project and editor settings.  To work on MODEL itself,
start with [Development](#development) and the [contributing guide].

## At a Glance

| Goal | Where to begin |
| --- | --- |
| Compare MODEL with Prolog, SQL, and Lean | Try the same problem in [four languages]. |
| Trace the rules behind an answer | Enter `Why?` after a question in the [REPL][REPL guide]. |
| Distinguish a disproved claim from an unknown one | Follow the [first ontology tutorial]. |
| Check declarations and prove five claims | Run the commands in [Worked Examples](#worked-examples). |
| Find a standard term and its declaration | Try `model dictionary square` and `model dictionary --define StdGeometry.Square`. |
| Explore a subject area | Browse the [scientific ontology previews]. |
| Query a file from Python | Try the [Python SDK](#python-sdk) example. |
| Inspect proofs in the editor | Set up [VS Code Integration](#vs-code-integration). |

## Release Status

[MODEL v0.11.0] — 2027-01-02.  Added executable language guides, ten semantic introspection
commands, and offline benchmarks for human developers and AI agents.

MODEL is in Alpha.  The release badge identifies the release documented in this checkout.  Run
`model --version` and select the matching entry in the [release notes archive] for exact
installation commands, changes, and rollback steps.  See the [migration policy] before upgrading
code that imports domain implementations directly.

The [changelog] lists changes by release.  See the [release report] for reproduction instructions and
[PyPI Publication](#pypi-publication) for how development and stable builds are published.

## Features

- Write facts and rules in controlled English or in `.model` files.
- Use [ontology dictionaries] to give terms stable IDs, localized labels, and inflections.
- Check [propositional arguments] with truth tables, named inference steps, and counterexamples.
- Check [first-order claims] with typed predicates and quantifiers, and inspect countermodels.
- Trace a conclusion to its premises and replay supported proof certificates.
- Import [structured results] as typed facts and trace each assertion to its source row.
- Query a knowledge graph, solve equations, and check physical units.  Browse the [worked examples].
- Use the CLI, [Python and Node.js SDKs][SDK guide], or [VS Code extension][VS Code setup].

## Architecture

The CLI, Python SDK, and editor share a language engine.  It parses an ontology, resolves imports,
and checks declarations before evaluating queries or proving claims.  The Node.js client calls
`model sdk` over JSON Lines.  VS Code sends editor requests to `model lsp`.  See the
[architecture map] to trace a request through the implementation.

### Project Names

Install `modellang-core`, import `modellang_core`, and run `model` or `model-lsp`.  The package
named `model` on PyPI belongs to a different project.  See the [package diagram] for entry points.

## Requirements

Use Python 3.13 or later.  The first installation needs internet access or cached dependencies.
The quickstart works in any directory with MODEL installed.

## Installation

Install MODEL from PyPI in a fresh, activated virtual environment.

```sh
python -m pip install modellang-core
```

For an isolated CLI from PyPI, use `uv tool install modellang-core`.  To try the current source,
run `python -m pip install .` from the repository root in a virtual environment.  For an isolated
CLI from source, use `uv tool install .`.

Check the installation.

```sh
model --version
model self-test
```

Check the reported version and look for a self-test result starting with `PASS`.  See the
[installation guide] for Windows, macOS, Linux, and downloaded wheels.  If you use `uv sync` in a
checkout, prefix commands with `uv run`, as in `uv run model self-test`.

## Quickstart

Start `model` in a terminal.  Enter these lines one at a time.

```text
Every square is a rectangle.
Every rectangle is a quadrilateral.
Tile is a square.
Is Tile a quadrilateral?
Why?
```

Look for `PROVED Tile is_a Quadrilateral`.  The explanation starts with the fact about Tile,
applies the square rule to derive that Tile is a rectangle, then applies the rectangle rule.

Now ask `Is every rectangle a square?`  MODEL answers `UNKNOWN` because the rules only go one
way.  Enter `:help` for commands or `:quit` to exit.  The [REPL guide] covers interactive proofs
and changing assumptions.

### Example Ontology

An ontology records the facts and rules you want MODEL to use.  Save the following as
`tiles.model` in UTF-8.  The header `version: 1` identifies the file format independently of
the MODEL release.  The implicit declaration setting lets this small example introduce names
where they first appear.

```model
ontology: Tiles
version: 1
declarations: implicit

facts:
  - Tile is_a Square
rules:
  inclusion: ?x is_a Square ⇒ ?x is_a Rectangle
  shape: ?x is_a Rectangle ⇒ ?x is_a Quadrilateral
proofs:
  - Tile is_a Quadrilateral
```

Run these commands from the directory containing the file.

```sh
model lint tiles.model
model prove tiles.model
```

Look for `PROVED Tile is a Quadrilateral` and the numbered steps supporting it.  Remove the
`shape` rule and rerun the proof.  The result changes to `UNKNOWN` because the chain now ends
at Rectangle.  Restore the rule before continuing.

### Python SDK

With `modellang-core` installed in your Python environment, run this from the same directory.

```python
from modellang_core import v1

answer = v1.ask('Tile is_a Quadrilateral', file='tiles.model')
print(answer['status'])  # PROVED
```

The [API reference] describes the result fields.  The [first ontology tutorial] shows how to
distinguish a disproved claim from an open question.

### VS Code Integration

Follow the [VS Code setup] to install the extension.  Open `tiles.model` in a trusted workspace.
If the editor cannot find `model`, set `model.serverPath` to its absolute path in User Settings
and reload the window.  See the [VS Code guide] for proof exploration and diagnostics.

### Worked Examples

The [worked examples] include algebra, logic, scientific ontologies, knowledge graphs, and file
conversion.  The [example index] pairs files with commands and expected results.  To verify five
claims using the standard library, run these commands from the checkout root.

```sh
uv run model lint examples/standard.model
uv run model prove examples/standard.model
```

### Command Reference

Use `model --help` to list commands and `model prove --help` for proof options.  To explore the
language offline, run `model guide logic` and then `model guide logic --run`.  The two examples show
how declaring a proposition changes the result of a check.  See the [offline inspection guide] for
symbol lookup and the [command reference] for validation, conversion, diagnostics, and exit codes.

## Configuration

| To change | Where to look |
| --- | --- |
| Syntax and validation for an ontology | Its `version` header and the [migration policy] |
| Dictionary publishers and licenses | Set `MODEL_TRUST_FILE` to the path of your [dictionary trust policy]. |
| An ontology project's dependencies | `model.toml` and the resolved versions in `model.lock`. See [Ontology packages]. |
| The executable VS Code starts | `model.serverPath` in User Settings. See [VS Code setup]. |

Installing a newer CLI leaves existing ontology headers intact.  The [configuration reference] also
covers Python dependencies, repository checks, and automation.

### Automation Contracts

See [CI] and [PR Gates] for the checks each workflow runs.  After `make setup`, run
`make guardrails` to check workflow references and the inputs passed to local actions.  For a setup
failure, compare the workflow's `with` block with the [Python setup inputs].  Run `make workflows`
with actionlint installed to check workflow syntax.

### Hosted Settings Audit

Local checks cannot confirm which jobs GitHub requires for a merge or which publishers the package
indexes trust.  Use the [hosted settings checklist] to compare live settings with the [workflow map]
before changing branch rules or publishing a release.

## Design Boundaries

MODEL checks claims against the facts and rules you supply.  A missing proof can leave a question
`UNKNOWN`.  To disprove a claim, MODEL needs evidence for its opposite.  The [first ontology tutorial]
demonstrates both outcomes.

Inference and enumeration can be expensive.  Start with small, trusted inputs.  For supported proof
certificates, use the [standalone verifier] to replay a proof independently of the reasoning engine.

## Development

From the MODEL checkout, install the locked development tools and run the local checks.

```sh
make setup
make check
```

Make selects the managed environment for `make test` and `make check` without requiring activation.
For Markdown changes, run `make docs` to check links, headers, headings, and contents labels.  See
[repository tools] for Python version and environment overrides and [development setup] for the
editor and optional Lean checks.

## Support MODEL

Help reproduce a bug by sharing the smallest ontology that demonstrates it, the exact command, and
the output of `model --version`.  For proof issues, include the assumptions and expected verdict.
Review [what to include] before posting to the [issue forms].

For a feature request, check the [roadmap] and include an example of the behavior you want.  See
[ways to contribute] to submit a test, example, or documentation fix.

### Security

Report suspected vulnerabilities [privately].  Treat unfamiliar projects and executable adapters as
untrusted.  See the [repository safety] guide for precautions.

## PyPI Publication

A push to `develop` triggers a [TestPyPI rehearsal] that publishes and verifies a development build.
Stable releases go to GitHub before PyPI.  See the [PyPI publication guide] for publisher setup,
eligible tags, and recovery after a partial upload.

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
- Use the [domain and subsystem guides] index to replace old bookmarks to root-level guides.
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

[Python support]: #requirements
[CI workflow]: .github/workflows/ci.yml
[PR gates workflow]: .github/workflows/pr.yml
[agent instructions]: AGENTS.md
[architecture map]: ARCHITECTURE.md
[changelog]: CHANGELOG.md
[workflow map]: CI-CD-WORKFLOWS.md
[CI]: CI-CD-WORKFLOWS.md#ci
[PR Gates]: CI-CD-WORKFLOWS.md#pr-gates
[Code of Conduct]: CODE_OF_CONDUCT.md
[migration policy]: COMPATIBILITY.md
[contributing guide]: CONTRIBUTING.md
[ways to contribute]: CONTRIBUTING.md#ways-to-contribute
[standalone verifier]: DESIGN.md#keep-verification-independent
[development setup]: DEVELOPMENT.md
[distribution readiness]: DEVELOPMENT.md#distribution-readiness
[MIT License]: LICENSE
[user manual]: MANUAL.md
[offline inspection guide]: MANUAL.md#inspect-reasoning-offline
[installation guide]: MANUAL.md#install-model
[release report]: RELEASE.md
[roadmap]: ROADMAP.md
[SDK guide]: SDK.md
[privately]: SECURITY.md
[what to include]: SUPPORT.md#what-to-include
[configuration reference]: docs/CONFIGURATION.md
[Python setup inputs]: docs/CONFIGURATION.md#automation-settings
[documentation index]: docs/README.md
[domain and subsystem guides]: docs/README.md#domain-and-subsystem-guides
[repository tools]: docs/REPOSITORY_TOOLS.md
[API reference]: docs/api/README.md
[package diagram]: docs/architecture/README.md#project-names
[change impact map]: docs/architecture/change-impact-map.md
[coverage summaries]: docs/coverage-summaries.md
[Ontology packages]: docs/distribution/README.md
[dictionary trust policy]: docs/distribution/README.md#verify-dictionary-provenance
[VS Code guide]: docs/editor/README.md
[engineering guidance]: docs/engineering.md
[file policies]: docs/file-policies.md
[repository guardrails]: docs/guardrails.md
[hosted settings checklist]: docs/hosted-audit.md
[REPL guide]: docs/interactive/repl.md
[structured results]: docs/interop/README.md#structured-results
[four languages]: docs/language-comparison.md
[propositional arguments]: docs/logic/README.md#explaining-arguments
[first-order claims]: docs/logic/README.md#fixed-arity-predicates
[ontology dictionaries]: docs/natural-language/README.md#ontology-dictionaries
[adoption playbook]: docs/playbooks/adopt-popo.md
[PyPI publication guide]: docs/publishing.md
[TestPyPI rehearsal]: docs/publishing.md#rehearse-on-testpypi
[release contracts]: docs/release-contracts.md
[release notes archive]: docs/releases/README.md
[MODEL v0.11.0]: docs/releases/v0.11.0.md
[repository safety]: docs/repository-safety.md
[scientific ontology previews]: docs/science/README.md
[source inventory]: docs/source-inventory.md
[first ontology tutorial]: docs/tutorials/first-ontology.md
[worked examples]: docs/worked-examples.md
[command reference]: docs/worked-examples.md#command-reference
[VS Code setup]: editors/vscode/README.md
[bundled client licenses]: editors/vscode/THIRD_PARTY.md
[example index]: examples/README.md
[Developer onboarding]: https://github.com/Dagitali/engineering/blob/main/development/onboarding.md
[Release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[Testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
[issue forms]: https://github.com/Dagitali/model/issues/new/choose
[CI badge]: https://img.shields.io/badge/CI-workflow-2088FF.svg?logo=github
[PR gates badge]: https://img.shields.io/badge/PR%20Gates-workflow-2088FF.svg?logo=github
[license badge]: https://img.shields.io/badge/license-MIT-green.svg
[Python badge]: https://img.shields.io/badge/python-3.13%2B-blue.svg
[release badge]: https://img.shields.io/badge/release-0.11.0-blue.svg
[language reference]: spec/SPEC.md
[test layout]: tests/README.md
