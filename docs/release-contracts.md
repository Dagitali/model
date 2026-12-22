<!--
release-contracts.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Release records, artifact requirements, and validation evidence.

Maintainer Notes
- Check the required evidence against release policy and artifact verification.
- Separate local build evidence from registry verification and publication.
-->

# Release Contracts

- [Release Evidence](#release-evidence)
- [Source Fingerprints](#source-fingerprints)
- [Artifact Contracts](#artifact-contracts)
- [Delivery Verification](#delivery-verification)
- [Adoption and Verification Boundaries](#adoption-and-verification-boundaries)

## Release Evidence

The [release policy] checks the static project version against dated changelog entries, versioned
notes and the delivered roadmap.  Use `make records` before preparing any artifact.  A release
candidate does not authorize a stable tag.

Use the [release checklist] to update the records and [archive] together.

## Source Fingerprints

Record the full commit ID for the build.  To compare committed inputs, generate a [source inventory]
for that revision.  An inventory of `HEAD` excludes staged and unstaged edits, so a local build from
a modified checkout can contain different bytes.

## Artifact Contracts

Run `make check-release` from a clean checkout with a fresh `dist/` directory, the development tools
and npm installed.  The [release verifier] inspects the archives before the [installation tests]
exercise the Python clients.

| Artifact | What to verify |
| --- | --- |
| Python wheel | Distribution name and version, CLI entry points, SDK types, `py.typed` and bundled resources |
| Python source archive | SDK types, `py.typed`, examples, tests and a roadmap matching the checkout |
| Node archive | The packaged client, manifest and README match the files in `sdk/node/`. |
| VSIX | Extension version, bundled client, license notices, commands, grammars and snippets |

The installation tests run the client outside the checkout against each Python distribution.  The
`--check-types` option used by `make check-release` also checks the client with mypy.

Review the [MIT License] separately before distribution.  Check the wheel and source archive for the
copyright and permission notices, and inspect the wheel's `METADATA` for the license declaration.
The [release verifier] does not check these items.  The [bundled client licenses] cover the VS Code
extension's third-party dependencies.

## Delivery Verification

The [delivery workflow] records SHA-256 hashes for the wheel, source archive and CycloneDX inventory
in `SHA256SUMS`.  Each downstream job checks the manifest against its build digest before verifying
the files.  The registry receives only the wheel and source archive.  After upload, the workflow
compares both registry hashes with the build.

Keep the source revision, artifact hashes and validation output with the review.  See [publishing]
for promotion and [recovery] if evidence differs.

## Adoption and Verification Boundaries

A local `make check-release` run ends before publication.  To confirm delivery, compare the registry
files with the manifest from the original workflow run.  If only one file arrived or a digest
differs, follow the [retry instructions] before attempting another upload.

[delivery workflow]: ../.github/workflows/cd.yml
[MIT License]: ../LICENSE
[bundled client licenses]: ../editors/vscode/THIRD_PARTY.md
[release policy]: ../tools/release_policy.py
[installation tests]: ../tools/test_dist.py
[release verifier]: ../tools/verify_release.py
[publishing]: publishing.md
[retry instructions]: publishing.md#retrying-a-delivery-job
[archive]: releases/README.md
[release checklist]: releases/README.md#release-checklist
[recovery]: runbooks/README.md
[source inventory]: source-inventory.md#invocation
