<!--
README.md
model/tests

Copyright © 2026 Dagitali LLC.  All rights reserved.

Test layout, selection, and artifact-validation boundaries.

Maintainer Notes
- Keep test paths and filename patterns synchronized with unittest, pytest, Make, and CI.
- Keep installation checks separate from the default suite.
- Keep default tests independent of package-index access and cloud credentials.
-->

# Tests Overview

Run commands from the repository root.  Use the [change-impact map] to choose focused checks, then
run `make check` before review.  See the [testing guide] for suite selection and PR expectations.

- [Current Layout](#current-layout)
- [Discovery and Selection](#discovery-and-selection)
- [Dependency Prerequisites](#dependency-prerequisites)
- [Shared Fixtures](#shared-fixtures)
- [Suite Design](#suite-design)
- [Common Commands](#common-commands)

## Current Layout

| Path | Scope | Example |
| --- | --- | --- |
| `tests/unit/test_u_*.py` | Isolated language operations | [Horn proof replay] |
| `tests/integration/test_i_*.py` | Behavior across interfaces | [SDK transport] |
| `tests/meta/repository/test_m_*.py` | Repository policies and public contracts | [Documentation checks] and [API checks] |
| `tests/test_*.py` | Existing language, client and delivery regressions | [CLI tests] and [delivery tests] |
| `tests/e2e/test_e_*.py` | Client executed against installed packages | [Typed client] |

## Discovery and Selection

`make test` runs `python -m unittest discover`.  Discovery includes the top-level regression modules
and importable test packages.  Use the filename prefixes in [Current Layout](#current-layout) for
new modules and `test_` for test methods.  Keep unit, integration and meta-test packages importable
on Python 3.13.

The focused [Makefile] targets also select individual top-level modules.  Running only those targets
misses some regressions in the full suite.  The [typed client] under `tests/e2e/` runs separately
through `make test-e2e` because it needs an installed distribution and an expected version argument.

To reproduce a single failure, activate the development environment and pass the dotted test name to
unittest.  For example, this case checks that an empty SDK projection survives JSON serialization.

```sh
python -m unittest tests.integration.test_i_sdk_transport.SDKTransportTests.test_empty_projection
```

After `make setup`, run `make test-host` to exercise the source suite with pytest.  To focus on one
suite, use `make test-host HOST_TEST_PATHS=tests/unit HOST_TEST_ARGS=-q`.  For direct pytest
commands, activate the locked environment and run from the repository root.

```sh
pytest --collect-only -q
pytest -q
pytest tests/integration/test_i_sdk_transport.py::SDKTransportTests::test_empty_projection
```

Pytest collects existing unittest cases under `tests/` and skips the standalone typed client during
discovery.  Select suites by path until tests have markers.  The registered `unit`, `integration`,
`meta` and `e2e` markers do not label tests automatically.  Keep new tests discoverable by unittest
while `make test` and CI use it.

## Dependency Prerequisites

Run `make setup` with Python 3.13 or 3.14 for the locked quality tools.  Runtime-only environments
can skip checks that require Popo or PyYAML.  Tests that invoke Lean require a working `lean`
executable on PATH.  See [development setup] for the editor and distribution toolchains.

## Shared Fixtures

The [language cases] and [SDK cases] specify requests and expected results for `make conformance`.
The [compatibility baseline] records outcomes from 0.50.0.  Preserve the original dialect header
when reducing a failing example.  The [example index] lists commands and expected results.  The
`invoke` helper in [CLI tests] captures the exit code, standard output and standard error
separately.

## Suite Design

For reasoning changes, check what happens when a claim is false or the evidence is incomplete.  An
unknown result and a refutation have different meanings.  For transport changes, compare the Python
result with the wire response, including empty collections and absent fields.

The [typed client] is an executable fixture.  `make typecheck` checks it against the checkout.  The
[distribution harness] installs the wheel and source archive in separate environments and runs the
client outside the checkout.  This catches missing package data and typing metadata that a source
import can hide.

## Common Commands

| Command | What it checks |
| --- | --- |
| `make test` | All tests collected by unittest discovery |
| `make test-host` | Source tests collected by pytest during the migration |
| `pytest --cov=modellang_core --cov-branch` | Run the source suite with pytest and report branch coverage |
| `make test-unit` | Unit tests plus model, native syntax and formula regressions |
| `make test-integration` | Integration tests plus SDK, editor, database and package regressions |
| `make test-meta` / `make test-repository` | Repository policy, public interfaces and delivery rules |
| `make docs` | Markdown links, headers, Title Case and contents labels |
| `make coverage` | Full unittest discovery with [branch coverage] |
| `make test-distribution` | Contents and metadata of the built artifacts |
| `make test-e2e` / `make test-installation` | Built distributions and the installed client, including type checking |
| `make test-full` | Default suite plus distribution and installation checks |
| `make check-release` | Release records and all `make test-e2e` checks |

[testing guide]: ../CONTRIBUTING.md#testing
[development setup]: ../DEVELOPMENT.md
[Makefile]: ../Makefile
[change-impact map]: ../docs/architecture/change-impact-map.md
[branch coverage]: ../docs/coverage-summaries.md
[example index]: ../examples/README.md
[compatibility baseline]: ../spec/compatibility-0.50.json
[language cases]: ../spec/conformance.json
[SDK cases]: ../spec/sdk-v1-cases.json
[distribution harness]: ../tools/test_dist.py
[Typed client]: e2e/test_e_typed_client.py
[SDK transport]: integration/test_i_sdk_transport.py
[Documentation checks]: meta/repository/test_m_documentation.py
[API checks]: meta/repository/test_m_public_api.py
[delivery tests]: test_delivery.py
[CLI tests]: test_release.py
[Horn proof replay]: unit/test_u_logic.py
