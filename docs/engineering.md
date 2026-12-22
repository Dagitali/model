<!--
engineering.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Shared engineering procedures and MODEL’s documentation responsibilities.

Maintainer Notes
- Link shared sources directly and identify the local policy for each change.
- Preserve project contracts, community-health files, and agent instructions.
- Check external guidance against local policy before adoption.
-->

# Shared Engineering Guidance

Dagitali Engineering maintains the shared procedures below.  The links follow the engineering
repository's `main` branch, so the guidance can change independently of MODEL.  Start with
[Development guidance] for shared practices or [Engineering references] for technical sources.

- [Shared Procedures](#shared-procedures)
- [Retained Local Authority](#retained-local-authority)
- [Updates and Recovery](#updates-and-recovery)
- [Validation](#validation)

## Shared Procedures

| Task | Shared guidance | MODEL reference |
| --- | --- | --- |
| Set up a checkout | [Developer onboarding] | [Development setup] |
| Work with a coding agent | [Agent workflow] and [task templates] | [Agent instructions] |
| Plan a change | [Change management] | [Playbooks] |
| Choose regression tests | [Python testing guide] | [Change-impact map] |
| Investigate a tooling issue | [Python and repository tooling lessons] | [Repository tools] |
| Change a public interface | [Interface checklist] | [Compatibility rules] |
| Review branch protection | [Branch protection] | [Branch routing] |
| Update required checks | [Required-check procedure] | [Workflow map] |
| Investigate a failing job | [Incident response guide] | [Runbooks] |
| Document a technical claim | [Evidence inventory template] | [Source inventory] |
| Prepare a release | [Release playbook] | [Release policy] |
| Verify Python distributions | [Python package releases] | [Artifact contracts] |
| Write versioned notes | [Python package release notes] | [Release checklist] |

## Retained Local Authority

Follow the [contribution guide] for branch routing and review.  The [publishing routes] define which
events can deliver MODEL to TestPyPI and PyPI.  A change to a shared procedure does not change the
repository's workflow permissions or hosted settings.

Use the [interface checklist] to identify affected callers.  Apply MODEL’s [compatibility rules] to
ontology dialects, proof outcomes and SDK v1 results.  Use the [change-impact map] to choose checks
for each affected component.

The shared release template groups compatibility and support together.  MODEL keeps
`Compatibility and Configuration` and `Support Boundary` as separate sections.  Follow the
[release checklist] for heading order and record validation against the revision actually tested.

## Updates and Recovery

Link to shared guidance directly.  If you adapt material from Engineering, review its
[license and notices].  When a guide moves, check the replacement against the MODEL reference in the
same row.  Update direct links in the affected guides as well as this index.

If the replacement drops a requirement that MODEL still relies on, document it in the local guide
and link to that section here.  Keep completed release records in MODEL and confidential review
evidence private.

## Validation

Compare the shared procedure with the relevant workflow and tests.  Run the focused checks,
`make docs` and `make check`.  Open each changed external link separately to verify the destination
and any section anchor.  For a required-check change, confirm the actual job names in GitHub using
the [hosted settings audit].

[Agent instructions]: ../AGENTS.md
[Workflow map]: ../CI-CD-WORKFLOWS.md
[compatibility rules]: ../COMPATIBILITY.md
[contribution guide]: ../CONTRIBUTING.md
[Branch routing]: ../CONTRIBUTING.md#protected-branches-and-pr-routing
[Release policy]: ../CONTRIBUTING.md#release-policy
[Development setup]: ../DEVELOPMENT.md
[Repository tools]: REPOSITORY_TOOLS.md
[Change-impact map]: architecture/change-impact-map.md
[hosted settings audit]: hosted-audit.md
[license and notices]: https://github.com/Dagitali/engineering/blob/main/README.md#license
[Engineering references]: https://github.com/Dagitali/engineering/blob/main/REFERENCES.md
[Development guidance]: https://github.com/Dagitali/engineering/blob/main/development/README.md
[agent workflow]: https://github.com/Dagitali/engineering/blob/main/development/agent-assisted-workflow.md
[Developer onboarding]: https://github.com/Dagitali/engineering/blob/main/development/onboarding.md
[Branch protection]: https://github.com/Dagitali/engineering/blob/main/governance/branch-protection.md
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
[Python and repository tooling lessons]: https://github.com/Dagitali/engineering/blob/main/learnings/python-and-repository-tooling.md
[Change management]: https://github.com/Dagitali/engineering/blob/main/playbooks/change-management.md
[Release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[Python package releases]: https://github.com/Dagitali/engineering/blob/main/releases/python-packages.md
[Incident response guide]: https://github.com/Dagitali/engineering/blob/main/runbooks/repository-ci-incident.md
[required-check procedure]: https://github.com/Dagitali/engineering/blob/main/runbooks/update-required-checks.md
[task templates]: https://github.com/Dagitali/engineering/blob/main/templates/development-task.md
[Evidence inventory template]: https://github.com/Dagitali/engineering/blob/main/templates/evidence-inventory.md
[Python package release notes]: https://github.com/Dagitali/engineering/blob/main/templates/releases/python-package.md
[Python testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
[Playbooks]: playbooks/README.md
[publishing routes]: publishing.md
[Artifact contracts]: release-contracts.md#artifact-contracts
[Release checklist]: releases/README.md#release-checklist
[Runbooks]: runbooks/README.md
[Source inventory]: source-inventory.md
