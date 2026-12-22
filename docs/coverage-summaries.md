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

Run `make coverage` after `make setup`.  The [PR workflow](../.github/workflows/pr.yml) runs this
target on Python 3.13 and 3.14.

## Selection

The [Makefile](../Makefile) runs unittest discovery under coverage.  The
[coverage settings](../pyproject.toml) measure branches and statements in `modellang_core`.  Compare
reports from the same interpreter and optional toolchain.

## Output and Failures

The report omits empty and fully covered modules and lists missed lines and branch destinations.  If
a test fails, fix the failure and rerun the target to generate the report.

For a changed parser, exercise both successful input and a malformed boundary case.  For a changed
proof rule, inspect the negative and inconclusive paths too.  No numerical threshold is enforced.  The
[compatibility fixtures](../spec/compatibility-0.50.json) track behavior separately.
