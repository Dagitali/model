<!--
README.md
model/docs/releases

Copyright © 2026 Dagitali LLC.  All rights reserved.

Release notes archive and checklist for recording a release.

Maintainer Notes
- Link each versioned note and verify its changelog and roadmap entries.
-->

# Release Notes Archive

- [MODEL v1.0.0-rc.1](v1.0.0-rc.1.md)

Keep pending changes in [Unreleased](../../CHANGELOG.md#unreleased).  For each release, add a dated
changelog heading, update the latest delivered [roadmap](../../ROADMAP.md) milestone and create
`docs/releases/vVERSION.md` with the heading `# MODEL vVERSION`.  Include compatibility, migration
steps, evidence and known limitations.  Add the note to this index.

Run `make check` and `make check-release` in a clean checkout.  Check the SDK and editor tests.
Review [delivery routes](../publishing.md) separately before any tag or publication.
