<!--
domain-subpackages.md
model/docs/architecture

Copyright © 2026 Dagitali LLC.  All rights reserved.

Proposed domain moves and the source baseline before migration.

Maintainer Notes
- Preserve the original measurements when adding comparisons.
- Validate old imports against installed packages before moving another group.
-->

# Domain Subpackage Map

This proposal uses revision `431f4355f013843d8a243d8e6f56126620961196` as the baseline.  The current
package is flat.  Move the seven implementations below in three groups, with their behavioral tests.
Keep the distribution name, commands, ontology imports, and SDK v1 unchanged.

- [Move Inventory](#move-inventory)
- [Dependencies and Compatibility](#dependencies-and-compatibility)
  - [Tool Discovery](#tool-discovery)
- [Modules That Stay at the Top Level](#modules-that-stay-at-the-top-level)
- [Test and Coverage Baseline](#test-and-coverage-baseline)
- [Public Exports](#public-exports)
- [Comparison Procedure](#comparison-procedure)

## Move Inventory

Start with the physical sciences because the three modules share SI quantities.  Then move the two
Earth science modules that combine observations with units.  Group finite category checks and
integer search under formal sciences because both validate finite structures by enumeration.

Each group of three rows moves an implementation, its unit suite, and its integration suite.  Counts
are collected pytest cases, including parameterized cases.

| Current path | Proposed path | Cases |
| --- | --- | ---: |
| `modellang_core/physics.py` | `modellang_core/physical_sciences/physics.py` | — |
| `tests/unit/test_u_physics.py` | `tests/unit/physical_sciences/test_u_physics.py` | 30 |
| `tests/integration/test_i_physics.py` | `tests/integration/physical_sciences/test_i_physics.py` | 10 |
| `modellang_core/chemistry.py` | `modellang_core/physical_sciences/chemistry.py` | — |
| `tests/unit/test_u_chemistry.py` | `tests/unit/physical_sciences/test_u_chemistry.py` | 36 |
| `tests/integration/test_i_chemistry.py` | `tests/integration/physical_sciences/test_i_chemistry.py` | 10 |
| `modellang_core/astronomy.py` | `modellang_core/physical_sciences/astronomy.py` | — |
| `tests/unit/test_u_astronomy.py` | `tests/unit/physical_sciences/test_u_astronomy.py` | 1 |
| `tests/integration/test_i_astronomy.py` | `tests/integration/physical_sciences/test_i_astronomy.py` | 22 |
| `modellang_core/geology.py` | `modellang_core/earth_sciences/geology.py` | — |
| `tests/unit/test_u_geology.py` | `tests/unit/earth_sciences/test_u_geology.py` | 1 |
| `tests/integration/test_i_geology.py` | `tests/integration/earth_sciences/test_i_geology.py` | 18 |
| `modellang_core/meteorology.py` | `modellang_core/earth_sciences/meteorology.py` | — |
| `tests/unit/test_u_meteorology.py` | `tests/unit/earth_sciences/test_u_meteorology.py` | 5 |
| `tests/integration/test_i_meteorology.py` | `tests/integration/earth_sciences/test_i_meteorology.py` | 23 |
| `modellang_core/category.py` | `modellang_core/formal_sciences/category.py` | — |
| `tests/unit/test_u_category.py` | `tests/unit/formal_sciences/test_u_category.py` | 1 |
| `tests/integration/test_i_category.py` | `tests/integration/formal_sciences/test_i_category.py` | 21 |
| `modellang_core/computer_science.py` | `modellang_core/formal_sciences/computer_science.py` | — |
| `tests/unit/test_u_computer_science.py` | `tests/unit/formal_sciences/test_u_computer_science.py` | 1 |
| `tests/integration/test_i_computer_science.py` | `tests/integration/formal_sciences/test_i_computer_science.py` | 26 |

Add a minimal `__init__.py` in each new package and matching test directories.  Give each new core
initializer a mirrored `test_u_init.py`.  At each old implementation path, keep a thin compatibility
module and retain a focused import test at the old unit path.  Run behavioral cases only at their
new paths.  Keep shared helpers in `tests/support` and preserve fixture visibility from the existing
`conftest.py` files.

## Dependencies and Compatibility

The first column records existing imports to preserve.  The second gives a representative name used
by a consumer.  Direct internal dependencies and reverse imports include function-local and
type-only imports.  The CLI registry and resource files require separate checks.

| Existing import | Example name | Imports | Imported by |
| --- | --- | --- | --- |
| `modellang_core.physics` | `SYMBOLS` | `commands`, `si`, `syntax` | `declarations`, `repl`, `syntax` |
| `modellang_core.chemistry` | `ELEMENTS` | `commands`, `modules`, `si`, `syntax` | `declarations`, `repl` |
| `modellang_core.astronomy` | `BODIES` | `commands`, `kernel`, `logic`, `modules`, `si`, `syntax`, `validation` | `declarations` |
| `modellang_core.geology` | `KINDS` | `commands`, `kernel`, `logic`, `modules`, `si`, `syntax`, `validation` | `declarations`, `modules` |
| `modellang_core.meteorology` | `Reading` | `commands`, `kernel`, `logic`, `modules`, `si`, `syntax`, `validation` | `declarations`, `syntax` |
| `modellang_core.category` | `check_table` | `commands`, `kernel`, `logic`, `modules`, `syntax`, `validation` | `declarations`, `syntax` |
| `modellang_core.computer_science` | `search` | `commands`, `kernel`, `logic`, `modules`, `syntax`, `validation` | `declarations`, `syntax` |
| `modellang_core.biology` | `PHRASES` | `commands`, `kernel`, `logic`, `modules`, `syntax`, `validation` | `declarations`, `discourse`, `logic`, `modules`, `repl` |
| `modellang_core.si` | `parse_unit` | `commands` | `astronomy`, `chemistry`, `geology`, `meteorology`, `physics`, `repl`, `selftest` |

- Preserve both `from modellang_core import physics` and direct symbol imports such as
  `from modellang_core.physics import Quantity`.  Check identity against the new definitions,
  including classes, functions, and shared tables.  Import each path first in a fresh interpreter to
  expose initialization cycles.  Avoid wildcard exports and duplicate implementations.
- Check `cli.COMMAND_MODULES` and REPL dispatch for each subject, including the hyphenated
  `computer-science` command.  Keep `std.*` imports and the existing examples unchanged.
- Keep `elements.csv` and `stdlib/` under the package root.  Chemistry reads the CSV at import time
  and uses SymPy for balancing.  Preserve `tools/build_chemistry.py` and its import of `ELEMENTS`.
  Replace assumptions about the directory containing `__file__` before moving chemistry, astronomy,
  geology, meteorology, category, or computer science.  Check standard module identity and data
  access from both installed archives outside the checkout.
- Run the [architecture checks] after each move.  They trace dependencies through compatibility
  modules and package initializers, check a representative symbol for object identity at both import
  paths, and require the integration suite to move exactly once.  The [unit suite inventory]
  requires a separate suite for each implementation, initializer, and compatibility module.

### Tool Discovery

| Check | How to Preserve Coverage |
| --- | --- |
| pytest | Keep suites below `tests/unit` and `tests/integration`. Collection is recursive, and the first directory under `tests` determines the suite marker. Keep the existing naming prefixes and use package initializers. |
| Ruff and coverage.py | Ruff scans the repository recursively. Coverage measures `modellang_core`. Check discovery with `ruff check --show-files .` and compare coverage by implementation path. |
| mypy and Popo | Both strict lists in `pyproject.toml` select explicit files. If a selected file becomes a compatibility module, add its implementation to both lists and keep the old path. The seven proposed moves are outside the current strict lists. Run the broader audit below as well. |
| Source policy | The meta suite checks headers, docstrings, annotations, and parameter layout recursively. Match the qualified module name to its new path. |
| Distributions | The build includes the package tree and `tests/**/*.py`. The release verifier requires every core Python file in both archives and every Python test file in the source archive. An integration suite may move with its matching implementation. |

Run the broader type audit from the repository root with the quality environment active.

```sh
mypy --config-file=/dev/null --ignore-missing-imports --disallow-untyped-defs modellang_core tools
```

## Modules That Stay at the Top Level

The following groups account for the remaining 82 modules.  Each keeps its exact import path under
`modellang_core` and its `tests/unit/test_u_<name>.py` suite.  Use `init` and `main` for the two
special filenames.  The last column identifies existing `tests/integration/test_i_<name>.py` suites
by suffix.  A dash means there is no same-name integration suite.

| Reason to retain the group | Module stems | Integration suite suffixes |
| --- | --- | --- |
| Biology is the only life science implementation. Its phrases also feed the shared language parser. | `biology` | `biology` |
| SI dimensions and conversions serve both physical and Earth sciences. | `si` | `si` |
| Math syntax, integer operations, and symbolic constraints feed declarations, formulas, and proof search across subjects. | `algebra`, `induction`, `integers`, `mathematics`, `symbolic` | — |
| Spatial and temporal predicates, identity, and concepts participate in shared declaration and query handling. | `concept_language`, `concepts`, `identity`, `spatial`, `temporal`, `time_language` | `concepts`, `temporal` |
| Causality and information use the probability engine. Keep engine dispatch, modal logic, and fuzzy reasoning independent of subject packages. | `causal`, `fuzzy`, `information`, `modal`, `modal_language`, `probability`, `probability_language` | `causal`, `fuzzy`, `information`, `modal`, `probability` |
| Shared parsing, import resolution, validation, and diagnostics apply to every subject. | `declarations`, `diagnostics`, `module_loading`, `module_syntax`, `modules`, `parsing`, `source_syntax`, `syntax`, `validation` | — |
| Keep proof production and search common to all domains. The kernel must still run as a standalone file. | `certificates`, `construct`, `contexts`, `formulas`, `inference`, `kernel`, `lean`, `logic`, `presentation`, `prover`, `search`, `strategies` | `certificates`, `construct`, `lean`, `search` |
| The package entry points, public SDK contracts, and request execution must stay importable by every client. | `__init__`, `__main__`, `client_requests`, `contracts`, `evidence`, `execution`, `protocol`, `reasoning`, `routing`, `v1` | `reasoning` |
| Command dispatch, editor services, and interactive sessions span domains. | `cli`, `commands`, `dbcli`, `editor`, `repl`, `repl_help`, `server`, `workbench` | `editor`, `repl`, `workbench` |
| Controlled language, document review, and vocabulary services share text and source locations. | `advanced`, `conversation`, `discourse`, `document`, `language`, `semantics`, `vocabulary` | `advanced`, `conversation`, `discourse`, `document`, `language`, `semantics` |
| Learning, discovery, revision, and analogy operate on programs from multiple subjects. | `analogy`, `discovery`, `learning`, `revision` | `analogy`, `discovery`, `learning`, `revision` |
| Persistence, graph exchange, and package management use shared storage and provenance contracts. | `database`, `exchange`, `explorer`, `graphview`, `migration`, `package_storage`, `packages`, `provenance`, `query`, `resolver` | `database`, `explorer`, `migration`, `packages` |
| Installation checks and benchmarks exercise the whole distribution. | `benchmark`, `selftest` | — |

Keep the seven additional integration suites at the integration root.  `agents` covers modal agents,
`interop` covers exchange, and `sdk` and `sdk_transport` exercise clients.  `invariants`,
`negation`, and `release` cover multiple domains.  In particular, keep science negation, CLI help,
and the unit suite's syntax round trips in their shared suites.

## Test and Coverage Baseline

On macOS arm64 with Python 3.13.15, pytest 9.2.0, coverage.py 7.18.0, and Lean 4.24.0, all 2,538
source cases passed.  The 144 collected files comprise 89 unit suites (709 cases), 45 integration
suites (1,204 cases), and 10 meta suites (625 cases).  Installed-client checks run separately.
Across 89 core files, 13,473 of 13,534 statements and 5,753 of 5,842 branches were covered.
Combined coverage was 99.23%.

| Implementation | Unit cases | Integration cases | Statements covered | Branches covered |
| --- | ---: | ---: | ---: | ---: |
| `physics` | 30 | 10 | 122/123 | 55/56 |
| `chemistry` | 36 | 10 | 234/234 | 108/108 |
| `astronomy` | 1 | 22 | 144/144 | 46/46 |
| `geology` | 1 | 18 | 187/188 | 88/90 |
| `meteorology` | 5 | 23 | 134/134 | 32/32 |
| `category` | 1 | 21 | 147/148 | 57/58 |
| `computer_science` | 1 | 26 | 143/143 | 35/36 |
| `biology` | 1 | 25 | 121/121 | 49/50 |
| `si` | 38 | 24 | 181/181 | 76/76 |

## Public Exports

The [API tests] check annotations and documentation.  Compare the following ordered `__all__` lists
separately from the direct domain imports above.  A name shared between the two namespaces counts
once in each.

`modellang_core` (44 names)

`Database`, `ProofSession`, `Repl`, `explore`, `explorer_html`, `suggest_analogies`,
`verify_analogy`, `transfer_analogy`, `review_document`, `build_document`, `trace_document`,
`export_lean`, `import_lean`, `verify_lean`, `lean_roundtrip`, `search_proofs`, `discover`,
`encode_probability`, `decode_probability`, `encode_modal`, `decode_modal`, `compile_time`,
`decode_time`, `compile_passage`, `equivalent`, `decode_passage`, `encode_concepts`,
`decode_concepts`, `reasons`, `compile_text`, `render_text`, `translate`, `suggest`,
`normalize`, `compare`, `review`, `close`, `decode`, `dump_ir`, `encode`, `parse`, `run`,
`serialize`, `verify`

`modellang_core.v1` (11 names)

`API_VERSION`, `SDKError`, `infer`, `check`, `ask`, `select`, `parse`, `close`, `verify`,
`serialize`, `dump_ir`

## Comparison Procedure

Run these commands on the baseline and on each proposed move with the same interpreter,
dependencies, and Lean installation.  Save each run's outputs outside the checkout.

```sh
make setup
out=$(mktemp -d)
.venv/bin/python -m pytest --collect-only -q > "$out/collection.txt"
make coverage
.venv/bin/python -m coverage json -o "$out/coverage.json"
.venv/bin/python - <<'PYTHON' > "$out/exports.txt"
import inspect
import modellang_core
from modellang_core import v1

for module in (modellang_core, v1):
    for name in module.__all__:
        value = getattr(module, name)
        print(module.__name__, name, inspect.signature(value) if callable(value) else value)
PYTHON
make test-meta
PYTHON_DIST_DIR="$out/dist" make check-release
```

1. Compare collected node IDs beginning with `tests/`.  Sort the full IDs, keep duplicates, and use
   UTF-8 with one LF per ID.  The baseline SHA-256 is
   `e4b41020dd7a96366d3220e250953407094bb066cd75b025a97ef38cc02d6524`.  Map only the moved
   behavioral suites back to their original paths.  Account separately for new initializer and
   compatibility tests.  Compare class, method, and parameter IDs.
2. Compare statements and branches for each implementation at its new path.  Review missing lines
   and branches even if rounded totals agree.  Report compatibility coverage separately.
3. Compare both export lists, `v1.API_VERSION` (1), callable signatures, and the imported objects in
   the table.  Check the [shared SDK cases], CLI results, diagnostic locations, and independent
   proof replay before accepting each group.

[shared SDK cases]: ../../spec/sdk-v1-cases.json
[architecture checks]: ../../tests/meta/repository/test_m_architecture.py
[API tests]: ../../tests/meta/repository/test_m_public_api.py
[unit suite inventory]: ../../tests/meta/repository/test_m_python_policy.py
