<!--
REPOSITORY_TOOLS.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Consumer-selected repository checks and explicit setup operations.

Maintainer Notes
- Keep consumer identities and supported workflows in caller policy.
- Keep write/network operations outside check-all.
- Distinguish `popo check-all` from MODEL's `make check-all`, which builds and installs artifacts.
- Verify commands against the locked Popo revision, guardrails profile, and Makefile.
-->

# Repository Tools

MODEL uses the installed `popo` CLI for shared repository checks.  Popo's checker modules are
internal implementation details.  Policies can live under `[tool.popo]` in [pyproject.toml] or at
the top level of `popo.toml`.  Follow the [setup instructions](#explicit-operations) before running
the commands below.

- [Read-Only Checks](#read-only-checks)
- [Consumer Configuration](#consumer-configuration)
- [Local Quality Gates](#local-quality-gates)
- [Explicit Operations](#explicit-operations)
- [Adoption and Evidence](#adoption-and-evidence)

## Read-Only Checks

To reproduce `make guardrails`, run `popo check-all --profile guardrails` in the activated
environment.  The profile reads local inputs without installing dependencies, rewriting files, or
installing Git hooks.  To investigate one failure, run the corresponding command below from the
repository root.

| Command | Contract |
| --- | --- |
| `popo check-dependency-boundaries` | Runtime requirements against package metadata |
| `popo check-automation-contracts` | Workflow references and inputs to local actions |
| `popo check-python-source` | Annotations, parameter layout, and docstrings in selected modules |
| `popo check-docs` | Local Markdown links, anchors, Title Case, and reference definitions |
| `popo check-required-files` | Required paths relative to the repository root |
| `popo check-github-actions-pins` | Remote action references pinned to full commit SHAs |
| `popo check-repository-safety` | Workflow triggers and the editor client's npm manifest and lockfile |
| `popo check-guardrail-parity` | The commands in Make, the local hook, and CI |
| `popo check-python-policy` | Supported Python versions, the default interpreter, and tool targets |

MODEL opts into Markdown style checks for Git-tracked `*.md` files.  Popo checks CommonMark headings
for Title Case, accounting for inline code and YAML front matter.  It checks single-line reference
definitions for duplicate labels, order, and placement.  Put definitions at the end of the file.
Sort by destination, then by label, comparing both case-sensitively.  Labels that differ only in
case count as duplicates.  Review multiline definitions separately.

For Markdown changes, follow up with `make docs`.  It also checks file headers, contents labels, and
headings generated from GitHub templates.  The [file policies] explain which checks inspect new
files.  The [Markdown tutorial] shows how to diagnose broken anchors and verify a repair.

The [Popo repository tools guide] on `main` describes three additional read-only checks outside
MODEL's profile.

| Optional Command | Contract |
| --- | --- |
| `popo check-file-manifest` | Check paths and hashes against a reviewed manifest. Use `--reference` to compare another checkout. |
| `popo check-uv-sources` | Check registry sources, artifact hosts, SHA-256 hashes, and pinned Git dependencies. |
| `popo check-dbt-package` | Check the declared source, lockfile, and installed package. Use `--metadata-only` before installation. |

## Consumer Configuration

MODEL selects checks in `[tool.popo.profiles.guardrails]` in [pyproject.toml].  Separate tables
configure individual checks.  For example, the Markdown policy preserves the spelling of release and
SDK identifiers, the generated lesson name, and npm.

```toml
[tool.popo.docs-style]
title-case = true
brands = ["rc", "v1", "lesson", "npm"]
reference-order = true
reference-footer = true
```

Run `popo explain --profile guardrails` to see the active configuration path and check order
without running the checks.  If the list differs from [check selection], look for a standalone
`popo.toml` at the repository root.  Popo uses that file instead of the embedded policy.  Its
top-level `[docs-style]` table corresponds to `[tool.popo.docs-style]` above.

MODEL has no `[tool.popo.repository-tools]` table.  Running any of the three optional checks
directly reports `repository-tools must be a TOML table`.  To adopt one, configure its inputs,
verify it independently, and add its name to the profile's `checks` list.  Configuration alone does
not change the profile.

## Local Quality Gates

The [Makefile] combines Popo checks with MODEL's language tests, release validation, and packaging
tasks.  Use `make check` for the offline suite after setup.

The root Makefile configures three local files.  [common.mk] combines the selected checks, builds,
and formatting targets.  [python.mk] manages the Python environment and runs tools and host tests.
[policy.mk] dispatches shared repository checks to Popo.

| Command | Result |
| --- | --- |
| `make guardrails` | Run the shared Popo profile used by local hooks and CI |
| `make check-model-headers` | Check that each tracked `.model` file has exactly one `version: 1` header |
| `make check` | Run guardrails, lint, type checks, release records, conformance, and the source pytest suites |
| `make lint` | Check Python style, import order, and formatting |
| `make format-check` | Check formatting without editing files |
| `make help` | List common validation targets |
| `make types` / `make typecheck` | Check selected files or include the SDK consumer as well |
| `make type-audit` | Report outstanding typing problems across the full implementation |
| `make check-python-source` | Verify selected signatures and NumPy docstrings |
| `make check-file-headers` / `make check-required-files` | Check Python and Markdown headers or mandatory paths |
| `make records` | Check branch, optional release tag, manifests, release records, CLI, and server versions |
| `make release-changelog RELEASE_VERSION=x.y.z` | Run the record checks and require a dated entry for that version |
| `make conformance` | Check grammar and language conformance cases |
| `make test` | Run unit, integration, and meta tests without building distributions |
| `make test-host` | Run pytest with optional host paths and arguments |
| `make test-unit` / `make test-integration` | Run the selected pytest suite |
| `make test-meta` | Check repository structure, automation, and API contracts |
| `make coverage` | Measure the source suites with [branch coverage] |
| `make docs-markdown` | Run the shared Popo Markdown checks |
| `make docs` | Check headers, links, contents labels, release indexes, module and guide inventories, Python exports, sample syntax, CLI command names, complete MODEL examples, and Title Case, including GitHub-generated headings |
| `make workflows` | Check GitHub Actions with an installed actionlint |

## Explicit Operations

Install Git, uv, and GNU Make.  Use Python 3.13 or 3.14 for the locked quality tools.  Building all
artifacts also requires Node.js 22+ and npm.  From the repository root in a POSIX shell, run

```sh
make setup
. .venv/bin/activate
popo explain --profile guardrails
```

Use `make venv` to create the environment without installing dependencies.  Both `make setup` and
`make dev` reuse a compatible environment.  If the requested Python minor version differs, choose a
separate directory, for example `make dev PY=3.14 VENV_DIR=venv/314`.  Pass the same `VENV_DIR` to
subsequent checks.

On Windows, use GNU Make with `sh` and `awk` on PATH, for example in Git Bash.  Run `make setup`
and `make show-venv` to verify the selected `Scripts/python.exe`.  For a custom environment, use
the same path for setup and checks.

```sh
make setup VENV_DIR="C:/Dev Tools/model-env"
make check VENV_DIR="C:/Dev Tools/model-env"
```

In PowerShell without a POSIX shell, run `uv sync --locked --group quality`, activate the
environment with `.venv\Scripts\Activate.ps1` and run the underlying commands from the [Makefile].

`make check-all` runs `make check`, `make workflows`, and `make check-release`.  It requires
actionlint and can download dependencies and build distributions.  Use `make guardrails` for the
read-only Popo profile alone.

| Command | Result |
| --- | --- |
| `make audit-github-settings` | Run the read-only [hosted settings audit] using authenticated `gh` |
| `make audit-secrets` | Scan staged changes and local Git history with Gitleaks and redacted output |
| `make venv` | Create or verify the development environment without syncing dependencies |
| `make install` | Install the locked runtime dependencies and keep existing development tools |
| `make setup` | Sync the locked quality environment and check installed dependencies |
| `make format` | Rewrite Python imports and formatting |
| `make test-distribution` | Run `make build` to verify artifact contents and metadata |
| `make test-e2e` | Build the distributions and type-check the SDK client against each installed Python artifact |
| `make test-full` | Run the default suite, distribution checks, and installation tests |
| `make check-release` | Check release records and run `make test-e2e` |
| `make check-all` | Include workflows and release checks alongside the offline suite |
| `make build` | Build Python archives, the Node SDK, and VSIX, then verify their contents |
| `make hooks` | Install the optional local pre-commit and pre-push hooks |

Hook installation is optional.  Neither `make setup` nor `popo check-all` installs hooks.  MODEL
uses `make hooks` to install the pre-commit and pre-push stages explicitly.  Run
`pre-commit install` in the activated environment to install all three stages listed in the
[local hooks], including Commitizen at `commit-msg`.  The following commands exercise only the
pre-commit and pre-push stages on a feature branch.  Some hooks rewrite files, so review the
resulting diff.

```sh
pre-commit run --all-files
pre-commit run --hook-stage pre-push --all-files
```

The `no-commit-to-branch` hook rejects direct commits on `develop` and `main`.  It also reports
failure on those branches during a manual `pre-commit run --all-files`.  Use `make check` to
validate a protected branch checkout and follow the [branch routing guide] for changes.

The commit stage runs `make guardrails` and reports mixed line endings without rewriting files.
Markdown changes trigger `make docs` to check links, headers, contents labels, and release indexes.
When changing a dated note, preview `python tools/release_policy.py sync-records` before adding
`--write`.  Include the note and the updated indexes in the same commit.

To reproduce the check on staged Markdown, run `pre-commit run make-docs` without `--all-files` or
`--files`.  Those options leave unstaged edits visible.  See the [file policies] for which checks
include new files.

Python source and stub changes trigger `make check-pre-commit` for locked lint, formatting, and type
checks.  The separate mypy mirror runs only on request with
`pre-commit run mypy --hook-stage manual --all-files`.  The pre-push hook runs
`make check-pre-push`, which delegates to `make check`.

Use a fresh output directory for release testing.  The default is `dist/`.  To keep existing
artifacts, run `make check-release PYTHON_DIST_DIR="release output"` with an unused directory.  The
Python, Node, and VSIX builds and their checks all use that directory.

After `make setup` and `make build`, run `uv run --no-sync python tools/test_dist.py dist` to
compare the project SDK with separate wheel and source installations.  The project interpreter
provides the reference SDK’s runtime dependencies.  Add `--check-types` to include the same client
type checks as `make test-e2e`.  The [development guide] covers the Node client, VSIX, and desktop
tests.  The [guardrails guide] describes enforcement and how to update the tools.

## Adoption and Evidence

Before changing the profile or upgrading Popo, record the selected checks, versions, exit statuses,
and findings.  For an upgrade, review the pinned Git revision in [pyproject.toml] and the matching
[lockfile] change.  Run `make setup` and repeat the checks on the same inputs.  Investigate any
findings that disappeared.  The [adoption playbook] explains how to compare results and share
redacted examples.

Keep language conformance, SDK compatibility, and release tests in MODEL.  Report shared checker
defects to Popo with a minimal reproduction.  Use `popo check-guardrail-parity` to compare the
commands in Make, the hook, and CI.  Run `pre-commit run popo --all-files` to exercise the hook.

Review hosted CI results and [security checks] separately.  MODEL's quality audit exports locked
registry dependencies for `pip-audit`, including Popo's registry dependencies.  It omits Popo itself
from the export.  For Popo and other Git dependencies, complete these steps before accepting a
revision change.

1. Confirm the upstream owner and repository.  Match the full commit ID in the manifest to the
   resolved revision in `uv.lock`.  Review the upstream diff from the previous pin.
2. Check changes to build hooks, executable entry points, network access, and transitive
   dependencies.  Record the old and new revisions and the review outcome in the PR.
3. In a disposable checkout, run `make setup`, `make guardrails`, `popo check-guardrail-parity`, and
   `make check`.  Compare the results with the previous pin and explain lost checks.
4. Confirm that the quality dependency audit passes.  If the revision cannot be verified, keep the
   previous pin until the maintainer resolves the discrepancy.

[common.mk]: ../.make/common.mk
[policy.mk]: ../.make/policy.mk
[python.mk]: ../.make/python.mk
[local hooks]: ../.pre-commit-config.yaml
[security checks]: ../CI-CD-WORKFLOWS.md#security-checks
[branch routing guide]: ../CONTRIBUTING.md#protected-branches-and-pr-routing
[development guide]: ../DEVELOPMENT.md
[Makefile]: ../Makefile
[pyproject.toml]: ../pyproject.toml
[lockfile]: ../uv.lock
[check selection]: CONFIGURATION.md#check-selection
[branch coverage]: coverage-summaries.md
[file policies]: file-policies.md
[guardrails guide]: guardrails.md
[hosted settings audit]: hosted-audit.md
[Popo repository tools guide]: https://github.com/Dagitali/popo/blob/main/docs/REPOSITORY_TOOLS.md
[adoption playbook]: playbooks/adopt-popo.md
[Markdown tutorial]: tutorials/check-first-repository.md
