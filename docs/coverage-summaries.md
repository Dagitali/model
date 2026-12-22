<!--
coverage-summaries.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Branch coverage reports and guidance for reviewing missed paths.

Maintainer Notes
- Keep report settings aligned with the quality workflow.
-->

# Coverage Summaries

- [Commands](#commands)
- [Selection](#selection)
- [Output and Failures](#output-and-failures)

## Commands

Run `make coverage` after `make setup`.  The [PR workflow] runs this target on Python 3.13 and 3.14.

## Selection

The [Makefile] runs unittest discovery under coverage.  The [coverage settings] measure branches and
statements in `modellang_core`.  Compare reports from the same interpreter and optional toolchain.

## Output and Failures

Read `Miss` as the number of unexecuted statements and `BrPart` as the number of partially covered
branches.  A missing destination such as `42->47` means execution reached line 42 without taking the
path to line 47.

The report omits empty and fully covered modules and lists missed lines and branch destinations.  If
a test fails, fix the failure and rerun the target to generate the report.

For a changed parser, exercise both successful input and a malformed boundary case.  For a changed
proof rule, inspect the negative and inconclusive paths too.  No numerical threshold is enforced.
The [compatibility fixtures] track behavior separately.

[PR workflow]: ../.github/workflows/pr.yml
[Makefile]: ../Makefile
[coverage settings]: ../pyproject.toml
[compatibility fixtures]: ../spec/compatibility-0.50.json
