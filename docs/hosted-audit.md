<!--
hosted-audit.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Review procedure for hosted checks, environments, and publishers.

Maintainer Notes
- Keep observed settings separate from repository defaults.
-->

# Hosted Settings Audit

Repository files describe intended behavior.  Verify these settings separately in GitHub before
changing required checks or publishing a release.

1. Compare required check names on develop and main with current workflow results,
   including merge queue runs where enabled.
2. Review bypass rules and reviewers for `release`, `testpypi` and `pypi`.  Check that both
   production environments allow `main` and stable version tags.
3. Compare repository, workflow and environment names with both registry publishers.
4. Record the date, commit and any discrepancies without credentials or private tokens.

See the [workflow guide](../CI-CD-WORKFLOWS.md) and [publishing routes](publishing.md).  This
checklist does not establish that any hosted setting has been inspected.
