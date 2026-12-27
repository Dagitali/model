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
from a pinned Git revision.

```sh
make setup
make check
. .venv/bin/activate
model prove examples/standard.model
model self-test
```

Use `make hooks` to opt into pre-commit checks and pre-push validation.  A runtime-only sync can
remove these tools.  Run `make setup` again to restore them.  Local and hosted checks use Ruff
from `uv.lock`.  Keep autopep8 and Ruff at 88 columns and target Python 3.13 in pyupgrade and Ruff.
Review formatter changes separately when upgrading.  See the [tool reference] and
[guardrails] for detailed commands and scope.

For the VS Code grammar, use Node.js 22+ and install the two test dependencies locally.

```sh
npm install --no-save --ignore-scripts vscode-textmate@9 vscode-oniguruma@2
node tools/test_grammar.cjs
```

## Update the Roadmap for Every Release

Edit the root `ROADMAP.md` when bumping the package version.  Move the current release from planned
to delivered, describe what shipped, and link its guide.  Keep unfinished work under a later target
and retain prior history.  Review the next milestone.  The release verifier rejects stale versions,
duplicates, and out-of-order rows.  It compares the source distribution and VS Code copy byte for
byte with the root file.  CI also publishes the standalone roadmap with the build artifacts.

## Build the Distributions

```sh
uv run node sdk/node/test.mjs
uv build
npm pack ./sdk/node --ignore-scripts --pack-destination dist
uv run python tools/build_vsix.py
uv run python tools/verify_release.py
```

The verifier checks the wheel metadata, command entry point, packaged ontologies, source archive,
extension manifest, and optional tag argument.  To test the resulting installation, install the
wheel in a separate environment, change to a directory outside the source tree and run `model prove`
on a copy of `examples/standard.model`.

## Automation

See [CI and delivery] for triggers, permissions, compatibility checks, and artifact handling.  Read
[Trusted Publishing] before merging to `develop` or preparing an annotated release tag.

## Components

Use the [architecture map] to trace execution across components.  Python module names below are
relative to `modellang_core/` unless a different directory is shown.

| Component | Where to Look |
| --- | --- |
| Command dispatch and controlled-English adapter | `cli.py` |
| Parsing, linking, and ontology checks | `syntax.py`, `logic/horn.py`, and `modules.py` |
| Natural sciences | `science/` and shared SI conversions in `si.py` |
| Mathematical domains | `math/algebra.py`, `math/category.py`, and `math/expressions.py` |
| Mathematical reasoning | `logic/formulas.py`, `integers.py`, `logic/prover.py`, and `logic/strategies.py` |
| Computer science | `tech/computer_science.py` |
| Controlled-language translation | `language.py` and `vocabulary.model` |
| Diagnostics and built-in vocabularies | `diagnostics.py` and `stdlib/` |
| Optional local chat adapter | `tools/local_chat_adapter.py` |
| Regression tests and runnable programs by version | `tests/` and `examples/` |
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

The stdio server lives in `modellang_core/server.py`.  The document index, completion, and proof
analysis are in `modellang_core/editor.py`.  Run
`python -m pytest tests/integration/test_i_editor.py` to exercise the server.

The VSIX includes a checked-in JavaScript bundle.  Use Node.js 22 or later to rebuild after editing
`editors/vscode/client.js`.  Work from the source root with the CLI installed and on PATH.

```sh
(cd tools/client && npm ci --ignore-scripts)
node tools/client/build.cjs
node tools/client/test.cjs
python tools/build_vsix.py
```

The client test connects a real JSON-RPC stream to `model lsp` and supplies in-memory VS Code UI
functions.  The optional `tools/test_editor.cjs` script is for the desktop VS Code extension test
host.  Give that host an isolated profile and a disposable workspace containing a copy of
`examples/proofs/squares.model`.  It edits a test buffer, reverts it, and writes `result.txt`.  Keep
the generated `node_modules` out of the release archive.

## Distribution Readiness

The private GitHub repository is `Dagitali/model`.  A checkout can be created with
`gh repo clone Dagitali/model`.  Work from the directory containing `pyproject.toml`.  Build from a
clean checkout so previously built versions cannot enter the release set.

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

For a release, run `make check-release` after `make setup`.  This builds the artifacts and checks a
typed client against each installed Python distribution.  Use `make check-all` to include workflow
validation and the full suite.

[architecture map]: ARCHITECTURE.md
[CI and delivery]: CI-CD-WORKFLOWS.md
[Lean interchange]: LEAN.md
[MIT License]: LICENSE
[package guide]: PACKAGES.md#try-the-three-package-lesson
[tool reference]: docs/REPOSITORY_TOOLS.md
[coverage summaries]: docs/coverage-summaries.md
[guardrails]: docs/guardrails.md
[Trusted Publishing]: docs/publishing.md
[Python guide]: docs/python-style.md
[test layout]: tests/README.md
[domain suites]: tests/README.md#domain-suites
[Lean tests]: tests/integration/test_i_lean.py
