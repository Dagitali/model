# CI and delivery runbooks

- [A repository check fails](#a-repository-check-fails)
- [A publication fails](#a-publication-fails)

## A repository check fails

Identify the failing job and exact revision.  Reproduce with `make setup` and the corresponding
[target](../REPOSITORY_TOOLS.md).  For a parity failure compare the Make recipe, hook ID and CI job
and step IDs.  For a Python-policy failure compare the matrix, interpreter file and tool targets.
Rerun the focused check, then `make check`.

## A publication fails

Record the run ID, commit, tag, destination, artifact names and checksums.  Check the
[publishing route](../publishing.md) and whether the destination already has that version.  Stop if
artifacts or digests disagree.  Preserve evidence without credentials and escalate to a maintainer
before retrying.  Never move a release tag or replace a published artifact to repair an inconsistent
release.  Prepare a reviewed corrective version when necessary.
