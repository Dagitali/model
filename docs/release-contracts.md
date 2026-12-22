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
- [Artifact Contracts](#artifact-contracts)
- [Delivery Verification](#delivery-verification)

## Release Evidence

The [release policy] checks the static project version against dated changelog entries, versioned
notes and the delivered roadmap.  Use `make records` before preparing any artifact.  A release
candidate does not authorize a stable tag.

Use the [release checklist] to update the records and
[archive] together.

## Artifact Contracts

Run `make check-release` from a clean checkout with development tools and npm installed.  The wheel
and source archive must both contain the SDK types and `py.typed`.  The client runs outside the
checkout in each installation.  The release verifier also checks the Node archive, VSIX, version
metadata and bundled resources.

## Delivery Verification

The [delivery workflow] records SHA-256 hashes for the wheel, source archive and CycloneDX inventory
in `SHA256SUMS`.  Each downstream job checks the manifest against its build digest before verifying
the files.  The registry receives only the wheel and source archive.  After upload, the workflow
compares both registry hashes with the build.

Keep the source revision, artifact hashes and validation output with the review.  See [publishing]
for promotion and [recovery] if evidence differs.

[delivery workflow]: ../.github/workflows/cd.yml
[release policy]: ../tools/release_policy.py
[publishing]: publishing.md
[archive]: releases/README.md
[release checklist]: releases/README.md#release-checklist
[recovery]: runbooks/README.md
