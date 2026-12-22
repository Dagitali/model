<!--
CI-CD-WORKFLOWS.md
MODEL

Copyright © 2026 Dagitali LLC.  All rights reserved.

Workflow roles, triggers, validation layers, and publication boundaries.

Maintainer Notes
- Keep claims grounded in repository sources and preserve consumer-owned policy.
- Link to detailed guidance rather than maintaining competing copies.
-->

# CI/CD Workflow Map

The [workflow files](.github/workflows/) define how MODEL tests and publishes changes.  Check branch
rules, environment reviewers and publisher settings separately in GitHub and on each index.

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
| [PR Gates](.github/workflows/pr.yml) | GitFlow pushes, integration PRs and merge groups | Check routing, release records, source quality and coverage. |
| [CI](.github/workflows/ci.yml) | Integration PRs and merge groups, pushes to `develop`, `main`, release and hotfix branches, version tags or manual dispatch | Test dependencies, platforms, clients and distributions. |
| [Security](.github/workflows/security.yml) | Monday at 07:23 UTC or manual dispatch | Audit runtime and quality dependencies. |
| [SBOM](.github/workflows/sbom.yml) | Pushes and PRs targeting `main` or `develop`, or manual dispatch | Generate a validated dependency inventory. |
| [Installation](.github/workflows/deployment-test.yml) | Manual dispatch | Test clean installations across platforms. |
| [CD](.github/workflows/cd.yml) | Push to `develop`, `main` or a release tag, or dispatch on `main` | Validate releases and publish eligible builds. |

## PR Gates and CI

### PR Gates

Feature work starts from `develop` and returns through a PR.  `Guard pull request target` requires a
same-repository release or hotfix head for `main`.  The optional `PR_TARGET_RULES` variable can
tighten exact-target rules using a full-match `head_pattern` and optional Boolean `same_repository`.
The queue inherits routing from PRs.  The guard uses no checkout.  Updating this workflow does not
change GitHub branch protection.

`Validate release records` checks the [changelog](CHANGELOG.md), dated version records and
[roadmap](ROADMAP.md).  The current RC is allowed in the changelog.  Release and hotfix branch
versions must match a stable package version.  A new release needs a dated heading and
`docs/releases/vX.Y.Z.md` with a matching MODEL heading.

Source checks run Ruff, SDK conformance and branch coverage on Python 3.13 and 3.14.  The default
Python version also runs repository guardrails and type checks.

### CI

CI runs Popo guardrails, Ruff, actionlint, repository meta-tests and strict typing for the SDK and
selected tools.  The locked matrix covers Python 3.10, 3.13 and 3.14 on Linux, macOS and Windows.

A separate Linux matrix tests the newest allowed dependencies and the lowest direct dependencies on
each interpreter.  Each job reports the installed versions and runs the suite in a fresh
environment.  See [dependency coverage](.github/CI-CD-ALIGNMENT.md#dependency-coverage) for the
lower-bound constraints on Z3 and RDFLib.

CI tests wheel and source installations on Linux with every supported Python version and on macOS
and Windows with Python 3.13.  Each job checks both distributions with Twine before installation.
The Linux artifact job also tests typed clients against both formats.  CI exercises the desktop VS
Code extension and Node.js clients, then uploads the Python packages, SDK, VSIX and roadmap.

## Security and Inventory

### Security Checks

The scheduled and manual audits use pip-audit separately for locked runtime and quality packages.
Review Popo by its pinned Git revision.  Each job retains its JSON report when advisories fail the
check.

### SBOM

The inventory job installs MODEL in non-editable mode from the lockfile and runs CycloneDX in an
isolated environment.  It validates the JSON before upload.  CD generates a separate inventory from
the built wheel.

## Disposable Installation Test

Run the manual workflow to validate metadata with Twine and test both distribution formats outside
the checkout on all nine platform and interpreter combinations.  This workflow has no publication
permissions.

## Release Validation and Publication

Review the [publication rules](docs/publishing.md) before merging delivery changes.  Manual runs
validate by default.  Pushes skip delivery when the GitHub release already exists.  CD verifies the
checkout and runs `make check` before building.  For stable releases it checks the annotated tag
object and target commit before the build and again before publication.  GitHub release creation
through `release` must succeed before the production upload through `pypi`.

### Review and Permissions

The build job records the artifact name, validated version and manifest digest.  Release, upload and
verification jobs use these outputs even when retried in a later attempt of the same run.  Only CD
upload jobs may request an OIDC token.  Each verifies the manifest digest and file hashes, then
stages only the expected wheel and source archive.  Upload jobs do not check out repository code.
Only the release creation job can write repository contents.  PRs never use deployment environments.
Use the [alignment notes](.github/CI-CD-ALIGNMENT.md) when reviewing workflow changes.

## How the Workflows Interact

PR Gates and CI run independently.  A merge to `develop` triggers TestPyPI delivery.  CD validates
its own build and compares both published digests with that build.  After a TestPyPI upload, a job
with no token permissions downloads the development wheel, checks its bytes and tests the installed
CLI.  A successful CI run does not authorize publication.

## Required Checks and Local Validation

Run from a clean checkout with actionlint installed.  See the
[guardrails profile](docs/guardrails.md) for individual checks.  Use a new, empty output directory
for the artifact tests.

```sh
make setup
make check
make workflows
make test-meta
uv build --out-dir build/check
uv run python tools/test_dist.py build/check
```

The tests create temporary Git repositories and virtual environments.  They never tag the working
repository or contact an upload endpoint.  To reproduce a failure, inspect the failing job and its
artifact first.
