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

Repository files describe intended behavior.  Verify these settings separately in GitHub before
changing required checks or publishing a release.

- [Configuration](#configuration)
- [Evidence and Access](#evidence-and-access)

## Configuration

1. Compare required check names on `develop` and `main` with current workflow results,
   including merge queue runs where enabled.
2. Review bypass rules and reviewers for `release`, `testpypi` and `pypi`.  Check that both
   production environments allow `main` and stable version tags.
3. Compare repository, workflow and environment names with both registry publishers.

## Evidence and Access

Record the date, commit and any discrepancies without credentials or private tokens.  If a setting
is hidden or access is unavailable, record it as unverified.  Ask a maintainer with access to
confirm it before relying on it.

See the [workflow guide] and [publishing routes].  This checklist does not establish that any hosted
setting has been inspected.

[workflow guide]: ../CI-CD-WORKFLOWS.md
[publishing routes]: publishing.md
