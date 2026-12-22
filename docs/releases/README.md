<!--
README.md
model/docs/releases

Copyright © 2026 Dagitali LLC.  All rights reserved.

Navigation, evidence, and maintenance guidance for MODEL release records.

Maintainer Notes
- Index records newest first and distinguish candidates from stable releases.
- Link each versioned note and verify its changelog and roadmap entries.
-->

# Release Notes Archive

This archive lists releases and candidates newest first.  Use the [changelog] for a summary of
changes and the versioned notes for compatibility, validation and rollback guidance.

- [1.0 Series](#10-series)
- [Reading the Records](#reading-the-records)
  - [Evidence Boundaries](#evidence-boundaries)
  - [Release Operations](#release-operations)
- [Maintaining the Archive](#maintaining-the-archive)
  - [Release Checklist](#release-checklist)

## 1.0 Series

- [MODEL v1.0.0-rc.1] — Private release candidate prepared on 2026-12-21.

## Reading the Records

Match the version reported by `model --version` to the corresponding note.  For example, the CLI
reports `1.0.0-rc.1` for the first candidate, while Python package metadata uses `1.0.0rc1`.  The
[version boundaries] explain why ontology headers and SDK versions can differ from both.

### Evidence Boundaries

The date beside RC1 records when the candidate was prepared.  A dated note alone does not establish
that a tag exists or that a package reached a registry.  Check the [validation history] for the
revisions and platforms tested.  For a particular build, compare the commit, workflow run and
artifact hashes with the [delivery evidence].

### Release Operations

The [release policy] distinguishes development builds on TestPyPI from stable releases on PyPI.  The
[delivery workflow] generates GitHub release notes with `--generate-notes`.  Editing a file in this
archive does not update the published GitHub release.

## Maintaining the Archive

Keep pending changes in [Unreleased].  Label preparation dates explicitly for candidates and keep
later validation results tied to the revision tested.

### Release Checklist

For each release, add a dated changelog heading, update the latest delivered [roadmap] milestone and
create `docs/releases/vVERSION.md` with the heading `# MODEL vVERSION`.  Add the note to this index
under its release series.

Use the [first candidate note][MODEL v1.0.0-rc.1] as a section template.  Separate change scope,
breaking changes and deprecations from migration advice for later builds.  State the support
boundary, identify the tested revision and link the [artifact contracts].  Include rollback steps,
known limitations and follow-up work.

Run `make docs` and `make records` to check links, headings and version consistency.  Run
`make check` and `make check-release` in a clean checkout.  Check the SDK and editor tests.  Review
the [PyPI publication guide] separately before any tag or publication.

[delivery workflow]: ../../.github/workflows/cd.yml
[changelog]: ../../CHANGELOG.md
[Unreleased]: ../../CHANGELOG.md#unreleased
[version boundaries]: ../../COMPATIBILITY.md#version-boundaries
[release policy]: ../../CONTRIBUTING.md#release-policy
[validation history]: ../../RELEASE.md#validation-history
[roadmap]: ../../ROADMAP.md
[PyPI publication guide]: ../publishing.md
[delivery evidence]: ../publishing.md#evidence-and-recovery
[artifact contracts]: ../release-contracts.md#artifact-contracts
[MODEL v1.0.0-rc.1]: v1.0.0-rc.1.md
