<!--
engineering.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Shared engineering references and their application to MODEL.

Maintainer Notes
- Link to the shared procedures and identify the local policy for each change.
- Check external guidance against local policy before adoption.
-->

# Shared Engineering Guidance

Dagitali Engineering maintains the shared procedures below.  The links follow the engineering
repository's `main` branch, so the guidance can change independently of MODEL.

- [Shared Procedures](#shared-procedures)
- [Retained Local Authority](#retained-local-authority)
- [Validation](#validation)

## Shared Procedures

| Task | Shared guidance | MODEL reference |
| --- | --- | --- |
| Work with a coding agent | [Agent workflow] | [Agent instructions] |
| Choose regression tests | [Python testing guide] | [Change-impact map] |
| Change a public interface | [Interface checklist] | [Compatibility rules] |
| Update required checks | [Required-check procedure] | [Workflow map] |

## Retained Local Authority

Follow the [contribution guide] for branch routing and review.  The [publishing routes] define which
events can deliver MODEL to TestPyPI and PyPI.  A change to a shared procedure does not change the
repository's workflow permissions or hosted settings.

## Validation

Before adopting a shared procedure, compare it with the relevant workflow and tests.  Use the
[change-impact map] to select focused checks, then run `make check`.  For a required-check change,
confirm the actual job names in GitHub using the [hosted settings audit].

[Agent instructions]: ../AGENTS.md
[Workflow map]: ../CI-CD-WORKFLOWS.md
[compatibility rules]: ../COMPATIBILITY.md
[contribution guide]: ../CONTRIBUTING.md
[Change-impact map]: architecture/change-impact-map.md
[hosted settings audit]: hosted-audit.md
[agent workflow]: https://github.com/Dagitali/engineering/blob/main/development/agent-assisted-workflow.md
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
[required-check procedure]: https://github.com/Dagitali/engineering/blob/main/runbooks/update-required-checks.md
[Python testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
[publishing routes]: publishing.md
