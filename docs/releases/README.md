<!--
README.md
model/docs/releases

Copyright © 2026 Dagitali LLC.  All rights reserved.

Index and maintenance guidance for release-aligned records.

Maintainer Notes
- Index records newest first and distinguish candidates from stable releases.
- Verify tag and publication status before recording either outcome.
- Link each versioned note and verify its changelog and roadmap entries.
- Preserve historical validation results when documenting a later build.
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

- [MODEL v1.0.0-rc.1] — Private release candidate prepared on 2026-12-21.  Establishes the language
  and SDK contracts, adds compatibility tests and corrects continued probability proofs.  See the
  [dated changelog entry].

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
later validation results tied to the revision tested.  Use the [release playbook] to plan the work
and the [Python package release notes] template to check for missing details.  Keep the MODEL
headings and order below.

### Release Checklist

1. Reconcile the release scope with the [changelog].  Add a dated heading in the form
   `## [VERSION] - YYYY-MM-DD` and update the latest delivered [roadmap] milestone.  Use the public
   version spelling, including the `-rc.N` suffix for a candidate.
2. Create `docs/releases/vVERSION.md` with the title `# MODEL vVERSION`.  Use the
   [first candidate note][MODEL v1.0.0-rc.1] as a template.  Keep the main sections in this order
   and include every section and subsection in the contents list.

   - Highlights
   - Change Scope
   - Compatibility and Configuration
     - Breaking Changes
     - Deprecations
   - Support Boundary
   - Validation
     - Artifact Contracts
   - Deployment and Rollback
   - Known Limitations and Follow-Up

3. State which versions and platforms the release supports.  Identify the tested revision and link
   the [artifact contracts].  Distinguish completed checks from pending or skipped checks.  Keep
   later migration advice separate from the original release results.  Include rollback steps, known
   limitations and follow-up work.
4. Link the note at the top of its series in this archive.  Include a short summary and label a
   candidate’s preparation date explicitly.  For a tagged release, verify the tag date in UTC.
5. Run `make docs` and `make records` to check links, headings and version consistency.  Run
   `make check` and `make check-release` in a clean checkout.  Check the SDK and editor tests.
   Review the [PyPI publication guide] separately before any tag or publication.

[delivery workflow]: ../../.github/workflows/cd.yml
[changelog]: ../../CHANGELOG.md
[dated changelog entry]: ../../CHANGELOG.md#100-rc1---2026-12-21
[Unreleased]: ../../CHANGELOG.md#unreleased
[version boundaries]: ../../COMPATIBILITY.md#version-boundaries
[release policy]: ../../CONTRIBUTING.md#release-policy
[validation history]: ../../RELEASE.md#validation-history
[roadmap]: ../../ROADMAP.md
[PyPI publication guide]: ../publishing.md
[delivery evidence]: ../publishing.md#evidence-and-recovery
[artifact contracts]: ../release-contracts.md#artifact-contracts
[Release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[Python package release notes]: https://github.com/Dagitali/engineering/blob/main/templates/releases/python-package.md
[MODEL v1.0.0-rc.1]: v1.0.0-rc.1.md
