<!--
README.md
model/docs/runbooks

Copyright © 2026 Dagitali LLC.  All rights reserved.

Troubleshooting procedures for CI and delivery failures.

Maintainer Notes
- Verify recovery steps against workflow gates before retrying a publication.
-->

# CI and Delivery Runbooks

- [A Repository Check Fails](#a-repository-check-fails)
- [A Publication Fails](#a-publication-fails)

## A Repository Check Fails

Identify the failing job and exact revision.  Reproduce with `make setup` and the corresponding
[target].  For a parity failure compare the Make recipe, hook ID and CI job and step IDs.  For a
Python-policy failure compare the matrix, interpreter file and tool targets.  Rerun the focused
check, then `make check`.

## A Publication Fails

Record the run ID, commit, tag, destination, artifact names and checksums.  Check the
[publishing route] and whether the destination already has that version.  Stop if artifacts or
digests disagree.  Preserve evidence without credentials and escalate to a maintainer before
retrying.  Never move a release tag or replace a published artifact to repair an inconsistent
release.  Prepare a reviewed corrective version when necessary.

[target]: ../REPOSITORY_TOOLS.md
[publishing route]: ../publishing.md
