<!--
README.md
model/docs/playbooks

Copyright © 2026 Dagitali LLC.  All rights reserved.

Navigation for repeatable maintainer workflows.

Maintainer Notes
- Include only supported procedures with explicit validation boundaries.
- Keep secrets and operator-only evidence out of tracked files.
- Check verification steps against the change impact map and document recovery options.
-->

# Playbooks

Use [Change management] to classify the change and the [impact map] to identify affected components.
The local guides below give MODEL’s commands and release requirements.

| Task | Guidance |
| --- | --- |
| Change a public interface | Review the [compatibility policy] and [interface checklist] before editing code. |
| Select tests | Use the [Python testing guide] to design cases and [MODEL testing instructions][testing guide] to select suites. |
| Upgrade Popo or change the shared profile | Follow [Adopt Popo in MODEL] to compare checks before and after the change. |
| Prepare a release | Use the [release playbook] to plan the work.  Follow the [release checklist] and review the [release policy] before merging. |
| Investigate a failed check or delivery | Use the [runbooks] to reproduce the failure and the [incident response guide] to coordinate recovery. |

Tagging, publishing, and changing hosted settings require separate authorization.

- [Change a Language Feature](#change-a-language-feature)
- [Update a Runtime Dependency](#update-a-runtime-dependency)

## Change a Language Feature

1. Reproduce the old behavior with a small input and identify its language header.
2. Record expected verdicts, diagnostics, and serialized output.  Check the [impact map] for
   affected clients.
3. Add regression tests, update the implementation and revise the specification and examples
   together.
4. Run `make check` and capture any changed SDK or proof output in the PR.  Follow the
   [documentation checklist] for examples and release notes.
5. If a previously valid file now fails, keep its original header and isolate the smallest failing
   case.  Compare the result with the [language specification] before changing the fixture.

## Update a Runtime Dependency

1. Edit both the project requirement and its mirror in `requirements.txt`.
2. Run `uv lock` and inspect version, platform, and hash changes.
3. Run `make setup check`.  For packaging changes, follow the [release checks].
4. Review matrix results before merging.  Restore the previous declarations and lock together if
   needed.

[compatibility policy]: ../../COMPATIBILITY.md
[documentation checklist]: ../../CONTRIBUTING.md#documentation-synchronization
[release policy]: ../../CONTRIBUTING.md#release-policy
[testing guide]: ../../CONTRIBUTING.md#testing
[language specification]: ../../spec/SPEC.md
[impact map]: ../architecture/change-impact-map.md
[release checks]: ../releases/README.md
[release checklist]: ../releases/README.md#release-checklist
[runbooks]: ../runbooks/README.md
[Adopt Popo in MODEL]: adopt-popo.md
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
[Change management]: https://github.com/Dagitali/engineering/blob/main/playbooks/change-management.md
[Release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[Incident response guide]: https://github.com/Dagitali/engineering/blob/main/runbooks/repository-ci-incident.md
[Python testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
