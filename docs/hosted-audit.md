<!--
hosted-audit.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Review procedure for hosted checks, environments, and publishers.

Responsibilities
- Identify which settings require direct review in GitHub and the package indexes.

Maintainer Notes
- Keep observed settings separate from repository defaults.
-->

# Hosted Settings Audit

Repository files describe intended behavior.  Verify the [hosted audit settings] in GitHub before
changing required checks or publishing a release.

- [Configuration](#configuration)
- [Evidence and Access](#evidence-and-access)
- [Approved Exceptions](#approved-exceptions)

## Configuration

1. Compare required check names on `develop` and `main` with current workflow results,
   including merge queue runs where enabled.
2. Review bypass rules and reviewers for `release`, `testpypi` and `pypi`.  Check that both
   production environments allow `main` and stable version tags.
3. Compare each registry publisher with the [account settings] for `modellang-core`.  Check the
   owner, repository, workflow filename and environment on each index.
4. Compare the allowed branches and tags with the [delivery routes].  For example, granting access
   to `main` alone would block an eligible production tag push.

## Evidence and Access

Record the date, commit and any discrepancies without credentials or private tokens.  If a setting
is hidden or access is unavailable, record it as unverified.  Ask a maintainer with access to
confirm it before relying on it.

See the [workflow guide] and [publishing routes].  This checklist does not establish that any hosted
setting has been inspected.

## Approved Exceptions

If a reviewer approved an exception, record the affected rule, scope and approval reference
alongside the observed setting.  Flag differences without supporting evidence for review.  For a
missing or renamed check, follow the [required-check runbook].

[workflow guide]: ../CI-CD-WORKFLOWS.md
[hosted audit settings]: CONFIGURATION.md#hosted-audit-settings
[publishing routes]: publishing.md
[delivery routes]: publishing.md#delivery-alignment
[account settings]: publishing.md#prepare-the-accounts
[required-check runbook]: runbooks/README.md#a-required-check-is-missing
