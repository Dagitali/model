<!--
README.md
model/docs/runbooks

Copyright © 2026 Dagitali LLC.  All rights reserved.

Troubleshooting procedures for CI and delivery failures.

Maintainer Notes
- Verify recovery steps against workflow gates before retrying a publication.
- Exclude credentials and confidential incident details from shared evidence.
-->

# CI and Delivery Runbooks

- [A Repository Check Fails](#a-repository-check-fails)
- [A Required Check Is Missing](#a-required-check-is-missing)
- [A Publication Fails](#a-publication-fails)

## A Repository Check Fails

Identify the failing job and exact revision.  Reproduce with `make setup` and the corresponding
[target].  For a parity failure compare the Make recipe, hook ID and CI job and step IDs.  For a
Python-policy failure compare the matrix, interpreter file and tool targets.  Rerun the focused
check, then `make check`.

## A Required Check Is Missing

Compare the event, base branch and commit with the [workflow map].  For a queued change, look for
the merge group run as well as the pull request run.  If the job ran under a different name, compare
its reported name with the required check in the [hosted settings audit].  Follow the
[required-check procedure] before changing any branch rule.

## A Publication Fails

Record the run ID, commit, tag, destination, artifact names and checksums.  Check the
[publishing route] and whether the destination already has that version.  Stop if artifacts or
digests disagree.  Preserve evidence without credentials and escalate to a maintainer before
retrying.  Never move a release tag or replace a published artifact to repair an inconsistent
release.  Prepare a reviewed corrective version when necessary.

Use the [retry instructions] to distinguish a failed upload from a failed verification step.  Check
the [release records] for the version and revision under review.

[workflow map]: ../../CI-CD-WORKFLOWS.md#required-checks-and-local-validation
[target]: ../REPOSITORY_TOOLS.md
[hosted settings audit]: ../hosted-audit.md
[publishing route]: ../publishing.md
[retry instructions]: ../publishing.md#retrying-a-delivery-job
[release records]: ../releases/README.md
[required-check procedure]: https://github.com/Dagitali/engineering/blob/main/runbooks/update-required-checks.md
