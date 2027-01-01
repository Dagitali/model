<!--
DEVELOPMENT.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Development environment setup and validation procedures.

Maintainer Notes
- Keep local checks separate from packaging and publication prerequisites.
- Keep commands aligned with Make and the supported interpreter matrix.
-->

# Developing and Validating MODEL

The Python package uses `uv_build` and includes text ontologies as package data.  The repository
deliberately does not depend on a published copy of itself.  Project metadata specifies dependency
ranges.  The release includes `uv.lock`.  Use `uv sync --frozen` to reproduce its dependency
selection.

- [Local Checks](#local-checks)
- [Update the Roadmap for Every Release](#update-the-roadmap-for-every-release)
- [Build the Distributions](#build-the-distributions)
- [Automation](#automation)
- [Components](#components)
  - [Proof Verification](#proof-verification)
  - [Ontology Packages](#ontology-packages)
- [Language Server and Client](#language-server-and-client)
- [Distribution Readiness](#distribution-readiness)
- [Python Quality Checks](#python-quality-checks)

## Local Checks

Use Git, uv, and GNU Make from the repository root.  Python 3.13 is the development default.  The
runtime and quality checks run on Python 3.13 and 3.14.  The optional quality group installs Popo
from a pinned Git revision.  The following commands use a POSIX shell.

```sh
make setup
make check
. .venv/bin/activate
model prove examples/standard.model
model self-test
```

Make selects the managed environment for its own recipes.  Activate it for direct CLI commands.  See
the [tool reference] for Windows and custom environments.

Use `make hooks` for pre-commit and pre-push checks.  To include Commitizen's commit-message check,
run `pre-commit install` in the activated environment.  If a runtime-only sync removes the quality
tools, run `make setup` again.

Make and CI use the Ruff version in `uv.lock`.  Pre-commit also runs Ruff in separate hook
environments configured in `.pre-commit-config.yaml`.  Keep autopep8 and Ruff at 88 columns and
target Python 3.13 in pyupgrade and Ruff.  Review formatter changes separately when upgrading.
See the [tool reference] and [guardrails] for detailed commands and scope.

For the VS Code grammar, use Node.js 22+ and install the two test dependencies locally.

```sh
npm install --no-save --ignore-scripts vscode-textmate@9 vscode-oniguruma@2
node tools/test_grammar.cjs
```

## Update the Roadmap for Every Release

Follow the [release checklist] to write one dated note.  With the development environment active,
preview the generated records from the repository root.

```sh
python -B tools/release_policy.py sync-records
```

Review the diff before adding `--write`.  This updates the delivered milestone in `ROADMAP.md`, the
archive, the changelog, and the README summary and badge.  Review planned milestones and pending
changes separately.  Run `make docs records` to check the result.  The release verifier compares the
source archive and VSIX copies of the roadmap with the root file.  CI also includes `ROADMAP.md` in
the `MODEL-distributions` artifact.

## Build the Distributions

After `make setup`, use Node.js 22 or later and npm.  Choose an empty output directory.  For
example, in a POSIX shell, build and test the packages in a temporary directory.

```sh
export PYTHON_DIST_DIR="$(mktemp -d)"
make check-release
```

`make build` builds and verifies the wheel, source archive, Node.js SDK, and VSIX.
`make check-release` also checks the release records and tests both Python installations in
separate environments outside the checkout.  See the [artifact contracts] for the checks on
each format.  To reuse these builds in the same shell, run
`uv run --no-sync python -m pytest tests/e2e`.  Unset `PYTHON_DIST_DIR` to return to `dist/`.

## Automation

See [CI and delivery] for triggers, permissions, compatibility checks, and artifact handling.  Read
[Trusted Publishing] before merging to `develop` or preparing an annotated release tag.

## Components

Use the [architecture map] to trace execution across components.  Python module names below are
relative to `modellang_core/` unless a different directory is shown.

| Component | Where to Look |
| --- | --- |
| Command dispatch | `cli/main.py` |
| Parsing, linking, and ontology checks | `language/syntax.py`, `language/loading.py`, `language/declarations.py`, `language/resolution.py`, and `language/validation.py` |
| Natural sciences | `science/`, including shared SI conversions |
| Mathematical domains | `math/`, including probability, causal inference, and information theory |
| Horn inference, assumption proposals, propositional analysis, spatial and temporal reasoning, and proof search | `logic/` |
| Computer science | `tech/computer_science.py` |
| Controlled-language translation | `natural_language/`, `ontology/vocabulary.py`, and `vocabulary.model` |
| Diagnostics and standard ontologies | `language/diagnostics.py` and `stdlib/` |
| Optional local chat adapter | `tools/local_chat_adapter.py` |
| Regression tests and runnable examples | `tests/` and `examples/` |
| Grammar and semantics | `spec/` |
| Extension sources | `editors/vscode/` |

### Proof Verification

Run the standalone verifier with
`python3 -IS modellang_core/kernel.py examples/proofs/squares.modelproof`.

With Lean 4 on PATH, the [Lean tests] also exercise generated proofs, rejection of an invalid proof,
and round trips between MODEL and Lean.  The reference toolchain is Lean 4.24.0.  See
[Lean interchange] for the supported declarations.

### Ontology Packages

Package tests use temporary local projects and a local Git repository.  Install Git to exercise tag
backtracking.  After editing a bundled project, refresh its lock, rebuild its archive, and
regenerate the Markdown in `projects/artifacts`.  Run
`model sync projects/lesson --frozen --offline` to check the published example.  See the
[package guide] for the three-package lesson.

## Language Server and Client

The stdio server lives in `modellang_core/editor/server.py`.  Within that package, `document.py`
indexes buffers and analyzes proofs, and `workspace.py` handles completion and cross-file edits.
Run `python -m pytest tests/unit/editor tests/integration/editor` to exercise these services.

Rebuild the editor bundle after changing `editors/vscode/client.js` or updating dependencies in
`tools/client/`.  Use Node.js 22 or later and npm.  Work from the source root with the CLI on PATH.
The build checks that `engines.vscode` in `editors/vscode/package.json` matches the installed
`vscode-languageclient` requirement.  If it changes, update the extension's requirements and
document the compatibility change in the release notes.

```sh
(cd tools/client && npm ci --ignore-scripts)
node tools/client/build.cjs
node tools/client/test.cjs
python tools/build_vsix.py
```

Review both generated files, `editors/vscode/extension.js` and `editors/vscode/THIRD_PARTY.md`, and
commit changes to them with their inputs.  The VSIX packager reads those files directly.

The in-memory test loads `client.js`, supplies a test language client and VS Code UI, and connects
to a real `model lsp` process over JSON-RPC.  To exercise the packaged bundle, use the optional
`tools/test_editor.cjs` desktop test.  Give the host an isolated profile and a workspace with a copy
of `examples/proofs/squares.model`.  It edits a test buffer, reverts it, and writes `result.txt`.
Keep the generated `node_modules` out of the release archive.

## Distribution Readiness

Clone the repository with `gh repo clone Dagitali/model` and work from the directory containing
`pyproject.toml`.  Use a clean checkout and a fresh distribution directory to keep local edits and
older artifacts out of the release set.

MODEL is licensed under the [MIT License].  Before public distribution, review the wheel and source
archive for the copyright and permission notices from `LICENSE`.  Confirm ownership of the package
and editor publisher names.  Check `modellang-core` separately on each registry.

Keep TestPyPI and PyPI credentials and environments separate.  Prefer distinct trusted publishers
with protected environments.  Check the metadata and rendered description before any upload.  Verify
the TestPyPI build in an isolated environment with dependencies installed separately, run
`model self-test`, and compare artifact hashes before approving a production upload.  A successful
GitHub build does not reserve a registry name.  Never install the unrelated distribution named
`model` for this language.

## Python Quality Checks

Run `make help` for focused commands.  The [domain suites] pair each package with its unit and
integration tests.  For example, after activating the environment, run
`python -m pytest tests/unit/science tests/integration/science` for the natural sciences.  See the
[test layout] for discovery and fixture examples.  The [Python guide] distinguishes the enforced
strict set from the full-package audit.  Use `make coverage` to find missed branches and
`make test-meta` for offline repository checks.  See [coverage summaries] to read the report or
display a single module as Markdown.

After changing execution dependencies, run
`python -m pytest tests/meta/repository/test_m_architecture.py tests/meta/repository/test_m_delivery.py`.
Use `python -m tools.core_boundaries --behavior` to compare CLI, SDK, and proof results with
`spec/execution-baseline.json`.  Review platform-specific paths and system error messages.

For a release, run `make check-release` after `make setup`.  This builds the artifacts and checks a
typed client against each installed Python distribution.  Use `make check-all` to include workflow
validation with actionlint and the full source suite.

[architecture map]: ARCHITECTURE.md
[CI and delivery]: CI-CD-WORKFLOWS.md
[MIT License]: LICENSE
[tool reference]: docs/REPOSITORY_TOOLS.md
[coverage summaries]: docs/coverage-summaries.md
[package guide]: docs/distribution/README.md#try-the-three-package-lesson
[guardrails]: docs/guardrails.md
[Lean interchange]: docs/interop/lean.md
[Trusted Publishing]: docs/publishing.md
[Python guide]: docs/python-style.md
[artifact contracts]: docs/release-contracts.md#artifact-contracts
[release checklist]: docs/releases/README.md#release-checklist
[test layout]: tests/README.md
[domain suites]: tests/README.md#domain-suites
[Lean tests]: tests/integration/interop/test_i_lean.py
