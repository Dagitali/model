# Developing and validating MODEL

The Python package uses uv_build and includes text ontologies as package data. The repository deliberately does not depend on a published copy of itself. Project metadata specifies dependency ranges. The candidate includes uv.lock. Use `uv sync --frozen` to reproduce its dependency selection.

## Local checks

RC1 uses Ruff 0.15.1 for local and hosted checks. Review lint and formatting changes together before upgrading the pinned version.

```sh
uv sync
uv run python -m unittest discover -v
uvx ruff@0.15.1 check .
uvx ruff@0.15.1 format --check .
uv run model prove examples/standard.model
uv run model self-test
uv run python tools/conformance.py
```

For the VS Code grammar, use Node.js 22+ and install the two test dependencies locally.

```sh
npm install --no-save --ignore-scripts vscode-textmate@9 vscode-oniguruma@2
node tools/test_grammar.cjs
```

## Update the roadmap for every release

Edit the root ROADMAP.md when bumping the package version. Move the current release from planned to delivered, describe what shipped, and link its guide. Keep unfinished work under a later target and retain prior history. Review the next milestone. The release verifier rejects stale versions, duplicates and out-of-order rows. It compares the source distribution and VS Code copy byte for byte with the root file. CI also publishes the standalone roadmap with the build artifacts.

## Build the distributions

```sh
uv run node sdk/node/test.mjs
uv build
npm pack ./sdk/node --ignore-scripts --pack-destination dist
uv run python tools/build_vsix.py
uv run python tools/verify_release.py
```

The verifier checks the wheel metadata, command entry point, packaged ontologies, source archive, extension manifest and optional tag argument. To test the resulting installation, install the wheel in a separate environment, change to a directory outside the source tree and run model prove on a copy of examples/standard.model.

## Automation

.github/workflows/ci.yml runs on pushes, pull requests and manual dispatch. It tests Python 3.10, 3.13 and 3.14 across Linux, macOS and Windows. After the test matrix it checks style and TextMate scopes, builds the artifacts, verifies a v-prefixed tag against the package version when present and tests an installed wheel outside the checkout. The wheel, source distribution, VSIX and roadmap are uploaded together. No publication or release credentials are configured.

## Components

- modellang_core/cli.py contains the command dispatcher and controlled-English adapter.
- syntax.py, logic.py and modules.py parse, link and check ontologies.
- formulas.py, mathematics.py, algebra.py, integers.py, prover.py and strategies.py implement mathematical reasoning.
- language.py and vocabulary.model implement the controlled-language translator. tools/local_chat_adapter.py is an optional example adapter.
- diagnostics.py and stdlib/ contain source diagnostics and the built-in vocabularies.
- tests/ contains the regression tests. examples/ contains runnable programs for each version.
- spec/ contains the grammar and semantics. editors/vscode/ contains extension sources.

No license has been selected. Before public distribution, choose licensing terms and confirm ownership of the package and editor publisher names.

When Lean 4 is on PATH the integration tests also compile three generated files. The reference toolchain is Lean 4.24.0. Run the standalone verifier with python3 -IS modellang_core/kernel.py examples/proofs/squares.modelproof.

Package tests use temporary local projects and a local Git repository. Install Git to exercise tag backtracking. After editing a bundled project, refresh its lock, rebuild its archive and regenerate the Markdown in projects/artifacts. Run model sync projects/lesson --frozen --offline to check the published example.

## Language server and client

The stdio server lives in modellang_core/server.py. The document index, completion and proof analysis are in modellang_core/editor.py. Run python -m unittest tests.test_editor to exercise the server.

The VSIX includes a checked-in JavaScript bundle. Use Node.js 22 or later to rebuild after editing editors/vscode/client.js. Work from the source root with the CLI installed and on PATH.

```sh
npm ci --prefix tools/client --ignore-scripts
node tools/client/build.cjs
node tools/client/test.cjs
python tools/build_vsix.py
```

The client test connects a real JSON-RPC stream to model lsp and supplies in-memory VS Code UI functions. The optional tools/test_editor.cjs script is for the desktop VS Code extension test host. Give that host an isolated profile and a disposable workspace containing a copy of examples/proofs/squares.model. It edits a test buffer, reverts it and writes result.txt. Keep the generated node_modules out of the release archive.

## Distribution readiness

The private GitHub repository is `Dagitali/model`. A checkout can be created with `gh repo clone Dagitali/model`. Work from the directory containing `pyproject.toml`. Build from a clean checkout so previously built versions cannot enter the release set.

For a future registry release, confirm the distribution name `modellang-core` separately on each service, settle the project license, and review the wheel and source archive contents. Keep TestPyPI and PyPI credentials and environments separate. Prefer distinct trusted publishers with protected environments. Check the metadata and rendered description before any upload. Verify the TestPyPI build in an isolated environment with dependencies installed separately, run `model self-test`, and compare artifact hashes before approving a production upload. A successful GitHub build does not reserve a registry name. Never install the unrelated distribution named `model` for this language.
