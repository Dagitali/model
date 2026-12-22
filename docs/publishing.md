<!--
publishing.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Trusted publisher configuration and delivery routes for modellang-core.

Maintainer Notes
- Check publisher names against the workflow filename and environment names.
- Keep test and production environments separate and omit credentials.
-->

# Trusted Publishing for `modellang-core`

The distribution is `modellang-core`, the Python namespace is `modellang_core` and the executable is
`model`.  Register a separate publisher on each service.  Both must identify the workflow that
requests the token.

- [Prepare the Accounts](#prepare-the-accounts)
- [Configure GitHub](#configure-github)
- [TestPyPI](#testpypi)
  - [TestPyPI Development Verification](#testpypi-development-verification)
- [Production](#production)
- [Verification and Recovery](#verification-and-recovery)
- [Evidence and Recovery](#evidence-and-recovery)
  - [Retrying a Delivery Job](#retrying-a-delivery-job)

## Prepare the Accounts

| Field | [TestPyPI](https://test.pypi.org/manage/account/publishing/) | [PyPI](https://pypi.org/manage/account/publishing/) |
|---|---|---|
| Project | `modellang-core` | `modellang-core` |
| Owner | `Dagitali` | `Dagitali` |
| Repository | `model` | `model` |
| Workflow filename | `cd.yml` | `cd.yml` |
| Environment | `testpypi` | `pypi` |

Use the exact filename without the directory.  If a pending publisher names `pr.yml` or
`publish.yml`, replace it with `cd.yml`.  For an existing project, use its publishing settings.  A
GitHub environment does not register the project with either Python index.  Do not store registry
passwords or long-lived tokens in GitHub.  See the
[PyPA guide](https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/).

## Configure GitHub

Compare the environment names and permitted branches or tags against the
[delivery workflow](../.github/workflows/cd.yml).  Review the [hosted settings](hosted-audit.md) and
publisher registrations before the first upload.  Approval for the `release` environment controls
GitHub release creation.  The `testpypi` and `pypi` environments control registry uploads.

## TestPyPI

A push to `develop` starts a development build automatically once the workflow is on that branch.
Configure the TestPyPI publisher before merging.  The `testpypi` environment permits `develop` and
`main`.  Automatic development delivery uses only `develop`.  A release candidate uses its base
version.  After a stable release the patch component advances.  The development serial combines the
GitHub run ID and a four-digit attempt number.  The build adjusts the Python package, CLI and server
version only in a disposable checkout.  It never commits these edits or creates a release tag.

### TestPyPI Development Verification

After both registry digests match the build, CD downloads the exact development wheel from TestPyPI
without dependencies.  To allow for index delays, CD tries up to five times with a fresh directory
and a 45-second timeout for each attempt.  A successful download must contain exactly one wheel with
the expected filename and the same bytes as the verified build.

CD installs that wheel in a fresh environment.  Only PyPI supplies dependencies.  The job checks
dependency compatibility and the installed package version.  It runs `--version` and `--help`
through both `model` and `python -m modellang_core`, allowing 30 seconds per command.  It then runs
`model self-test --json`.

The workflow summary links the source commit and TestPyPI package and lists the development version.
If verification failed and installation was skipped, inspect the artifact download, manifest,
registry digests and Python setup before retrying.  A failed check does not undo an upload.

## Production

Configure the `release` and `pypi` environments to permit `main` and tags matching `v*.*.*`.
Reviewers can approve GitHub release creation separately from the PyPI upload.  Only `pypi` needs a
production index publisher.  CD additionally checks strict stable syntax, an annotated tag pointing
to the event commit, reachability from `main`, project metadata, roadmap and dated release records.
A main push with no eligible tag skips delivery.  Push the approved main commit before its annotated
tag.  Do not create or move tags solely to test CD.

If both pushes select the same tag, the later run skips delivery when the GitHub release already
exists.  Check the original run for any failed upload.  An unexpected lookup error stops delivery.
Manual validation remains available for existing releases.

CD records the annotated tag object during selection.  It checks the tag object and target commit
again before building and before creating the GitHub release.  After any environment approval, the
PyPI job checks the tag object again on every upload attempt.  A deleted tag, a replacement
annotation on the same commit or a failed lookup stops the upload.  Inspect the existing GitHub
release before retrying.

For a commit behind the tip of `main`, CD passes `--latest=false` to keep
the historical release from replacing the latest release.

A stable tag or tagged main push can create a GitHub release and upload to PyPI.  Manual dispatch on
`main` requires the annotated tag at HEAD.  Only pushes discover tags automatically.  A manual run
without a tag stops before the build.  Leave `publish` unchecked for validation only.  Enabling it
requests both GitHub and PyPI publication.  This workflow never changes repository visibility.
Coordinate project licensing, visibility and publisher registration separately before a stable
release.

## Verification and Recovery

The isolated builds verify metadata, install both formats and create a CycloneDX inventory and
SHA-256 manifest.  After upload, CD compares both registry digests with the build.  If matching
files already exist, stop and inspect the prior run.  Never overwrite a release, reuse a public
version with different bytes, or move a tag.  A production failure after GitHub release creation
requires reconciliation before another upload.  For a failed development build, rerun all jobs for a
fresh attempt version.  Keep test and production environments separate.

## Evidence and Recovery

Record the triggering SHA, tag when applicable, workflow run and attempt, destination, artifact
filenames and SHA-256 digests.  Compare the downloaded artifacts against the build manifest and
confirm the intended project version before promotion.  For an interrupted publication, follow the
[delivery runbook](runbooks/README.md) and check the destination before retrying.  Retain the
[release notes](releases/README.md) and validation results with the review.

### Retrying a Delivery Job

Check the destination and the original run before retrying.  If only verification failed, rerun that
job.  It uses the original build's artifact name, version and manifest digest.  If an upload failed,
confirm that no files were published before retrying the upload against the same build.  Stop and
reconcile partial uploads or missing artifacts.

A new development build uses its own attempt number.  Retrying a downstream job alone keeps the
version and artifacts from the successful build.
