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

Use this checklist to compare MODEL’s intended settings with GitHub, TestPyPI, and PyPI before
changing visibility, changing required checks, or publishing a release.  The [hosted audit settings]
describe expected protections.  Run the live audit separately from `make guardrails` and
`make check`.

- [Configuration](#configuration)
- [Public Repository Checklist](#public-repository-checklist)
- [Evidence and Access](#evidence-and-access)
- [Approved Exceptions](#approved-exceptions)

## Configuration

From a trusted checkout, run `make setup` and authenticate the GitHub CLI with read access to
the repository settings.  Use either command to inspect the configured repository.  The second
command assumes the quality environment is active.

```sh
make audit-github-settings
popo audit-github-settings --root . --format json
```

Popo checks the default branch’s CODEOWNERS file, private vulnerability reporting, secret scanning,
push protection, and the required checks on both integration branches.  It only reads settings.  A
nonzero result requires review.  Separate missing controls from evidence that the current account
cannot access.  Review the remaining settings manually.

## Public Repository Checklist

- Review the [public history checklist] before changing visibility.  Verify the default branch
  contains the intended README, license, security policy, issue forms, and ownership file.
- Require pull requests and passing checks on `main` and `develop`.  Require conversation resolution,
  block force pushes and deletion, and review bypass permissions.  Protect `v*.*.*` tags against
  replacement and deletion.  Verify an authorized maintainer can still create a release tag.
- In [Actions settings], choose read-only default workflow permissions and disable approval of pull
  requests by Actions.  Review fork workflow approvals and keep write tokens and secrets out of fork
  jobs.  Check workflow changes before approving a run.
- Enable Dependabot alerts and security updates.  Confirm that the [security policy] is visible and
  the private reporting form is available to contributors.  Review secret scanning and push
  protection again after visibility changes.
- Repeat the live audit after changing visibility or the default branch.  Record outstanding
  controls and recheck the following delivery requirements.

1. Compare the [PR check names] with the checks GitHub requires on `develop` and `main`.  Review
   effective branch rules and any legacy protection settings.  Check the exact names on a recent PR
   and a merge queue run where enabled.  Preserve additional required checks.
2. Review bypass rules and reviewers for the [publisher environments].  Compare allowed branches and
   tags with the [delivery routes].  The `testpypi` environment must allow development builds from
   `develop`.  Both production environments (`release` and `pypi`) need to allow `main` and stable
   version tags.  Allowing only `main` would block a production tag push.
3. Check the `modellang-core` publisher registration on each index against the [account settings].
   Verify the owner, repository, workflow filename, and environment separately for TestPyPI and
   PyPI.

## Evidence and Access

Record the UTC observation time, commit, setting, expected value, observed value, and a reference to
the evidence.  A link to a settings page can change over time, so include what you observed.  Omit
credentials, private tokens, and unredacted logs.

Use Popo’s status names to distinguish the results of a manual review.

| Status | When to use it |
| --- | --- |
| `verified` | The observed value matches the expectation.  Check the workflow run separately for execution results. |
| `missing` | The available evidence confirms a required setting is absent or differs from the expectation. |
| `inaccessible` | Permissions, an omitted field, or an ambiguous response leave the setting unverified. |
| `excepted` | A confirmed difference has a current approval covering that exact scope. |

For example, a check can appear in a PR run even if you cannot read the branch rules.  In that case,
record the run result and mark the requirement as `inaccessible`.  Ask a maintainer with access to
confirm it before relying on it.

See the [workflow guide] and [publishing routes] for the intended behavior.  This checklist records
no live observations.

## Approved Exceptions

For a confirmed difference, record the affected rule, scope, owner, reason, approver, approval
reference, and expiry date alongside the observed setting.  Verify that the approval is still
current and applies to that rule.  An exception cannot resolve missing access.

Flag differences without supporting evidence for review.  For a missing or renamed check, follow the
[required-check runbook].

[publisher environments]: ../.github/CI-CD-ALIGNMENT.md#publisher-setup
[PR check names]: ../.github/CI-CD-ALIGNMENT.md#repository-settings
[workflow guide]: ../CI-CD-WORKFLOWS.md
[security policy]: ../SECURITY.md
[hosted audit settings]: CONFIGURATION.md#hosted-audit-settings
[Actions settings]: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository
[publishing routes]: publishing.md
[delivery routes]: publishing.md#delivery-alignment
[account settings]: publishing.md#prepare-the-accounts
[public history checklist]: repository-safety.md#public-history-checklist
[required-check runbook]: runbooks/README.md#a-required-check-is-missing
