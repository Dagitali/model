<!--
release-contracts.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Release records, artifact requirements, and validation evidence.

Maintainer Notes
- Check the required evidence against release policy and artifact verification.
-->

# Release Contracts

The [release policy](../tools/release_policy.py) checks the static project version against dated
changelog entries, versioned notes and the delivered roadmap.  Use `make records` before preparing
any artifact.  A release candidate does not authorize a stable tag.

Run `make check-release` from a clean checkout with development tools and npm installed.  The wheel
and source archive must both contain the SDK types and `py.typed`.  The client runs outside the
checkout in each installation.  The release verifier also checks the Node archive, VSIX, version
metadata and bundled resources.

Keep the source revision, artifact hashes and validation output with the review.  See
[publishing](publishing.md) for promotion and [recovery](runbooks/README.md) if evidence differs.
