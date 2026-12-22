<!--
hosted-audit.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Hosted checks, publisher settings, and limits of the available evidence.

Responsibilities
- Identify which settings require direct review in GitHub and the package indexes.

Maintainer Notes
- Keep observed settings separate from repository defaults.
- Distinguish confirmed differences from settings the reviewer could not inspect.
-->

# Hosted Settings Audit

Use this checklist to compare MODEL’s intended settings with GitHub, TestPyPI and PyPI before
changing required checks or publishing a release.  MODEL has no [hosted audit settings] for Popo’s
optional `audit-github-settings` command.  Neither `make guardrails` nor `make check` performs this
live review.

- [Configuration](#configuration)
- [Evidence and Access](#evidence-and-access)
- [Approved Exceptions](#approved-exceptions)

## Configuration

1. Compare the [PR check names] with the checks GitHub requires on `develop` and `main`.  Review
   effective branch rules and any legacy protection settings.  Check the exact names on a recent PR
   and a merge queue run where enabled.  Preserve additional required checks.
2. Review bypass rules and reviewers for the [publisher environments].  Compare allowed branches and
   tags with the [delivery routes].  The `testpypi` environment must allow development builds from
   `develop`.  Both production environments (`release` and `pypi`) need to allow `main` and stable
   version tags.  Allowing only `main` would block a production tag push.
3. Check the `modellang-core` publisher registration on each index against the [account settings].
   Verify the owner, repository, workflow filename and environment separately for TestPyPI and PyPI.

## Evidence and Access

Record the UTC observation time, commit, setting, expected value, observed value and a reference to
the evidence.  A link to a settings page can change over time, so include what you observed.  Omit
credentials, private tokens and unredacted logs.

Use Popo’s status names to distinguish the results of a manual review.

| Status | When to use it |
| --- | --- |
| `verified` | The observed value matches the expectation.  Check the workflow run separately for execution results. |
| `missing` | The available evidence confirms a required setting is absent or differs from the expectation. |
| `inaccessible` | Permissions, an omitted field or an ambiguous response leave the setting unverified. |
| `excepted` | A confirmed difference has a current approval covering that exact scope. |

For example, a check can appear in a PR run even if you cannot read the branch rules.  In that case,
record the run result and mark the requirement as `inaccessible`.  Ask a maintainer with access to
confirm it before relying on it.

See the [workflow guide] and [publishing routes] for the intended behavior.  This checklist records
no live observations.

## Approved Exceptions

For a confirmed difference, record the affected rule, scope, owner, reason, approver, approval
reference and expiry date alongside the observed setting.  Verify that the approval is still current
and applies to that rule.  An exception cannot resolve missing access.

Flag differences without supporting evidence for review.  For a missing or renamed check, follow the
[required-check runbook].

[publisher environments]: ../.github/CI-CD-ALIGNMENT.md#publisher-setup
[PR check names]: ../.github/CI-CD-ALIGNMENT.md#repository-settings
[workflow guide]: ../CI-CD-WORKFLOWS.md
[hosted audit settings]: CONFIGURATION.md#hosted-audit-settings
[publishing routes]: publishing.md
[delivery routes]: publishing.md#delivery-alignment
[account settings]: publishing.md#prepare-the-accounts
[required-check runbook]: runbooks/README.md#a-required-check-is-missing
