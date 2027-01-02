<!--
CI-CD-ALIGNMENT.md
model/.github

Copyright © 2026 Dagitali LLC.  All rights reserved.

Delivery comparison, implemented changes, and remaining activation decisions.

Maintainer Notes
- Keep local changes distinct from live hosted settings and publication evidence.
- Preserve existing review controls and immutable releases.
-->

# CI/CD Alignment

MODEL follows [Popo] v0.25.1 for GitFlow review and delivery.  See the [workflow map] for triggers,
required checks, and local verification.

- [Workflow Changes](#workflow-changes)
- [Repository Settings](#repository-settings)
- [Publisher Setup](#publisher-setup)
- [Pending Decisions](#pending-decisions)
  - [Dependency Coverage](#dependency-coverage)
- [Validation and Integration](#validation-and-integration)

## Workflow Changes

| Area | Alignment | Preserved Difference |
| --- | --- | --- |
| [Python Setup] | Pin external actions, validate inputs, report versions, and check dependency compatibility after installation. | Select Python for uv, install the frozen runtime, and verify the locked quality group through `make setup`. Build-only jobs can skip installation. |
| [PR Gates] | Check branch routing, release records, and source changes. | Require same-repository release or hotfix branches into main. Check release candidates and roadmap milestones. |
| [Workflow Tests] | Parse workflow YAML with string-valued scalars and check triggers, job permissions, and publication order. | Use pytest and keep the parser in the quality group. |
| [CI] | Check both distributions with Twine on each supported interpreter and test installations outside the checkout. | Run pytest on three operating systems with Python 3.13 and 3.14. Test clean installs on each operating system. Check the typed SDK client against both package formats and exercise the desktop editor and Node.js clients. |
| [Disposable Installation] | Build and test the wheel and source distribution on demand. | Run all six platform and interpreter combinations without publishing. |
| [Security] | Keep audit tools separate and retain findings on failure. | Require runtime, quality, editor, source, and container checks for pull requests and merge groups. Review Popo by Git revision and audit its registry dependencies. |
| [Documentation] | Check Markdown headings for Title Case and sort reference footers. | Run `make docs` in the [documentation workflow] for every PR and merge group. Execute complete MODEL examples and match each contents label to its linked heading. Apply the same title rules to GitHub release categories, issue form labels, and embedded Markdown headings. Preserve release identifiers and the generated lesson name. |
| [SBOM] | Check installed dependencies before generating a CycloneDX inventory. | Inventory the locked Python runtime in the SBOM workflow. CI and stable delivery verify the editor inventory against the VSIX. Delivery also checks the Python inventory against the wheel installation. |
| [CD] | Verify wheel and source metadata, reuse the validated build on retries, skip duplicate automatic releases, recheck annotated tag identity, and verify the installed wheel from either index. | Change the static version only for temporary development builds. Verify published hashes against the original artifacts. |

## Repository Settings

The [PR Gates] workflow enforces routing into `main`.  Follow the [hosted settings audit] to review
branch protections and required checks in GitHub.  The workflow files cannot grant package ownership
or approve a merge.

When reviewing required checks for `main` and `develop`, compare these names with a recent PR and
merge queue run.  These are the checks defined in [PR Gates].  Keep any additional required checks
configured in GitHub.

| Check | Purpose |
| --- | --- |
| `Guard pull request target` | Enforce branch routing on PRs and validate routing rules in the merge queue. |
| `Validate release records` | Check the package version, changelog, release notes, and roadmap. |
| `Source checks (3.13)` | Require all five security jobs on PRs and merge groups, then run lint, conformance, coverage, guardrails, and type checks. |
| `Source checks (3.14)` | Apply the same audit gate and source checks on Python 3.14. |

MODEL enforces the same-repository release or hotfix rule for `main` even when `PR_TARGET_RULES`
is unset.  Use the variable only for additional restrictions.

- [Dependabot] targets `develop` for scheduled version updates to Actions, uv, pre-commit, and the
  npm editor client.  Security updates target the default branch.  Review changes against the
  lockfiles.
- [Release categories] and [ownership] follow Popo.
- The [issue forms] and [PR template] ask for reproduction steps, proof outcomes, and compatibility
  evidence.

## Publisher Setup

Both indexes must trust `Dagitali/model` and workflow `cd.yml` for project `modellang-core`.  Check
environment reviewers and publisher bindings against the [PyPI guide] before delivery.

| Environment | Destination | Workflow Permissions |
| --- | --- | --- |
| `testpypi` | TestPyPI development build | Request an OIDC token. |
| `release` | GitHub release | Write repository contents to create the release and attach artifacts. |
| `pypi` | PyPI stable release | Read the annotated tag again before upload and request an OIDC token. |

## Pending Decisions

### Dependency Coverage

MODEL tests the newest allowed runtime dependencies and the lowest direct dependencies on Linux with
Python 3.13 and 3.14.  The locked cross-platform matrix runs separately.

The lower-bound jobs resolve `requirements.txt` with two additional constraints in [CI].

- Z3 is pinned to the version in `uv.lock`.  It currently matches the declared minimum,
  `z3-solver>=5.5.0.0`.  If the lock advances, these jobs will test the locked version even when an
  older version still satisfies the minimum.
- The Python 3.14 constraint `rdflib>=7.1.4` has no effect because both interpreters already require
  `rdflib>=7.6.0,<8`.

Revisit the extra constraints when updating the dependency matrix.

## Validation and Integration

Run `make setup`, `make check`, and `make workflows` before review.  The [guardrails profile] runs
Popo from the locked quality group through the same Make target locally, in pre-commit, and in both
review workflows.  The [source policy] introduces strict typing in stages.  See the
[Python testing guide] for choosing regression cases across the supported interpreters.

[workflow map]: ../CI-CD-WORKFLOWS.md
[Documentation]: ../docs/guardrails.md
[guardrails profile]: ../docs/guardrails.md
[hosted settings audit]: ../docs/hosted-audit.md
[PyPI guide]: ../docs/publishing.md
[source policy]: ../docs/python-style.md
[Workflow Tests]: ../tests/meta/repository/test_m_workflows.py
[ownership]: CODEOWNERS
[issue forms]: ISSUE_TEMPLATE/
[PR template]: PULL_REQUEST_TEMPLATE.md
[Python Setup]: actions/setup-python-project/action.yml
[Dependabot]: dependabot.yml
[Python testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
[Popo]: https://github.com/Dagitali/popo/tree/main
[Release categories]: release.yml
[CD]: workflows/cd.yml
[CI]: workflows/ci.yml
[Disposable Installation]: workflows/deployment-test.yml
[documentation workflow]: workflows/docs.yml
[PR Gates]: workflows/pr.yml
[SBOM]: workflows/sbom.yml
[Security]: workflows/security.yml
