<!--
README.md
model/docs/playbooks

Copyright © 2026 Dagitali LLC.  All rights reserved.

Procedures for common changes to MODEL.

Maintainer Notes
- Verify each procedure against the change impact map.
- Include the verification steps and recovery options for each change.
- Keep secrets and operator-only evidence out of tracked files.
-->

# Playbooks

Use the [impact map] to select the checks for each affected component.  For public interface
changes, review the [compatibility policy] and [interface checklist] before editing the code.

For changes to the shared check profile or its pinned revision, see [Adopt Popo in MODEL].

- [Change a Language Feature](#change-a-language-feature)
- [Update a Runtime Dependency](#update-a-runtime-dependency)

## Change a Language Feature

1. Reproduce the old behavior with a small input and identify its language header.
2. Record expected verdicts, diagnostics and serialized output.  Check the [impact map] for affected
   clients.
3. Add regression tests, update the implementation and revise the specification and examples
   together.
4. Run `make check` and capture any changed SDK or proof output in the PR.  Follow the
   [documentation checklist] for examples and release notes.
5. If a previously valid file now fails, keep its original header and isolate the smallest failing
   case.  Compare the result with the [language specification] before changing the fixture.

## Update a Runtime Dependency

1. Edit both the project requirement and its mirror in `requirements.txt`.
2. Run `uv lock` and inspect version, platform and hash changes.
3. Run `make setup check`.  For packaging changes, follow the [release checks].
4. Review matrix results before merging.  Restore the previous declarations and lock together if
   needed.

[compatibility policy]: ../../COMPATIBILITY.md
[documentation checklist]: ../../CONTRIBUTING.md#documentation-synchronization
[language specification]: ../../spec/SPEC.md
[impact map]: ../architecture/change-impact-map.md
[release checks]: ../releases/README.md
[Adopt Popo in MODEL]: adopt-popo.md
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
