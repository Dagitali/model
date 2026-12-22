<!--
README.md
model/docs/releases

Copyright © 2026 Dagitali LLC.  All rights reserved.

Release notes archive and checklist for recording a release.

Maintainer Notes
- Index records newest first and distinguish candidates from stable releases.
- Link each versioned note and verify its changelog and roadmap entries.
-->

# Release Notes Archive

Use the [changelog] for a summary of changes and the versioned notes for compatibility, validation
and rollback guidance.

- [1.0 Series](#10-series)
- [Release Checklist](#release-checklist)

## 1.0 Series

- [MODEL v1.0.0-rc.1] — Private release candidate prepared on 2026-12-21.

## Release Checklist

Keep pending changes in [Unreleased].  For each release, add a dated changelog heading, update the
latest delivered [roadmap] milestone and create `docs/releases/vVERSION.md` with the heading
`# MODEL vVERSION`.  Include compatibility, migration steps, evidence and known limitations.  Add
the note to this index.

Run `make check` and `make check-release` in a clean checkout.  Check the SDK and editor tests.
Review [delivery routes] separately before any tag or publication.

[changelog]: ../../CHANGELOG.md
[Unreleased]: ../../CHANGELOG.md#unreleased
[roadmap]: ../../ROADMAP.md
[delivery routes]: ../publishing.md
[MODEL v1.0.0-rc.1]: v1.0.0-rc.1.md
