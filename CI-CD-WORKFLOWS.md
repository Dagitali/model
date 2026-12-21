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

The [workflow files](.github/workflows/) define how MODEL tests and publishes changes.  Check
branch rules, environment reviewers and publisher settings separately in GitHub and on each index.

- [Workflow Overview](#workflow-overview)
- [Review and Permissions](#review-and-permissions)
- [Required Checks and Local Validation](#required-checks-and-local-validation)

## Workflow Overview

| Workflow | Trigger | Evidence and Side Effects |
|---|---|---|
| [PR Gates](.github/workflows/pr.yml) | GitFlow pushes, PRs and merge groups for `develop` or `main` | Read-only routing checks on PRs, dated records, guardrails, Ruff, SDK conformance and branch coverage on Python 3.13 and 3.14. |
| [CI](.github/workflows/ci.yml) | Integration PRs and merge groups, integration and release branch pushes, version tags or manual run | Popo guardrails, Ruff, repository meta-tests, strict typing for the SDK and selected tools, installed-client type checks, actionlint, nine OS and Python combinations, real desktop VS Code test, Node.js tests, wheel and source installs on all three operating systems with Python 3.13, SDK, VSIX and roadmap artifact. |
| [Disposable Installation Test](.github/workflows/deployment-test.yml) | Manual | Fresh installations of both distribution formats on Linux, Windows and macOS with Python 3.10, 3.13 and 3.14. |
| [Security](.github/workflows/security.yml) | Monday at 07:23 UTC or manual | Audit runtime and quality dependencies separately with pip-audit. Review the pinned Popo Git revision separately. Keep the JSON report even when advisories fail the step. |
| [SBOM](.github/workflows/sbom.yml) | Integration PRs, integration branch pushes or manual | Validated CycloneDX JSON inventory of the installed Python environment. |
| [CD](.github/workflows/cd.yml) | Push to `develop`, `main` or a release tag, or dispatch on `main` | Build, test and upload eligible distributions through separate GitHub environments. Review [publication rules](docs/publishing.md) first. |

## Review and Permissions

Feature work starts from `develop` and returns through a PR.  `Guard pull request target` requires a
same-repository release or hotfix head for `main`.  The optional `PR_TARGET_RULES` variable can
tighten exact-target rules using a full-match `head_pattern` and optional Boolean `same_repository`.
The queue inherits routing from PRs.  The guard uses no checkout.  Updating this workflow does not
change GitHub branch protection.

`Validate release records` checks the [changelog](CHANGELOG.md), dated version records and
[roadmap](ROADMAP.md).  The current RC is allowed in the changelog.  Release and hotfix branch
versions must match a stable package version.  A new release needs a dated heading and
`docs/releases/vX.Y.Z.md` with a matching MODEL heading.

Only CD upload jobs may request an OIDC token.  Each downloads artifacts from the current run,
verifies the manifest digest and file hashes, then stages only the expected wheel and source
archive.  Upload jobs do not check out repository code.  Only the release creation job can write
repository contents.  PRs never use deployment environments.  Use the
[alignment notes](.github/CI-CD-ALIGNMENT.md) when reviewing workflow changes.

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
artifact first.  A merge to `develop` is a deployment trigger.
