<!--
README.md
model/tests

Copyright © 2026 Dagitali LLC.  All rights reserved.

Test layout, selection, and artifact-validation boundaries.

Maintainer Notes
- Keep test paths and filename patterns synchronized with pytest, Make, and CI.
- Keep installation checks separate from the default suite.
- Keep default tests independent of package-index access and cloud credentials.
-->

# Tests Overview

Run commands from the repository root.  Use the [change-impact map] to choose focused checks, then
run `make check` before review.  See the [testing guide] for suite selection and PR expectations.

- [Current Layout](#current-layout)
- [Discovery and Selection](#discovery-and-selection)
  - [Domain Suites](#domain-suites)
- [Dependency Prerequisites](#dependency-prerequisites)
- [Shared Fixtures](#shared-fixtures)
- [Suite Design](#suite-design)
- [Common Commands](#common-commands)

## Current Layout

| Path | Scope | Example |
| --- | --- | --- |
| `tests/unit/**/test_u_*.py` | Language operations and proof rules | [Horn proof replay] |
| `tests/integration/**/test_i_*.py` | Interfaces and domain examples | [SDK transport] and [CLI tests] |
| `tests/meta/repository/test_m_*.py` | Policies, conformance, and delivery | [Documentation checks], [API checks], and [delivery tests] |
| `tests/e2e/test_e_*.py` | Isolated installation checks | [Installation test] and [typed client] |

## Discovery and Selection

Run `make setup` and activate the development environment.  The [Makefile] runs unit, integration,
and meta tests by default with `make test`.  The collection hook in [conftest] marks each item by
directory, so path selection and marker selection cover the same suites.

```sh
pytest --collect-only -q
pytest -m unit
pytest tests/integration/sdk/test_i_protocol.py::TestSDKTransport::test_empty_projection
make test TEST_ARGS="-x -q"
make test-host HOST_TEST_PATHS=tests/unit HOST_TEST_ARGS=-q
```

Use `make test-e2e` to build fresh artifacts and exercise the installed clients.  With matching
artifacts already built, run `pytest tests/e2e -m e2e`.  The harness reads `PYTHON_DIST_DIR`
(default `dist`).  The typed client runs as a separate script without pytest in its environment.

### Domain Suites

Choose the directory that mirrors the implementation under `modellang_core/`.  Each command runs the
package's unit tests, including `test_u_init.py`, and its dedicated integration tests.

| Package | Dedicated integration coverage | Command |
| --- | --- | --- |
| `analogy` | Theory loading, symbol mapping, suggestions, verification, and theorem transfer | `python -m pytest tests/unit/analogy tests/integration/analogy tests/unit/cli/test_u_analogy.py` |
| `cli` | Entry points, lazy dispatch, diagnostics, and terminal adapters | `python -m pytest tests/unit/cli tests/integration/cli tests/integration/test_i_release.py` |
| `discovery` | Candidate generation, observations, solver outcomes, and stored results | `python -m pytest tests/unit/discovery tests/integration/discovery tests/unit/cli/test_u_discovery.py tests/integration/cli/test_i_discovery.py` |
| `distribution` | Local and Git packages, frozen locks, standard-library hashes, and archive integrity | `python -m pytest tests/unit/distribution tests/integration/distribution` |
| `documents` | Extraction, citation targets, review decisions, and source tracing | `python -m pytest tests/unit/documents tests/integration/documents tests/unit/cli/test_u_documents.py tests/integration/cli/test_i_documents.py` |
| `editor` | Buffer positions, diagnostics, cross-file edits, language server, and workbench | `python -m pytest tests/unit/editor tests/integration/editor` |
| `interactive` | Shell scripts, help examples, discourse resolution, undo, graph exploration, and proof construction | `python -m pytest tests/unit/interactive tests/integration/interactive` |
| `interop` | Typed imports and row citations, RDF and TOON round trips, graph comparisons, and Lean translation | `python -m pytest tests/unit/interop tests/integration/interop` |
| `language` | Native parsing, import resolution, diagnostics, source provenance, and round trips | `python -m pytest tests/unit/language tests/integration/language tests/integration/test_i_release.py tests/integration/test_i_invariants.py` |
| `logic` | Horn inference, formulas, truth tables, argument explanations, proof strategies, search, theory revision, assumption proposals, contexts, modal logic, fuzzy grades, spatial constraints, and temporal reasoning | `python -m pytest tests/unit/logic tests/integration/logic` |
| `math` | Algebra, expressions, integers, symbolic constraints, probability, causal inference, information theory, sequences, induction, and finite categories | `python -m pytest tests/unit/math tests/integration/math` |
| `natural_language` | Conversational input, bilingual translation, semantic review, advanced English, concepts, modality, probability, and time | `python -m pytest tests/unit/natural_language tests/integration/natural_language` |
| `ontology` | Class definitions, exclusions, signatures, identity, multilingual labels, and standard dictionaries | `python -m pytest tests/unit/ontology tests/integration/ontology` |
| `presentation` | Analogy reports, signed atoms, explanations, search evidence, and Lean proof output | `python -m pytest tests/unit/presentation tests/unit/interop/test_u_lean_proofs.py` |
| `reasoning` | Ground answers, engine selection, execution, and evidence across clients | `python -m pytest tests/unit/reasoning tests/integration/reasoning` |
| `runtime` | Command order, proof outcomes, terminal output, and exit status | `python -m pytest tests/unit/runtime tests/integration/runtime` |
| `science` | Astronomy, biology, chemistry, geology, meteorology, physics, and SI units | `python -m pytest tests/unit/science tests/integration/science` |
| `sdk` | Typed contracts, request validation, shared client cases, JSON Lines, REST, and MCP | `python -m pytest tests/unit/sdk tests/integration/sdk` |
| `storage` | SQLite revisions, migrations, query limits, discovery, and benchmarks | `python -m pytest tests/unit/storage tests/integration/storage tests/unit/cli/test_u_database.py tests/integration/discovery/test_i_analysis.py` |
| `tech` | Computer science search contracts | `python -m pytest tests/unit/tech tests/integration/tech` |
| `verification` | Horn and deduction certificates, artifact output, and independent replay | `python -m pytest tests/unit/verification tests/integration/verification tests/unit/cli/test_u_verification.py tests/unit/test_u_kernel.py` |

The analogy, discovery, document, and storage commands also select related tests outside the package
directories.  Analogy CLI scenarios run alongside the corresponding operations in
`tests/integration/analogy/`.  The document CLI has a separate integration suite.

Run `python -m pytest tests/unit/logic/proofs tests/integration/logic/proofs` for the prover,
bounded search, solver operations, and proof strategies.  The parent logic suites also cover Horn
closure, formula parsing, and truth tables.

For one module, pair the matching filenames from the [move inventory].  For example, run
`python -m pytest tests/unit/science/test_u_physics.py tests/integration/science/test_i_physics.py`.
Expression unit tests mirror the package under `tests/unit/math/expressions/`.  CLI and SDK call
diagnostics are covered by `tests/integration/math/test_i_expressions.py`.  Run
`make test-integration` to include shared scenarios such as SDK requests and cross-domain reasoning.

## Dependency Prerequisites

Run `make setup` with Python 3.13 or 3.14 for the locked quality tools.  For source tests alone,
`uv run --group test pytest` skips checks that need optional tools such as Popo or PyYAML.  Tests
that invoke Lean require a working `lean` executable on PATH.  See [development setup] for the
editor and distribution toolchains.

## Shared Fixtures

The [language cases] and [SDK cases] specify requests and expected results for `make conformance`.
The [compatibility baseline] records expected outcomes.  Preserve the original source header
when reducing a failing example.  The [example index] lists commands and expected results.  The
`invoke` helper in [CLI support] captures the exit code, standard output, and standard error
separately.

The [core invariants] use Hypothesis to generate 64 deterministic examples per property.  Unary
programs use two individuals, four classes, and up to six Horn rules with one or two premises.
Because rules bind one individual at a time, the reference can enumerate all 16 class assignments
per individual independently.  It intersects the satisfying assignments to obtain the exact
memberships that must follow.  It never calls MODEL to derive expectations.

For binary relations, an independent traversal follows directed edges among four vertices.
A vertex can reach itself only through a loop or cycle.  The suite compares ordered SDK rows
against the traversal in both serialization layouts, including queries that bind the same
variable twice.  An absent path leaves both signs unknown until explicit evidence is supplied.

The suite replays JSON certificates and checks that the kernel rejects a changed goal or rule
conclusion even after the test recomputes the checksum.  Separate cases distinguish counterexamples,
missing evidence, and solver timeouts.

```sh
python -m pytest tests/integration/test_i_invariants.py --hypothesis-show-statistics
```

When Hypothesis shrinks a failure, copy the final arguments into an `@example` on the failing
property.  Keep the expected behavior independent of the implementation and rerun the focused
command.  The saved examples include minimal witnesses against evaluating rules just once and
combining premises from different individuals.  Graph examples cover a two-node cycle, disconnected
self-loops, and a two-hop path.  These fixtures run without a local example cache.

## Suite Design

Give every Python module under `modellang_core/` a matching `tests/unit/test_u_<stem>.py` suite.
Mirror any subdirectories and collapse repeated underscores in suite names.  Omit the surrounding
double underscores for Python's special modules.  For example, `__init__.py` maps to
`test_u_init.py` and `__main__.py` maps to `test_u_main.py`.

Use `pytest.mark.parametrize` for independent cases and fixture parameters for shared configurations
such as RDF formats.  Use `subtests` for cases discovered during a test.  Prefer `tmp_path` for
workspaces and register cleanup when opening a database.  Mock external boundaries with
`monkeypatch` or `unittest.mock` and keep the behavior under test real.

For reasoning changes, check what happens when a claim is false or the evidence is incomplete.  An
unknown result and a refutation have different meanings.  For transport changes, compare the Python
result with the wire response, including empty collections and absent fields.

The [typed client] is an executable fixture.  `make typecheck` checks it against the checkout.  The
[distribution harness] installs the wheel and source archive in separate environments and runs the
client outside the checkout.  Run `make check-release` to verify [artifact contracts], including the
nested imports, CLI example results, SDK resource loading, and standalone certificate replay.

## Common Commands

| Command | What it checks |
| --- | --- |
| `make test` | Unit, integration, and meta suites |
| `make test-host` | Source tests with optional path and argument overrides |
| `pytest --cov=modellang_core --cov-branch` | Run the source suite with pytest and report branch coverage |
| `make test-unit` | Language, syntax, formula, and proof tests |
| `make test-integration` | Interface, domain, database, and package tests |
| `make test-meta` / `make test-repository` | Repository policy, public interfaces, and delivery rules |
| `make docs` | Markdown links, headers, Title Case, contents labels, release indexes, module and guide inventories, Python exports, sample syntax, CLI command names, and execution of complete MODEL examples |
| `make coverage` | Source suites with [branch coverage] |
| `make test-distribution` | Contents and metadata of the built artifacts |
| `make test-e2e` / `make test-installation` | Built distributions and the installed client, including type checking |
| `make test-full` | Default suite plus distribution and installation checks |
| `make check-release` | Release records and all `make test-e2e` checks |

[testing guide]: ../CONTRIBUTING.md#testing
[development setup]: ../DEVELOPMENT.md
[Makefile]: ../Makefile
[change-impact map]: ../docs/architecture/change-impact-map.md
[move inventory]: ../docs/architecture/domain-subpackages.md#move-inventory
[branch coverage]: ../docs/coverage-summaries.md
[artifact contracts]: ../docs/release-contracts.md#artifact-contracts
[example index]: ../examples/README.md
[compatibility baseline]: ../spec/compatibility-baseline.json
[language cases]: ../spec/conformance.json
[SDK cases]: ../spec/sdk-v1-cases.json
[distribution harness]: ../tools/test_dist.py
[conftest]: conftest.py
[Installation test]: e2e/test_e_installation.py
[Typed client]: e2e/test_e_typed_client.py
[SDK transport]: integration/sdk/test_i_protocol.py
[core invariants]: integration/test_i_invariants.py
[CLI tests]: integration/test_i_release.py
[delivery tests]: meta/repository/test_m_delivery.py
[Documentation checks]: meta/repository/test_m_documentation.py
[API checks]: meta/repository/test_m_public_api.py
[CLI support]: support/cli.py
[Horn proof replay]: unit/logic/test_u_horn.py
