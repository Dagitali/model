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

This archive lists releases and candidates newest first.  Use the [changelog] for a summary of
changes and the versioned notes for compatibility, validation and rollback guidance.  A dated note
alone does not establish that a tag exists or that a package reached a registry.

- [1.0 Series](#10-series)
- [Release Checklist](#release-checklist)

## 1.0 Series

- [MODEL v1.0.0-rc.1] — Private release candidate prepared on 2026-12-21.

## Release Checklist

Keep pending changes in [Unreleased].  For each release, add a dated changelog heading, update the
latest delivered [roadmap] milestone and create `docs/releases/vVERSION.md` with the heading
`# MODEL vVERSION`.  Add the note to this index.

Use the [first candidate note][MODEL v1.0.0-rc.1] as a section template.  Separate change scope,
breaking changes and deprecations from migration advice for later builds.  State the support
boundary, identify the tested revision and link the [artifact contracts].  Include rollback steps,
known limitations and follow-up work.

Run `make check` and `make check-release` in a clean checkout.  Check the SDK and editor tests.
Review [delivery routes] separately before any tag or publication.

[changelog]: ../../CHANGELOG.md
[Unreleased]: ../../CHANGELOG.md#unreleased
[roadmap]: ../../ROADMAP.md
[delivery routes]: ../publishing.md
[artifact contracts]: ../release-contracts.md#artifact-contracts
[MODEL v1.0.0-rc.1]: v1.0.0-rc.1.md
