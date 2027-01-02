<!--
CI-CD-WORKFLOWS.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Workflow roles, triggers, validation layers, and publication boundaries.

Maintainer Notes
- Keep claims grounded in repository sources and preserve consumer-owned policy.
- Link to detailed guidance rather than maintaining competing copies.
-->

# CI/CD Workflow Map

The [workflow files] define how MODEL tests and publishes changes.  Use the [hosted settings audit]
to verify branch rules, environment reviewers, and publisher settings in GitHub and on each index.

- [Workflow Overview](#workflow-overview)
- [PR Gates and CI](#pr-gates-and-ci)
  - [PR Gates](#pr-gates)
  - [CI](#ci)
- [Security and Inventory](#security-and-inventory)
  - [Security Checks](#security-checks)
  - [SBOM](#sbom)
- [Disposable Installation Test](#disposable-installation-test)
- [Release Validation and Publication](#release-validation-and-publication)
  - [Review and Permissions](#review-and-permissions)
- [How the Workflows Interact](#how-the-workflows-interact)
- [Required Checks and Local Validation](#required-checks-and-local-validation)

## Workflow Overview

| Workflow | Trigger | Responsibility |
| --- | --- | --- |
| [Documentation] | All PR targets and merge groups | Run `make docs` on Python 3.13, including for code-only changes. |
| [PR Gates] | GitFlow pushes, integration PRs, and merge groups | Check routing, release records, source quality, and coverage. |
| [CI] | Integration PRs and merge groups, pushes to `develop`, `main`, release, and hotfix branches, version tags, or manual dispatch | Test dependencies, platforms, clients, and distributions. |
| [Security] | PR Gates on pull requests and merge groups, Monday at 07:23 UTC, or manual dispatch | Audit Python and editor dependencies, scan source and Git history, and verify the enterprise image. |
| [SBOM] | Pushes and PRs targeting `main` or `develop`, or manual dispatch | Generate a validated dependency inventory. |
| [Installation] | Manual dispatch | Test clean installations across platforms. |
| [CD] | Push to `develop`, `main`, or a release tag, or dispatch on `main` | Validate releases and publish eligible builds. |

Python jobs that use uv call the local [Python setup action].  It selects the interpreter for uv and
installs from the frozen lockfile unless the caller skips installation.  Jobs that need development
tools run `make setup` to install the locked quality group and check the combined environment with
`uv pip check`.  Release record checks and index verification use Python directly.  External actions
are pinned to full commit SHAs.  Jobs declare their own permissions and checkouts disable credential
persistence.

## PR Gates and CI

### PR Gates

Pushes to `main`, `develop`, and the feature, bugfix, release, hotfix, chore, ci, and docs branch
families run source and release record checks.  PRs and merge groups targeting `main` or `develop`
also run the routing guard and the five [security checks](#security-checks).

Feature work starts from `develop` and returns through a PR.  `Guard pull request target` requires a
same-repository release or hotfix head for `main`.  The optional `PR_TARGET_RULES` variable can
tighten exact-target rules using a full-match `head_pattern` and optional Boolean `same_repository`.
See [configurable PR routing] for defaults and an example.  The queue inherits routing from PRs.
The guard uses no checkout.  Updating this workflow does not change GitHub branch protection.

`Validate release records` checks the [changelog], dated version records, and [roadmap].  The
changelog accepts release candidates.  Release and hotfix branches must match a stable package
version.  A new release needs a dated heading and `docs/releases/vX.Y.Z.md` with a matching MODEL
heading.

Source checks run Ruff, repository guardrails, type checks, SDK conformance, and [branch coverage]
on both Python 3.13 and 3.14.

### CI

CI runs Popo guardrails, Ruff, actionlint, repository meta-tests, and strict typing for the SDK and
selected tools.  The locked matrix covers Python 3.13 and 3.14 on Linux, macOS, and Windows.

A separate Linux matrix tests the newest allowed dependencies and the lowest direct dependencies on
each interpreter.  Each job reports the installed versions and runs the suite in a fresh
environment.  See [dependency coverage] for the lower-bound constraints on Z3 and RDFLib.

CI tests wheel and source installations on Linux with every supported Python version and on macOS
and Windows with Python 3.13.  Each job checks both distributions with Twine before installation.
The shared installation test reads the wheel's `METADATA` and the source archive's `PKG-INFO`.  Both
must declare `modellang-core` and the version in the build's `pyproject.toml`.  Each installation
must report the expected version and run `--help` through both `model` and
`python -m modellang_core`.  The Linux artifact job also tests typed clients against both formats.
The macOS desktop job packages the checked-in extension and tests it in VS Code.  The Linux artifact
job installs the locked npm dependencies, regenerates the bundle and notices, and runs the in-memory
editor and Node.js SDK tests.  It checks the editor inventory against the rebuilt VSIX and uploads
both alongside the Python packages, SDK, and roadmap.  Stable delivery packages the checked-in
editor files.

## Security and Inventory

### Security Checks

PR Gates calls the security workflow for every pull request and merge group targeting `main` or
`develop`.  Both source checks fail if the audits fail.  Pushes run source checks independently.
Require those checks in branch protection to enforce the gate at merge time.

The scheduled, manual, and reusable jobs run pip-audit for locked runtime and quality packages and
npm audit for editor dependencies, including build tools.  Advisory queries send package names and
versions to PyPI or npm.  The quality audit includes Popo's registry dependencies.  Follow the
[Git dependency review] for the pinned Popo revision itself.  The jobs apply no automatic fixes.
Both Python jobs check lock freshness before exporting exact versions.  They remove environment
markers only for advisory lookup, retain distinct platform versions, and reject direct URLs or
unpinned requirements.  The editor job checks lock consistency with a script-free npm dry run.
Stale locks and scanner errors fail the gate.  Run `uv lock --check` and, in `tools/client`,
`npm ci --dry-run --ignore-scripts --include=dev --no-audit --no-fund` to check local locks.

Gitleaks scans fetched history with redaction.  Only the outcome (`clean`, `findings`, or `error`)
reaches the log.  Use `make audit-secrets` locally for investigation.  Ruff reports rule IDs,
counts, and blocking status across the package, tools, and examples.  The workflow's
`BLOCKING_RULES` list includes dynamic execution, unsafe deserialization, and disabled certificate
checks.  Review individual warnings locally with
`ruff check --isolated --select S modellang_core tools examples`.

Jobs upload named reports from the runner's temporary directory for 14 days, including on failure.
Python and npm reports keep package and advisory metadata or a generic error.  Raw scanner output,
matched text, and source excerpts are excluded from the source and dependency audit artifacts.

The enterprise job builds the order example and scans the saved image once with Trivy.  The JSON
report includes all packages.  Offline conversion produces the CycloneDX inventory and applies the
high and critical severity gate to that same report.  The job requires an OS component and compares
all Python package names and versions with the locked runtime installation.  A passing scan allows
the job to compare the container and Python results, including evidence.  Review the pinned Python
base, Trivy, and Gitleaks image digests before updating them.

| Audit | Artifact | Report |
| --- | --- | --- |
| Runtime | `runtime-audit` | `audit.json` |
| Quality | `quality-audit` | `quality-audit.json` |
| Editor | `editor-audit` | `editor-audit.json` |
| Source and history | `source-security` | `security.json` and `gitleaks.log` |
| Enterprise image | `container-audit` | `container-sbom.json` and `container-audit.json` |

### SBOM

The inventory job installs MODEL in non-editable mode from the lockfile and runs CycloneDX in an
isolated environment.  It validates the JSON before upload.  CD installs the built wheel in a fresh
environment and compares every installed name and version with the CycloneDX inventory, including
the selected MODEL version.  It excludes only the unpublished wheel from pip-audit and checks the
exact dependency versions without resolving them again.  An inventory mismatch, advisory, or audit
error stops delivery to TestPyPI, GitHub, and PyPI.  The delivery artifact contains the wheel,
source archive, `python-sbom.json`, and `SHA256SUMS`.  Stable builds also audit the editor lockfile,
reproduce the bundle, and compare the production dependencies in `editor-sbom.json` with the VSIX
notices.  Before generating stable checksums, CD verifies that the inventory identifies the release
version and SHA-256 digest of the packaged VSIX.  GitHub releases include both inventories, the
VSIX, the Node.js SDK archive, both Python distributions, and the checksum file.

## Disposable Installation Test

The manual workflow installs the locked project dependencies, builds the selected checkout, and
validates metadata with Twine.  Like the CI test matrix, it uses `uv run --no-sync python` to run
the distribution harness.  The checkout SDK uses the project interpreter.  Each wheel and source
installation runs in its own temporary environment outside the checkout.  The manual workflow covers
all six platform and interpreter combinations and has no publication permissions.

## Release Validation and Publication

Read the [PyPI publication guide] before merging CD changes.  Manual runs validate by default.
Pushes skip delivery when the GitHub release already exists.  CD verifies the checkout and runs
`make check` before building.  For stable releases it checks the annotated tag object and target
commit before the build and again before publication.  GitHub release creation through `release`
must succeed before the production upload through `pypi`.

CD runs `tools/test_dist.py` with `$GITHUB_WORKSPACE/.venv/bin/python`.  A development build runs
from a separate source directory without a virtual environment.  The reference SDK reads that
directory’s source using the workspace dependencies.  Only the reference process receives the source
path.  If either SDK exits unsuccessfully, the harness reports the artifact, process, exit status,
and standard error.

### Review and Permissions

The build job records the artifact name, validated version, and manifest digest.  Release, upload,
and verification jobs use these outputs even when retried in a later attempt of the same run.  Only
CD upload jobs may request an OIDC token.  All three publishers and the registry verification job
check the manifest digest and require exactly one wheel and one source archive matching the build
version.  They reproduce the manifest from the expected files for each delivery route and reject
missing, extra, or altered files.  Stable builds test the packaged Node.js SDK against the installed
wheel before attaching the seven files to the GitHub release.

The index jobs stage only the wheel and source archive in `packages/`.  They skip checkout.  The
PyPI job uses read access to check the annotated tag again immediately before upload, including on
retries.  The TestPyPI job needs no repository contents access.  Only the release creation job can
write repository contents.  PRs never use deployment environments.  Use the [alignment notes] when
reviewing workflow changes.

## How the Workflows Interact

PR Gates and CI run independently.  A merge to `develop` triggers TestPyPI delivery.  CD keeps the
major, minor, and patch numbers from `pyproject.toml` and appends a development serial based on the
workflow run and attempt.  It validates the build and checks both published digests.  After either
index upload, a job with no token permissions downloads the wheel, checks its bytes against the
build, and tests the installed CLI and SDK import.  A successful CI run does not authorize
publication.

For a pull request into develop or main, follow the arrows to see which CI checks must finish before
the artifact job can start.  Documentation and dependency boundary tests report separately.  Review
their status even when the artifact job succeeds.

```mermaid
flowchart TD
    P["Integration pull request"] --> G["PR Gates"]
    G --> R["Target guard and release records"]
    G --> A1["Python runtime audit"]
    G --> A2["Python quality audit"]
    G --> A3["Editor lockfile audit"]
    A1 --> S["Source checks on Python 3.13 and 3.14"]
    A2 --> S
    A3 --> S
    G --> A4["Source and history checks"] --> S
    G --> A5["Enterprise image audit"] --> S
    P --> M["Documentation"]
    P --> C["Continuous integration"]
    C --> A["Guardrails"]
    C --> T["Platform tests"]
    C --> D["Desktop tests"]
    C --> B["Dependency boundary tests"]
    A --> X["Build and test artifacts"]
    T --> X
    D --> X
```

## Required Checks and Local Validation

The [alignment notes] list the PR check names for branch protection reviews.  Use the
[required-check procedure] when renaming a job that blocks merges.

See the [guardrails profile] for individual checks and the [Python testing guide] for test
selection.  Run the following commands from a clean checkout with actionlint installed and a new,
empty output directory for the artifact tests.

```sh
make setup
make docs
make check
make workflows
make test-meta
uv build --out-dir build/check
uvx twine@6.2.0 check --strict build/check/*.whl build/check/*.tar.gz
uv run --no-sync python tools/test_dist.py build/check
```

Run the harness from the project root.  The path argument selects the archives.  The working
directory selects the reference source.  After `make setup`, `--no-sync` keeps the quality tools
available for subsequent checks.  Add `--check-types` to reproduce the Linux artifact job’s
installed-client type checks.

The tests create temporary Git repositories and virtual environments.  They never tag the working
repository or contact an upload endpoint.  To reproduce a failure, inspect the failing job and its
artifact first.  If an example fails, rerun its command and compare the verdict with the expected
result in the [example index].

[alignment notes]: .github/CI-CD-ALIGNMENT.md
[dependency coverage]: .github/CI-CD-ALIGNMENT.md#dependency-coverage
[Python setup action]: .github/actions/setup-python-project/action.yml
[workflow files]: .github/workflows/
[CD]: .github/workflows/cd.yml
[CI]: .github/workflows/ci.yml
[Installation]: .github/workflows/deployment-test.yml
[Documentation]: .github/workflows/docs.yml
[PR Gates]: .github/workflows/pr.yml
[SBOM]: .github/workflows/sbom.yml
[Security]: .github/workflows/security.yml
[changelog]: CHANGELOG.md
[configurable PR routing]: CONTRIBUTING.md#configurable-pr-routing
[roadmap]: ROADMAP.md
[Git dependency review]: docs/REPOSITORY_TOOLS.md#git-dependency-review
[branch coverage]: docs/coverage-summaries.md
[guardrails profile]: docs/guardrails.md
[hosted settings audit]: docs/hosted-audit.md
[PyPI publication guide]: docs/publishing.md
[example index]: examples/README.md
[required-check procedure]: https://github.com/Dagitali/engineering/blob/main/runbooks/update-required-checks.md
[Python testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
