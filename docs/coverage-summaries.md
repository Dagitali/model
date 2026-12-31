<!--
coverage-summaries.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Branch coverage reports and guidance for reviewing missed paths.

Maintainer Notes
- Keep report settings aligned with the Makefile, pyproject.toml, and PR workflow.
- Verify report examples with the locked version of coverage.py.
-->

# Coverage Summaries

MODEL uses coverage.py to measure which statements and branches the Python tests exercise.  The
[PR workflow] runs `make coverage` on Python 3.13 and 3.14.  No numerical threshold is enforced.
Use the report to choose additional test cases.

- [Commands](#commands)
- [Selection](#selection)
- [Output and Failures](#output-and-failures)

## Commands

Run the following commands from the repository root.  The [Makefile] runs pytest discovery under
coverage.py, then prints a text report.  By default, the run replaces the local `.coverage` data
file.

```sh
make setup
make coverage
```

To inspect the same measurements without rerunning the tests, activate the [quality environment].
The first command below prints a Markdown table for the CLI.  The second prints a text report for
the whole package, including fully covered modules.

```sh
. .venv/bin/activate
coverage report --format=markdown --include='modellang_core/cli/main.py'
coverage report --no-skip-covered
```

## Selection

The [coverage settings] measure statements and branches in `modellang_core`.  The [test layout]
explains which tests pytest discovers and which installed-client checks run separately.

By default, the report hides empty and fully covered modules and lists missing lines and branch
destinations.  Hidden fully covered modules still contribute to the total.  Using `--include` limits
the total to matching files.  Compare runs with the same file selection, interpreter, and optional
toolchain.

## Output and Failures

| Column | How to read it |
| --- | --- |
| `Stmts` and `Miss` | Executable statements and the number that never ran |
| `Branch` and `BrPart` | Possible branch destinations and missed exits from partially executed branches |
| `Cover` | Percentage of statement and branch opportunities exercised |
| `Missing` | Unexecuted lines and branch destinations, such as `42->47` |

A missing destination such as `42->47` means execution reached line 42 without taking the path to
line 47.  Line 47 may still have run through another path.

If a test fails, Make stops before the report step.  Fix the failure and rerun `make coverage`.
Running `coverage report` alone can display data from an incomplete run.

For a changed parser, exercise both successful input and a malformed boundary case.  For a changed
proof rule, inspect the negative and inconclusive paths too.  The [compatibility fixtures] track
behavior separately.

[PR workflow]: ../.github/workflows/pr.yml
[Makefile]: ../Makefile
[coverage settings]: ../pyproject.toml
[compatibility fixtures]: ../spec/compatibility-baseline.json
[test layout]: ../tests/README.md#discovery-and-selection
[quality environment]: REPOSITORY_TOOLS.md
