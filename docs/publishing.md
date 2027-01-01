<!--
publishing.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Account setup, artifact validation, and PyPI publication for modellang-core.

Maintainer Notes
- Keep account setup separate from repository changes and actual uploads.
- Check publisher names against the workflow filename and environment names.
- Keep test and production environments separate and omit credentials.
-->

# PyPI Publication

The [delivery workflow] uses Trusted Publishing to upload development builds to TestPyPI and stable
releases to PyPI.  The distribution is `modellang-core`, the Python namespace is `modellang_core`,
and the executable is `model`.  See [Delivery Alignment](#delivery-alignment) to identify which
event can publish each build.

- [Prepare the Accounts](#prepare-the-accounts)
- [Configure GitHub](#configure-github)
- [Delivery Alignment](#delivery-alignment)
- [Prepare Release Manifests](#prepare-release-manifests)
- [Publish Development Builds](#publish-development-builds)
  - [Rehearse on TestPyPI](#rehearse-on-testpypi)
- [Publish Production Builds](#publish-production-builds)
  - [Publish to PyPI](#publish-to-pypi)
  - [Manual Validation](#manual-validation)
- [Verification and Recovery](#verification-and-recovery)
  - [Published Wheel Verification](#published-wheel-verification)
  - [Verify Installation](#verify-installation)
- [Recover From Failures](#recover-from-failures)
  - [Evidence and Recovery](#evidence-and-recovery)
  - [Retrying a Delivery Job](#retrying-a-delivery-job)

## Prepare the Accounts

[TestPyPI] and [PyPI] use separate accounts.  Before the first upload, confirm that you control
`modellang-core` on each index or that the name is available.  See the [name guidance] if PyPI
rejects the name.

Register a trusted publisher on each index.  Both registrations must identify the workflow that
requests the token.

| Field | [TestPyPI publishing] | [PyPI publishing] |
| --- | --- | --- |
| Project | `modellang-core` | `modellang-core` |
| Owner | `Dagitali` | `Dagitali` |
| Repository | `model` | `model` |
| Workflow filename | `cd.yml` | `cd.yml` |
| Environment | `testpypi` | `pypi` |

Use the exact filename without the directory.  If a pending publisher names `pr.yml` or
`publish.yml`, replace it with `cd.yml`.  Follow the [pending publisher guide] for a new project or
the [Trusted Publishing guide] for an existing project.

A GitHub environment does not register the project with either Python index.  Do not store registry
passwords or long-lived tokens in GitHub.  See the [PyPA guide].

## Configure GitHub

Compare the [publisher setup] with the actual [hosted settings] and registry registrations.
Preserve existing reviewer requirements.  When approval is required, the corresponding job waits for
a reviewer.

| Environment | Intended refs | Operation |
| --- | --- | --- |
| `testpypi` | `develop` and `main` | Upload a development build to TestPyPI on a `develop` push only |
| `release` | `main` and `v*.*.*` tags | Create the GitHub release and attach its artifacts |
| `pypi` | `main` and `v*.*.*` tags | Upload the validated packages to PyPI after GitHub release creation |

## Delivery Alignment

The [release selector] implements the [release policy].  Only the two index upload jobs can request
an OIDC token.  See [review and permissions] for the checks each job performs on the build
artifacts.

| Event | Result |
| --- | --- |
| Push to `develop` | Build a development version and publish to TestPyPI |
| Push to `main` | Publish with one eligible tag. Skip with none and reject multiple matches. |
| Push of an annotated stable tag | Validate against `main` and the release records, then publish if eligible |
| Manual dispatch on `main` | Validate the specified stable tag. Publication requires explicit opt-in. |

Follow a successful delivery from the selected event to the index.  The stable route requires an
eligible annotated tag and matching release records.  A validation-only dispatch stops after the
build.  PR jobs have no publication step.

```mermaid
flowchart TD
    D["Push to develop"] --> P["Select development version"]
    S["Stable tag or manual validation"] --> R["Validate tag and release records"]
    P --> B["Build and test wheel and source archive"]
    R --> B
    B --> A["Verify Python inventory and audit installed dependencies"]
    A -->|Development| T["Upload through testpypi"]
    A -->|Stable| E["Audit editor lockfile and verify VSIX inventory"]
    E -->|Validation only| N["Stop before publication"]
    E -->|Publish| G["Attach four packages, both inventories, and checksums to GitHub release"]
    G --> Y["Upload through pypi"]
    T --> V["Compare both published hashes with the build"]
    Y --> V
    V --> W["Compare wheel bytes, install and test the CLI and SDK import"]
```

## Prepare Release Manifests

From the repository root, activate the development environment and set the target once.  In a POSIX
shell, enter a stable version or candidate when prompted.  The leading `v` is optional.

```sh
read -r target
python -B tools/release_policy.py prepare --release-version "$target"
```

Review the diff before running the following command in the same shell.

```sh
python -B tools/release_policy.py prepare --release-version "$target" --write
```

Preparation sets `project.version` in `pyproject.toml`, refreshes `uv.lock` with `uv lock` in a
temporary directory, and synchronizes `sdk/node/package.json` and `editors/vscode/package.json`.  A
dependency change stops preparation before any file is written.  Omit `--release-version` to use the
existing project version.  Repeat the preview to confirm that no changes remain.

| Build | Python and uv | Node.js and VS Code | CLI and Server |
| --- | --- | --- | --- |
| Stable | `0.2.0` | `0.2.0` | `0.2.0` |
| Candidate | `0.2.0rc2` | `0.2.0-rc.2` | `0.2.0-rc.2` |
| Development | `0.2.0.dev1230002` | `0.2.0-dev.1230002` | `0.2.0.dev1230002` |

These examples illustrate spelling only.  Author the dated note, then follow the [release checklist]
to preview and synchronize the indexes.  Run `make records` to check them.  Preparation does not
commit, tag, or publish anything.

## Publish Development Builds

Configure the TestPyPI publisher before merging into `develop`.  A manual CD run cannot publish to
TestPyPI.  To test a checkout without publishing, use the [disposable installation test].

A push to `develop` starts development delivery.  CD uses the major, minor, and patch numbers from
`pyproject.toml` and replaces any release candidate suffix with `.dev` followed by the GitHub run ID
and a four-digit attempt number.  For example, run `123`, attempt `2` produces `0.1.0.dev1230002`
for both `0.1.0` and `0.1.0rc2`.

CD copies the verified Git index into a fresh runner directory.  It runs
`python tools/release_policy.py prepare --development --write` in that copy and builds, tests, and
packages the development artifacts there.  Preparation reads `GITHUB_RUN_ID` and
`GITHUB_RUN_ATTEMPT`, synchronizes the four files above, and reports the Python version to the build
step.  Only the Python distributions are published for development builds.  Python source and
release records stay unchanged.

### Rehearse on TestPyPI

This rehearsal uploads a real development build.  Before an approved merge into `develop`, confirm
the [TestPyPI publisher][publisher setup] and review the [hosted settings].  Use the normal feature
PR process.  No release branch, version bump, or tag is needed.

After the merge, open **Continuous Delivery (CD)** for the resulting `develop` commit.  Compare the
jobs in the [delivery workflow] with the run.

| Job IDs | Expected result |
| --- | --- |
| `select-release`, `build` | Select development delivery and build the wheel and source archive |
| `testpypi` | Upload both distributions to TestPyPI |
| `release`, `pypi` | Skip GitHub release creation and production publication |
| `verify-index` | Compare both registry hashes and test the downloaded development wheel |

Record the run URL, source commit, exact development version, and verification result.  If the
upload succeeded but verification failed, follow the [retry instructions](#retrying-a-delivery-job)
before starting another build.

## Publish Production Builds

Stable builds use `make build` to package all four distributions.  The GitHub release includes the
wheel, source archive, `model-language-VERSION.vsix`, `dagitali-model-VERSION.tgz`,
`editor-sbom.json`, `python-sbom.json`, and `SHA256SUMS`.  Only the wheel and source archive go to
PyPI.  The workflow leaves npm and the VS Code Marketplace untouched.

Before a stable release, check the distributions against the [MIT License] and review
[distribution readiness] for publisher names.  Confirm repository visibility and publisher
registration separately.  Only `pypi` needs a production index publisher.  Reviewers can approve
GitHub release creation separately from the PyPI upload.

### Publish to PyPI

A stable tag or tagged `main` push can create a GitHub release and upload to PyPI.  CD requires an
annotated `vX.Y.Z` tag pointing to the event commit, reachability from `main`, and matching project
metadata, roadmap, and dated release records.  Push the approved `main` commit before its annotated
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

### Manual Validation

Dispatch on `main` with the annotated tag at HEAD in `release_tag`.  Only pushes discover tags
automatically.  A manual run without a tag stops before the build.  Leave `publish` unchecked for
validation only.  Enabling it requests both GitHub and PyPI publication.  This workflow never
changes repository visibility.

## Verification and Recovery

Both delivery routes verify Python metadata, test both Python package formats, and check the
CycloneDX inventory against the installed wheel and its dependencies.  Stable builds also verify the
editor inventory against the VSIX.  Each route hashes its packages and inventories in `SHA256SUMS`.
After upload, CD compares both registry digests with the build.

### Published Wheel Verification

After both registry digests match the build, CD downloads the exact development wheel from TestPyPI
or the stable wheel from PyPI without dependencies.  CD makes up to five attempts with a fresh
directory and a 45-second timeout per attempt.  A successful download must contain exactly one wheel
with the expected filename and the same bytes as the verified build.

CD installs that wheel in a fresh environment.  Only PyPI supplies dependencies.  The job checks
dependency compatibility and the installed package version.  It runs `--version` and `--help`
through both `model` and `python -m modellang_core`, allowing 30 seconds per command.  It then
imports `v1` from `modellang_core` and runs `model self-test --json`.

The workflow summary links the source commit and package page and lists the verified version.  If
verification failed and installation was skipped, inspect the artifact download, manifest, registry
digests, and Python setup before retrying.  A failed check does not undo an upload.

### Verify Installation

After [development setup], run `make check-release` from a clean checkout with an empty `dist/`
directory.  The [distribution harness] installs each local package in a fresh environment outside
the checkout.  It checks dependencies, exercises the typed client, compares SDK replies, and
runs the CLI self-test.

If the harness reports `checkout SDK exited`, inspect the reference interpreter and the captured
error first.  A missing dependency there can stop the comparison before the installed SDK runs.
`installed SDK exited` identifies the installed `model sdk` script.  `module SDK exited` identifies
`python -I -m modellang_core sdk` in the same installation.  For either failure, check the named
archive and its installed dependencies.  After correcting the environment, follow the
[artifact contracts] to rerun the comparison.

Both archives must embed the [package description] as Markdown.  Use absolute GitHub links to files
on `main` there so PyPI and TestPyPI can resolve them.  Keep checkout-relative links in the
repository README.  Preview the rendered description on TestPyPI before publishing to PyPI.

## Recover From Failures

If matching files already exist, stop and inspect the prior run.  Never overwrite a release, reuse a
public version with different bytes or move a tag.  If GitHub release creation succeeded but PyPI
publication failed, reconcile the registry state before retrying the original upload.  Keep test and
production environments separate.

### Evidence and Recovery

Record the triggering SHA, tag when applicable, workflow run and attempt, destination, artifact
filenames, and SHA-256 digests.  Compare the downloaded artifacts against the build manifest and
confirm the intended project version before promotion.  For an interrupted publication, follow the
[delivery runbook] and check the destination before retrying.  Retain the [release notes] and
validation results with the review.

### Retrying a Delivery Job

| Failure | Next step |
| --- | --- |
| Development build failed | Rerun all jobs for a fresh attempt version. |
| Upload failed and the registry confirms no files were published | Check the publisher binding and retry the failed job against the same build. |
| Only verification failed | Rerun verification with the successful build's artifact name, version, and manifest digest. |
| Partial upload or missing artifact | Stop and reconcile the original run with the registry before taking further action. |

The workflow requests 14 days of artifact retention.  Retrying a downstream job alone keeps the
version and artifacts from the successful build.

[publisher setup]: ../.github/CI-CD-ALIGNMENT.md#publisher-setup
[delivery workflow]: ../.github/workflows/cd.yml
[disposable installation test]: ../CI-CD-WORKFLOWS.md#disposable-installation-test
[review and permissions]: ../CI-CD-WORKFLOWS.md#review-and-permissions
[release policy]: ../CONTRIBUTING.md#release-policy
[development setup]: ../DEVELOPMENT.md
[distribution readiness]: ../DEVELOPMENT.md#distribution-readiness
[MIT License]: ../LICENSE
[release selector]: ../tools/release_policy.py
[distribution harness]: ../tools/test_dist.py
[package description]: PYPI.md
[hosted settings]: hosted-audit.md
[name guidance]: https://docs.pypi.org/project-management/choosing-a-name/
[pending publisher guide]: https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/
[Trusted Publishing guide]: https://docs.pypi.org/trusted-publishers/using-a-publisher/
[PyPA guide]: https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/
[PyPI]: https://pypi.org/
[PyPI publishing]: https://pypi.org/manage/account/publishing/
[TestPyPI]: https://test.pypi.org/
[TestPyPI publishing]: https://test.pypi.org/manage/account/publishing/
[artifact contracts]: release-contracts.md#artifact-contracts
[release notes]: releases/README.md
[release checklist]: releases/README.md#release-checklist
[delivery runbook]: runbooks/README.md
