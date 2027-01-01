<!--
execution-dependencies.md
model/docs/architecture

Copyright © 2027 Dagitali LLC.  All rights reserved.

Execution dependencies and measured behavior before the first extraction.

Maintainer Notes
- Preserve the v0.7.0 snapshot and compare candidates separately.
- Treat proposed paths as destinations until the implementation moves.
-->

# Execution Dependencies

The v0.7.0 tag resolves to `ae7b48b6c626d65385b822e48c3e4776458f4fb4`.  The starting commit
`187defb177fbc8d9d61b24fc4c09141401748649` has the same tree,
`8b2638b74bea33188f5aa5cdfc37e366b3f5cd29`.  This snapshot covers 165 Python modules including
initializers, with 17 at the package root.  See the [source inventory] for current paths.

- [Extraction Map](#extraction-map)
- [Direct Callers](#direct-callers)
- [Cycle Risks](#cycle-risks)
- [Test and Coverage Baseline](#test-and-coverage-baseline)
- [Execution Results](#execution-results)
- [Comparison Procedure](#comparison-procedure)
- [Import Inventory](#import-inventory)
- [Dynamic Targets](#dynamic-targets)
- [Cycle Inventory](#cycle-inventory)
- [Public Bindings](#public-bindings)

## Extraction Map

Read module paths relative to `modellang_core/` and test paths relative to their respective layers.
The import inventory below records the v0.7.0 suites.  The following destinations are proposals.
Split the existing unit cases by responsibility and retain shared integration cases at their current
paths.  Mirror each new package initializer with `test_u_init.py`.

| Source and responsibility | Proposed destination | Proposed unit suite | Existing integration coverage |
| --- | --- | --- | --- |
| `execution.py` — `bind`, `project` | `reasoning/binding.py` | `reasoning/test_u_binding.py` | `reasoning/test_i_execution.py`, `test_i_sdk.py` |
| `execution.py` — `merge`, `temporary` | `language/composition.py` | `language/test_u_composition.py` | `interactive/test_i_repl.py`, `reasoning/test_i_answers.py` |
| `execution.py` — `run`, `execute_commands`, `prove` | `runtime/execution.py` | `runtime/test_u_execution.py` | `test_i_release.py`, `distribution/test_i_packages.py` |
| `execution.py` — `report` and terminal output | `runtime/reporting.py` | `runtime/test_u_reporting.py` | `editor/test_i_document.py`, `test_i_release.py` |
| `presentation.py` — `display_analogy` | `presentation/analogy.py` | `presentation/test_u_analogy.py` | `analogy/test_i_verification.py` |
| `presentation.py` — `explain` | `presentation/explanations.py` | `presentation/test_u_explanations.py` | `reasoning/test_i_answers.py`, `editor/test_i_document.py` |
| `presentation.py` — `format_search` | `presentation/search.py` | `presentation/test_u_search.py` | `logic/proofs/test_i_search.py` |
| `presentation.py` — `lean` | `interop/lean_proofs.py` | `interop/test_u_lean_proofs.py` | `interop/test_i_lean.py` |
| `rendering.py` — atom phrasing | `presentation/rendering.py` | `presentation/test_u_rendering.py` | `interactive/test_i_construct.py`, `test_i_negation.py` |
| `diagnostics.py` — source locations | Evaluate `language/diagnostics.py` | `language/test_u_diagnostics.py` | `test_i_sdk.py`, `editor/test_i_workspace.py` |
| `provenance.py` — manifests and sources | Evaluate `language/provenance.py` | `language/test_u_provenance.py` | `verification/test_i_certificates.py`, `storage/test_i_database.py` |
| `math/information.py` and `math/probability.py` — shared operations | Shared leaf under `math/` after identifying the common operations | Mirror the chosen stem in `math/` | `math/test_i_information.py`, `math/test_i_probability.py` |

Extract composition before binding.  Route SDK and shell questions through binding without loading
reports.  Leave `reasoning/execution.py` in charge of individual inference requests.  Preserve the
public `modellang_core.run` binding to the program runner.  Keep reporting below the runner so that
reports never call back into execution.  The Horn engine imports rendering, so the presentation
initializer must not load explanation or proof services.  Keep general errors shared and leave
provenance at the root if moving it introduces a cycle.

For the subsequent client work, move domain handlers out of the engines before moving their helpers.
Preserve the current domain integration suites and add a mirrored CLI unit suite for each extracted
handler.

| Source and responsibility | Proposed destination | Proposed unit suite | Existing integration coverage |
| --- | --- | --- | --- |
| `commands.py` — `file_operations`, `parse_arguments` | `cli/arguments.py` | `cli/test_u_arguments.py` | `test_i_release.py` |
| `commands.py` — `run_report` | `cli/reporting.py` | `cli/test_u_reporting.py` | `cli/test_i_main.py` and domain suites |
| `protocol.py` — `command` | `cli/sdk.py` | `cli/test_u_sdk.py` | `test_i_sdk.py` |
| `protocol.py` — `dispatch`, `serve`, and validation | `sdk/protocol.py` | `sdk/test_u_protocol.py` | `test_i_sdk_transport.py` |
| `client_requests.py` — SDK input and errors | `sdk/requests.py` | `sdk/test_u_requests.py` | `test_i_sdk.py`, `reasoning/test_i_routing.py` |
| `contracts.py` — SDK-specific records | `sdk/contracts.py` | `sdk/test_u_contracts.py` | `test_i_sdk.py`, `reasoning/test_i_evidence.py` |

Keep `v1.py` public and preserve documented `modellang_core.contracts` imports.  Extract engine
types, expression validation, and shared error handling before grouping SDK services.  Keep
`__init__.py`, `__main__.py`, `version.py`, `kernel.py`, `lexical.py`, `numeric_syntax.py`, and
`parsing.py` at the root.

## Direct Callers

These are in-package importers, including deferred, registry, and type-only references.  They
identify files to review even when a particular function is never called during startup.

| Root module | Direct importers | Lines covered | Branches covered |
| --- | --- | ---: | ---: |
| `client_requests.py` | `cli.reasoning`, `reasoning.execution`, `reasoning.routing`, `v1` | 31/31 | 8/8 |
| `commands.py` | `cli.causal`, `cli.reasoning`, `cli.selftest`, `cli.si`, `logic.fuzzy`, `logic.truth_tables`, `math.category`, `math.information`, `natural_language.modal`, `protocol`, `science.astronomy`, `science.biology`, `science.chemistry`, `science.geology`, `science.meteorology`, `science.physics`, `tech.computer_science` | 29/29 | 4/4 |
| `contracts.py` | `cli.reasoning`, `client_requests`, `logic.fuzzy`, `math.probability`, `reasoning.evidence`, `reasoning.execution`, `reasoning.routing`, `v1` | 41/41 | 0/0 |
| `diagnostics.py` | `cli.main`, `client_requests`, `editor.document`, `language.loading`, `language.resolution`, `natural_language.translation`, `ontology.identity`, `ontology.vocabulary` | 79/79 | 39/40 |
| `execution.py` | `modellang_core`, `cli.main`, `distribution.packages`, `editor.document`, `interactive.repl`, `reasoning.execution` | 217/218 | 117/120 |
| `presentation.py` | `cli.analogy`, `cli.search`, `cli.verification`, `editor.document`, `execution`, `reasoning.answers` | 125/125 | 52/52 |
| `protocol.py` | `cli.registry` | 61/61 | 22/22 |
| `provenance.py` | `cli.verification`, `interactive.construct`, `storage.database`, `verification.certificates` | 34/34 | 12/12 |
| `rendering.py` | `execution`, `interactive.construct`, `interactive.explorer`, `logic.horn`, `logic.proofs.prover`, `logic.proofs.search`, `natural_language.basic`, `natural_language.lexicon`, `natural_language.passages`, `presentation`, `reasoning.answers`, `science.biology` | 39/39 | 18/18 |

## Cycle Risks

Initialization is acyclic.  The runtime graph includes deferred edges and has two cyclic components.
The 33-module component connects validation, domain readers, package loading, and the root runner.
In particular, `distribution.packages` loads `execution.run` locally.  `math.information` and
`math.probability` import each other inside this component.  Removing that pair alone may leave
longer cycles.  The five-module component connects CLI startup and the REPL.  The registry selects
the shell dynamically and the shell imports the registry.

Compare each change with the [cycle edge baseline].  Retire only edges actually removed.  Inspect
newly closed paths even if the number of components stays constant.  The inventory counts 546 eager,
145 deferred, 28 dynamic, and 54 type-only internal importer–target pairs.  Counts are distinct
within each column.  Multiple commands can select the same module.  The 31 command selectors and
three external self-test imports appear under Dynamic Targets.  The cycle analysis also accounts for
implicit package initialization and excludes type-only edges.

## Test and Coverage Baseline

On macOS arm64 with Python 3.13.15, pytest 9.2.0 collected 4,243 items and all passed under
`make coverage`.  The default suites exclude installed-client tests.

| Layer | Files with tests | Items |
| --- | ---: | ---: |
| Unit | 165 | 1,159 |
| Integration | 107 | 1,619 |
| Meta | 12 | 1,465 |

The SHA-256 of sorted UTF-8 node IDs, each followed by one LF, was
`9883979a38bd01fe537802edb63c3414d2cd6ea4d4f208cd2e06bb04c3fbbc6d`.  Statement coverage was
16,119/16,227 (99.33%).  Branch coverage was 6,864/7,010 (97.92%).  Combined coverage was 98.91%,
displayed as 99%, with 108 missed statements, 144 partial branches, and 146 missed exits.

## Execution Results

The root exports 44 names and SDK v1 exports 11.  Verify `run` on the root and `SDKError` on v1
after their implementations move.  Compare the exact [public bindings](#public-bindings) including
lazy exports before accepting a change of origin.

The [execution snapshot] records the requests and full JSON Lines responses for the [25 SDK cases]
in order, including 17 successful results and eight errors.  It also records arguments, input, exit
status, stdout, and stderr for 13 CLI probes.  Checkout paths use `<ROOT>`.  Compare on the same
platform because OS errors and separators can differ.

| Probe | Observed behavior | Exit |
| --- | --- | ---: |
| Signed and propositional proofs, modus tollens explanation | Named support and ordered proof text | 0 |
| Legacy converse, explicitly denied circle | Two UNKNOWN results, then DISPROVED in the separate denial probe | 1 |
| Project squares | ANSWERED with one row, Tile | 0 |
| Malformed stdin | JSON MODEL_ERROR at 1:1 and text E001 at 4:5 on stderr | 2 |
| Sunny, necessarily Sunny | UNKNOWN and REFUTED respectively | 1 |
| Probability one, fuzzy membership one | PROVED in each respective engine | 0 |
| Probability one implies Sunny | ENGINE_MISMATCH | 2 |

`make conformance` checked 316 grammar productions, 101 compatibility examples, 40 conformance
cases, and 25 SDK cases.  The compatibility examples yielded 339 PROVED, 3 REFUTED, 5 UNKNOWN, and 1
VERIFIED verdict.  Both saved certificates passed independent `python -IS` replay and source-bound
verification.  The snapshot includes their embedded payload checksums and both verification streams.
Squares verified one Horn claim and deductions verified four claims.

## Comparison Procedure

Run from the repository root in the quality environment.  Keep the original report and JSON fixture
unchanged.  Save a separate collection from the tag before comparing renamed suites.  Translate only
planned path changes and account separately for new tests.  Review each changed public binding,
support label, diagnostic, or stream before accepting an extraction.

```sh
out=$(mktemp -d)
python -m tools.core_boundaries > "$out/imports.md"
sed -n '/^## Import Inventory$/,$p' docs/architecture/execution-dependencies.md |
    sed '/^\[execution snapshot\]:/,$d' | sed '$d' > "$out/original.md"
diff -u "$out/original.md" "$out/imports.md"
python -m tools.core_boundaries --behavior > "$out/execution.json"
diff -u spec/execution-baseline.json "$out/execution.json"
python -m pytest --collect-only -q > "$out/collection.txt"
python - "$out" <<'PYTHON'
import hashlib
from pathlib import Path
import sys

directory = Path(sys.argv[1])
lines = (directory / 'collection.txt').read_text(encoding='utf-8').splitlines()
ids = sorted(line for line in lines if '::' in line)
data = ''.join(item + '\n' for item in ids).encode()
(directory / 'nodes.txt').write_bytes(data)
print(len(ids), hashlib.sha256(data).hexdigest())
PYTHON
make conformance
make docs
make check
COVERAGE_FILE="$out/.coverage" make coverage
COVERAGE_FILE="$out/.coverage" python -m coverage json -o "$out/coverage.json"
make check-release PYTHON_DIST_DIR="$out/dist"
```

## Import Inventory

| Module | Eager | Deferred | Dynamic | Type checking | Unit | Integration |
| --- | --- | --- | --- | --- | --- | --- |
| `modellang_core` | `analogy`, `documents.review`, `documents.tracing`, `execution`, `interactive.construct`, `interactive.explorer`, `interop.lean`, `language.syntax`, `logic.horn`, `logic.proofs.search`, `natural_language.basic`, `natural_language.concepts`, `natural_language.modal`, `natural_language.passages`, `natural_language.probability`, `natural_language.time`, `natural_language.translation` | `discovery.analysis`, `interactive.repl`, `storage.database` | — | `discovery.analysis`, `interactive.repl`, `storage.database` | `test_u_init.py` | — |
| `__main__` | `cli.main` | — | — | — | `test_u_main.py` | — |
| `analogy` | `analogy.suggestion`, `analogy.transfer`, `analogy.verification` | — | — | — | `analogy/test_u_init.py` | — |
| `analogy.mapping` | `analogy.theory`, `kernel` | — | — | — | `analogy/test_u_mapping.py` | `analogy/test_i_mapping.py` |
| `analogy.suggestion` | `analogy.mapping`, `analogy.theory`, `kernel` | — | — | — | `analogy/test_u_suggestion.py` | `analogy/test_i_suggestion.py` |
| `analogy.theory` | `kernel`, `language.records`, `language.source`, `logic.formulas`, `logic.horn` | `language.loading`, `language.validation`, `logic.proofs.prover` | — | — | `analogy/test_u_theory.py` | `analogy/test_i_theory.py` |
| `analogy.transfer` | `analogy.mapping`, `analogy.verification`, `kernel` | `language.validation`, `logic.proofs.search` | — | — | `analogy/test_u_transfer.py` | `analogy/test_i_transfer.py` |
| `analogy.verification` | `analogy.mapping`, `analogy.theory`, `kernel`, `language.source`, `logic.horn` | `language.validation`, `logic.proofs.search` | — | `logic.proofs.prover` | `analogy/test_u_verification.py` | `analogy/test_i_verification.py` |
| `cli` | `cli.main` | — | — | — | `cli/test_u_init.py` | — |
| `cli.analogy` | `analogy`, `analogy.mapping`, `analogy.verification`, `kernel`, `presentation` | — | — | — | `cli/test_u_analogy.py` | `analogy/test_i_verification.py` |
| `cli.arguments` | `cli.help`, `cli.registry` | — | — | — | `cli/test_u_arguments.py` | `test_i_release.py` |
| `cli.causal` | `commands`, `math.causal` | `language.validation` | — | — | `cli/test_u_causal.py` | `math/test_i_causal.py` |
| `cli.database` | `storage.database` | `storage.benchmark` | — | — | `cli/test_u_database.py` | `storage/test_i_database.py` |
| `cli.discovery` | `discovery.analysis` | — | — | — | `cli/test_u_discovery.py` | `cli/test_i_discovery.py` |
| `cli.documents` | `documents.review`, `documents.tracing` | — | — | — | `cli/test_u_documents.py` | `cli/test_i_documents.py` |
| `cli.help` | — | — | — | — | `cli/test_u_help.py` | `test_i_release.py` |
| `cli.main` | `cli.arguments`, `cli.help`, `cli.registry`, `diagnostics`, `execution`, `language.syntax`, `natural_language.basic`, `version` | `cli.verification`, `distribution.packages`, `editor.server`, `interop.exchange`, `interop.graphview`, `interop.structured`, `natural_language.concepts`, `natural_language.passages`, `natural_language.time`, `natural_language.translation`, `ontology.standard_library` | — | — | `cli/test_u_main.py` | `cli/test_i_main.py` |
| `cli.reasoning` | `client_requests`, `commands`, `contracts`, `reasoning.evidence`, `reasoning.execution`, `reasoning.routing` | — | — | — | `cli/test_u_reasoning.py` | `reasoning/test_i_execution.py` |
| `cli.registry` | — | — | `cli.analogy`, `cli.causal`, `cli.database`, `cli.discovery`, `cli.documents`, `cli.reasoning`, `cli.search`, `cli.selftest`, `cli.si`, `interactive.construct`, `interactive.explorer`, `interactive.repl`, `interop.lean`, `logic.fuzzy`, `logic.truth_tables`, `math.category`, `math.information`, `natural_language.modal`, `natural_language.passages`, `natural_language.probability`, `protocol`, `science.astronomy`, `science.biology`, `science.chemistry`, `science.geology`, `science.meteorology`, `science.physics`, `tech.computer_science` | — | `cli/test_u_registry.py` | `cli/test_i_main.py` |
| `cli.search` | `logic.proofs.search`, `presentation` | — | — | — | `cli/test_u_search.py` | `logic/proofs/test_i_search.py` |
| `cli.selftest` | `commands` | `reasoning.execution`, `reasoning.routing`, `science.si`, `v1` | — | — | `cli/test_u_selftest.py` | `cli/test_i_main.py` |
| `cli.si` | `commands`, `science.si` | — | — | — | `cli/test_u_si.py` | `science/test_i_si.py` |
| `cli.verification` | `kernel`, `language.records`, `language.serialization`, `language.source`, `language.validation`, `provenance`, `verification.certificates`, `verification.serialization` | `interop.lean`, `logic.arguments`, `logic.truth_tables`, `presentation` | — | — | `cli/test_u_verification.py` | `verification/test_i_certificates.py` |
| `client_requests` | `contracts`, `diagnostics` | — | — | — | `test_u_client_requests.py` | — |
| `commands` | — | — | — | — | `test_u_commands.py` | — |
| `contracts` | — | — | — | — | `test_u_contracts.py` | — |
| `diagnostics` | — | — | — | — | `test_u_diagnostics.py` | — |
| `discovery` | — | — | — | — | `discovery/test_u_init.py` | — |
| `discovery.analysis` | `discovery.observations`, `discovery.verification`, `language.records`, `math.sequences` | `language.syntax`, `language.validation`, `logic.proofs.prover` | — | `logic.horn` | `discovery/test_u_analysis.py` | `discovery/test_i_analysis.py` |
| `discovery.conjectures` | `language.source`, `lexical`, `logic.formulas`, `math.sequences` | — | — | `language.records`, `logic.horn` | `discovery/test_u_conjectures.py` | `discovery/test_i_conjectures.py` |
| `discovery.observations` | — | — | — | `logic.horn` | `discovery/test_u_observations.py` | `discovery/test_i_observations.py` |
| `discovery.verification` | — | — | — | `logic.horn`, `logic.proofs.prover` | `discovery/test_u_verification.py` | `discovery/test_i_verification.py` |
| `distribution` | — | — | — | — | `distribution/test_u_init.py` | — |
| `distribution.packages` | `distribution.resolver`, `distribution.storage`, `distribution.trust`, `kernel`, `logic.horn`, `ontology`, `ontology.standard_library` | `execution`, `language.records`, `language.serialization`, `language.validation`, `ontology.identity`, `ontology.vocabulary` | — | `language.records` | `distribution/test_u_packages.py` | `distribution/test_i_packages.py` |
| `distribution.resolver` | `kernel` | `language.module_syntax` | — | — | `distribution/test_u_resolver.py` | `distribution/test_i_resolver.py` |
| `distribution.storage` | `distribution.resolver`, `kernel` | — | — | — | `distribution/test_u_storage.py` | `distribution/test_i_storage.py` |
| `distribution.trust` | `kernel` | — | — | `distribution.resolver` | `distribution/test_u_trust.py` | `distribution/test_i_trust.py` |
| `documents` | — | — | — | — | `documents/test_u_init.py` | — |
| `documents.citation` | `kernel`, `language.source`, `lexical` | — | — | — | `documents/test_u_citation.py` | `documents/test_i_citation.py` |
| `documents.extraction` | `kernel`, `natural_language.passages` | — | — | — | `documents/test_u_extraction.py` | `documents/test_i_extraction.py` |
| `documents.review` | `documents.citation`, `documents.extraction`, `kernel` | `language.validation` | — | — | `documents/test_u_review.py` | `documents/test_i_review.py` |
| `documents.tracing` | `documents.citation`, `documents.extraction`, `kernel` | `language.validation` | — | — | `documents/test_u_tracing.py` | `documents/test_i_tracing.py` |
| `editor` | — | — | — | — | `editor/test_u_init.py` | — |
| `editor.document` | `diagnostics`, `editor.positions`, `execution`, `language.loading`, `language.source`, `language.validation`, `lexical`, `ontology`, `ontology.standard_library` | `distribution.packages`, `presentation`, `verification.certificates` | — | — | `editor/test_u_document.py` | `editor/test_i_document.py` |
| `editor.positions` | `ontology` | — | — | — | `editor/test_u_positions.py` | `editor/test_i_positions.py` |
| `editor.server` | `editor.document`, `editor.positions`, `editor.workbench`, `editor.workspace`, `lexical`, `version` | — | — | — | `editor/test_u_server.py` | `editor/test_i_server.py` |
| `editor.workbench` | `interactive.construct`, `interactive.explorer`, `kernel` | — | — | `editor.document` | `editor/test_u_workbench.py` | `editor/test_i_workbench.py` |
| `editor.workspace` | `editor.document`, `editor.positions`, `language.syntax`, `lexical`, `ontology`, `ontology.standard_library`, `ontology.vocabulary` | `distribution.packages`, `math.probability`, `ontology.concepts` | — | — | `editor/test_u_workspace.py` | `editor/test_i_workspace.py` |
| `execution` | `kernel`, `language.source`, `language.validation`, `logic.horn`, `presentation`, `rendering` | `logic.proofs.search`, `logic.proofs.strategies`, `presentation` | — | `logic.proofs.prover` | `test_u_execution.py` | — |
| `interactive` | — | — | — | — | `interactive/test_u_init.py` | — |
| `interactive.construct` | `kernel`, `language.validation`, `logic.horn`, `provenance`, `rendering`, `verification.certificates`, `verification.horn` | `interactive.repl_help` | — | — | `interactive/test_u_construct.py` | `interactive/test_i_construct.py` |
| `interactive.discourse` | `kernel`, `lexical`, `natural_language.conversation`, `natural_language.lexicon`, `natural_language.passages`, `ontology.vocabulary` | `science.biology` | — | `logic.horn` | `interactive/test_u_discourse.py` | `interactive/test_i_discourse.py` |
| `interactive.explorer` | `analogy.theory`, `language.loading`, `language.source`, `language.validation`, `logic.horn`, `logic.proofs.search`, `rendering` | — | — | — | `interactive/test_u_explorer.py` | `interactive/test_i_explorer.py` |
| `interactive.repl` | `execution`, `interactive.construct`, `interactive.discourse`, `interactive.repl_help`, `kernel`, `language.serialization`, `language.validation`, `logic.horn`, `logic.learning`, `logic.revision`, `reasoning.answers` | `cli.reasoning`, `cli.registry`, `execution`, `interactive.explorer`, `natural_language.modal`, `ontology`, `ontology.standard_library`, `science.biology`, `science.chemistry`, `science.physics`, `science.si` | — | — | `interactive/test_u_repl.py` | `interactive/test_i_repl.py` |
| `interactive.repl_help` | — | — | — | — | `interactive/test_u_repl_help.py` | `interactive/test_i_repl_help.py` |
| `interop` | — | — | — | — | `interop/test_u_init.py` | — |
| `interop.exchange` | `interop.toon`, `interop.vocabularies`, `language.syntax`, `language.validation`, `logic.horn`, `ontology.identity` | — | — | — | `interop/test_u_exchange.py` | `interop/test_i_exchange.py` |
| `interop.graphview` | `interop.exchange` | — | — | — | `interop/test_u_graphview.py` | `interop/test_i_graphview.py` |
| `interop.lean` | `kernel`, `language.records`, `language.source`, `language.validation`, `lexical`, `parsing` | — | — | — | `interop/test_u_lean.py` | `interop/test_i_lean.py` |
| `interop.structured` | `language.records`, `language.validation`, `lexical`, `ontology.identity` | — | — | — | `interop/test_u_structured.py` | `interop/test_i_structured.py` |
| `interop.toon` | `ontology.identity` | — | — | — | `interop/test_u_toon.py` | `interop/test_i_toon.py` |
| `interop.vocabularies` | — | — | — | — | `interop/test_u_vocabularies.py` | `interop/test_i_vocabularies.py` |
| `kernel` | — | — | — | — | `test_u_kernel.py` | — |
| `language` | — | — | — | — | `language/test_u_init.py` | — |
| `language.constraints` | `language.records`, `language.source`, `logic.horn` | `logic.spatial`, `ontology.concepts`, `science.biology`, `science.geology` | — | — | `language/test_u_constraints.py` | `language/test_i_syntax.py` |
| `language.declarations` | `language.domains`, `language.records`, `language.signatures`, `language.source`, `lexical`, `logic.formulas`, `math.symbolic`, `ontology.labels` | `logic.proofs.strategies`, `ontology.concepts` | — | — | `language/test_u_declarations.py` | `language/test_i_syntax.py` |
| `language.domains` | `language.records`, `language.source` | `logic.contexts`, `logic.spatial`, `logic.temporal`, `math.algebra`, `math.category`, `math.expressions.validation`, `science.astronomy`, `science.biology`, `science.chemistry`, `science.geology`, `science.meteorology`, `science.physics`, `tech.computer_science` | — | — | `language/test_u_domains.py` | `language/test_i_syntax.py` |
| `language.loading` | `diagnostics`, `language.declarations`, `language.module_syntax`, `language.records`, `language.source`, `lexical`, `ontology`, `ontology.standard_library` | `distribution.packages` | — | — | `language/test_u_loading.py` | `language/test_i_resolution.py` |
| `language.module_syntax` | `language.native`, `language.records`, `language.source`, `lexical`, `logic.formulas`, `math.expressions.parser`, `numeric_syntax` | `logic.frames` | — | — | `language/test_u_module_syntax.py` | `language/test_i_resolution.py` |
| `language.native` | `language.records`, `language.serialization`, `language.source`, `lexical`, `logic.horn` | `ontology.concepts` | — | — | `language/test_u_native.py` | `language/test_i_syntax.py` |
| `language.records` | `language.results`, `language.serialization`, `language.source`, `lexical`, `logic.horn`, `ontology.labels` | — | — | — | `language/test_u_records.py` | `language/test_i_syntax.py` |
| `language.resolution` | `diagnostics`, `language.constraints`, `language.loading`, `language.module_syntax`, `language.native`, `language.records`, `language.results`, `language.source`, `lexical`, `logic.formulas`, `logic.horn` | `analogy.verification`, `discovery.conjectures`, `documents.citation`, `logic.frames`, `logic.fuzzy`, `logic.modal`, `logic.temporal`, `math.induction`, `math.probability`, `natural_language.probability`, `ontology.identity`, `science.biology`, `verification.horn` | — | — | `language/test_u_resolution.py` | `language/test_i_resolution.py` |
| `language.results` | — | — | — | `math.category`, `science.meteorology`, `science.physics`, `tech.computer_science` | `language/test_u_results.py` | `language/test_i_syntax.py` |
| `language.serialization` | `lexical`, `logic.horn` | `logic.horn` | — | — | `language/test_u_serialization.py` | `language/test_i_syntax.py` |
| `language.signatures` | `language.records`, `language.source`, `logic.formulas` | — | — | — | `language/test_u_signatures.py` | `language/test_i_syntax.py` |
| `language.source` | `lexical` | `logic.horn` | — | `logic.horn` | `language/test_u_source.py` | `language/test_i_syntax.py` |
| `language.syntax` | `language.native`, `language.records`, `language.results`, `language.serialization`, `language.source`, `lexical`, `logic.horn` | `language.resolution` | — | — | `language/test_u_syntax.py` | `language/test_i_syntax.py` |
| `language.validation` | `language.constraints`, `language.records`, `language.source`, `language.syntax`, `logic.horn`, `logic.proofs.prover` | — | — | — | `language/test_u_validation.py` | `language/test_i_syntax.py` |
| `lexical` | — | — | — | — | `test_u_lexical.py` | — |
| `logic` | — | — | — | — | `logic/test_u_init.py` | — |
| `logic.arguments` | `language.records`, `logic.truth_tables` | — | — | — | `logic/test_u_arguments.py` | `logic/test_i_arguments.py` |
| `logic.contexts` | `language.source`, `lexical`, `logic.proofs.solver`, `parsing` | — | — | — | `logic/test_u_contexts.py` | `logic/test_i_contexts.py` |
| `logic.formulas` | `language.source`, `lexical`, `parsing` | `math.expressions` | — | `language.records` | `logic/test_u_formulas.py` | `logic/test_i_formulas.py` |
| `logic.frames` | `kernel`, `language.source`, `lexical`, `logic.temporal`, `parsing` | — | — | `language.records` | `logic/test_u_frames.py` | `logic/test_i_frames.py` |
| `logic.fuzzy` | `commands`, `contracts`, `kernel`, `language.source`, `lexical`, `numeric_syntax` | `language.validation` | — | `logic.horn` | `logic/test_u_fuzzy.py` | `logic/test_i_fuzzy.py` |
| `logic.horn` | `lexical`, `rendering` | — | — | — | `logic/test_u_horn.py` | `logic/test_i_horn.py` |
| `logic.inference` | `logic.horn` | — | — | — | `logic/test_u_inference.py` | `logic/test_i_inference.py` |
| `logic.learning` | `kernel`, `language.serialization`, `language.source`, `logic.horn` | — | — | — | `logic/test_u_learning.py` | `logic/test_i_learning.py` |
| `logic.modal` | `kernel`, `lexical`, `logic.frames`, `logic.proofs.solver`, `numeric_syntax`, `parsing` | — | — | — | `logic/test_u_modal.py` | `logic/test_i_modal.py` |
| `logic.proofs` | — | — | — | — | `logic/proofs/test_u_init.py` | — |
| `logic.proofs.prover` | `language.source`, `logic.horn`, `logic.proofs.solver`, `math.symbolic`, `rendering` | `logic.proofs.strategies`, `math.expressions.evaluation` | — | `language.records`, `logic.proofs.strategies` | `logic/proofs/test_u_prover.py` | `logic/proofs/test_i_prover.py` |
| `logic.proofs.search` | `logic.horn`, `logic.proofs.prover`, `logic.proofs.solver`, `rendering` | `language.validation`, `logic.proofs.strategies` | — | — | `logic/proofs/test_u_search.py` | `logic/proofs/test_i_search.py` |
| `logic.proofs.solver` | — | — | — | — | `logic/proofs/test_u_solver.py` | `logic/proofs/test_i_solver.py` |
| `logic.proofs.strategies` | `kernel`, `language.source`, `math.expressions` | `math.expressions.evaluation` | — | `language.records` | `logic/proofs/test_u_strategies.py` | `logic/proofs/test_i_strategies.py` |
| `logic.revision` | `kernel`, `language.serialization`, `language.source`, `logic.horn`, `logic.learning` | `language.validation`, `logic.proofs.search` | — | — | `logic/test_u_revision.py` | `logic/test_i_revision.py` |
| `logic.spatial` | `language.records`, `language.source`, `logic.horn` | — | — | `language.records` | `logic/test_u_spatial.py` | `logic/test_i_spatial.py` |
| `logic.temporal` | `language.source`, `lexical`, `logic.proofs.solver` | `language.constraints`, `logic.horn`, `logic.proofs.prover` | — | `language.records`, `logic.horn` | `logic/test_u_temporal.py` | `logic/test_i_temporal.py` |
| `logic.truth_tables` | `commands`, `language.records`, `language.validation`, `logic.formulas` | — | — | — | `logic/test_u_truth_tables.py` | `logic/test_i_truth_tables.py` |
| `math` | — | — | — | — | `math/test_u_init.py` | — |
| `math.algebra` | `kernel`, `language.source`, `lexical`, `math.expressions.parser`, `parsing` | — | — | `language.records` | `math/test_u_algebra.py` | — |
| `math.category` | `commands`, `kernel`, `language.source`, `lexical`, `ontology` | `language.validation` | — | `language.records`, `logic.horn` | `math/test_u_category.py` | `math/test_i_category.py` |
| `math.causal` | `kernel`, `language.source`, `lexical`, `numeric_syntax` | — | — | `logic.horn` | `math/test_u_causal.py` | `math/test_i_causal.py` |
| `math.expressions` | `math.expressions.parser` | — | — | — | `math/expressions/test_u_init.py` | — |
| `math.expressions.evaluation` | `kernel`, `math.expressions.parser`, `math.expressions.structures`, `math.integers`, `parsing` | — | — | — | `math/expressions/test_u_evaluation.py` | — |
| `math.expressions.parser` | `kernel`, `lexical`, `math.integers`, `parsing` | — | — | `language.records` | `math/expressions/test_u_parser.py` | — |
| `math.expressions.structures` | `kernel` | — | — | — | `math/expressions/test_u_structures.py` | — |
| `math.expressions.validation` | `kernel`, `language.source`, `lexical`, `math.expressions.evaluation`, `math.expressions.parser`, `math.expressions.structures`, `math.integers`, `numeric_syntax` | — | — | `language.records` | `math/expressions/test_u_validation.py` | — |
| `math.induction` | `kernel`, `lexical`, `math.sequences` | — | — | — | `math/test_u_induction.py` | `math/test_i_induction.py` |
| `math.information` | `commands`, `kernel`, `language.source`, `lexical`, `numeric_syntax` | `language.validation`, `math.probability`, `numeric_syntax` | — | `logic.horn`, `math.probability` | `math/test_u_information.py` | `math/test_i_information.py` |
| `math.integers` | — | — | — | — | `math/test_u_integers.py` | `math/test_i_integers.py` |
| `math.probability` | `contracts`, `kernel`, `language.source`, `lexical`, `logic.modal`, `math.information`, `numeric_syntax` | `math.causal`, `math.information` | — | `language.records` | `math/test_u_probability.py` | `math/test_i_probability.py` |
| `math.sequences` | — | — | — | — | `math/test_u_sequences.py` | `math/test_i_sequences.py` |
| `math.symbolic` | `lexical` | — | — | — | `math/test_u_symbolic.py` | `math/test_i_symbolic.py` |
| `natural_language` | — | — | — | — | `natural_language/test_u_init.py` | — |
| `natural_language.basic` | `language.syntax`, `lexical`, `logic.horn`, `rendering` | `natural_language.passages` | — | — | `natural_language/test_u_basic.py` | `natural_language/test_i_basic.py` |
| `natural_language.concepts` | `language.syntax`, `language.validation`, `lexical`, `logic.horn`, `natural_language.translation`, `ontology.concepts` | — | — | — | `natural_language/test_u_concepts.py` | `natural_language/test_i_concepts.py` |
| `natural_language.conversation` | `lexical`, `natural_language.passages` | — | — | — | `natural_language/test_u_conversation.py` | `natural_language/test_i_conversation.py` |
| `natural_language.lexicon` | `lexical`, `ontology`, `ontology.vocabulary`, `rendering` | — | — | `language.records` | `natural_language/test_u_lexicon.py` | `natural_language/test_i_lexicon.py` |
| `natural_language.modal` | `commands`, `kernel`, `language.syntax`, `lexical`, `logic.frames` | `logic.modal` | — | `logic.horn` | `natural_language/test_u_modal.py` | `natural_language/test_i_modal.py` |
| `natural_language.passages` | `language.syntax`, `language.validation`, `lexical`, `logic.proofs.prover`, `math.symbolic`, `rendering` | `natural_language.time` | — | — | `natural_language/test_u_passages.py` | `natural_language/test_i_passages.py` |
| `natural_language.probability` | `kernel`, `language.source`, `language.syntax`, `lexical`, `numeric_syntax` | `math.probability` | — | — | `natural_language/test_u_probability.py` | `natural_language/test_i_probability.py` |
| `natural_language.semantics` | `natural_language.lexicon`, `ontology.vocabulary` | — | — | — | `natural_language/test_u_semantics.py` | `natural_language/test_i_semantics.py` |
| `natural_language.time` | `language.source`, `language.syntax`, `lexical`, `logic.temporal` | — | — | — | `natural_language/test_u_time.py` | `natural_language/test_i_time.py` |
| `natural_language.translation` | `language.source`, `language.syntax`, `language.validation`, `lexical`, `logic.proofs.prover`, `natural_language.lexicon`, `natural_language.semantics`, `ontology.vocabulary` | `diagnostics` | — | `language.records`, `logic.horn` | `natural_language/test_u_translation.py` | `natural_language/test_i_translation.py` |
| `numeric_syntax` | `kernel`, `parsing` | — | — | — | `test_u_numeric_syntax.py` | — |
| `ontology` | — | — | — | — | `ontology/test_u_init.py` | — |
| `ontology.concepts` | `language.records`, `language.source`, `lexical`, `logic.horn` | `language.records` | — | `language.records` | `ontology/test_u_concepts.py` | `ontology/test_i_concepts.py` |
| `ontology.identity` | `diagnostics`, `language.records`, `language.source`, `lexical`, `logic.horn` | — | — | `language.records` | `ontology/test_u_identity.py` | `ontology/test_i_identity.py` |
| `ontology.labels` | `language.source`, `lexical`, `ontology`, `ontology.standard_library` | — | — | — | `ontology/test_u_labels.py` | `ontology/test_i_labels.py` |
| `ontology.standard_library` | `language.source`, `lexical`, `ontology` | — | — | — | `ontology/test_u_standard_library.py` | `ontology/test_i_standard_library.py` |
| `ontology.vocabulary` | `diagnostics`, `language.records`, `language.syntax`, `ontology.labels` | — | — | — | `ontology/test_u_vocabulary.py` | `ontology/test_i_vocabulary.py` |
| `parsing` | — | — | — | — | `test_u_parsing.py` | — |
| `presentation` | `rendering` | — | — | — | `test_u_presentation.py` | — |
| `protocol` | `commands`, `v1` | — | — | — | `test_u_protocol.py` | — |
| `provenance` | `language.records`, `language.source`, `logic.horn` | — | — | `language.records` | `test_u_provenance.py` | — |
| `reasoning` | — | — | — | — | `reasoning/test_u_init.py` | — |
| `reasoning.answers` | `logic.horn`, `presentation`, `rendering`, `verification.certificates` | `logic.horn`, `logic.learning`, `logic.proofs.prover`, `logic.proofs.search` | — | — | `reasoning/test_u_answers.py` | `reasoning/test_i_answers.py` |
| `reasoning.evidence` | `contracts` | — | — | — | `reasoning/test_u_evidence.py` | `reasoning/test_i_evidence.py` |
| `reasoning.execution` | `client_requests`, `contracts`, `execution`, `language.records`, `language.validation`, `logic.formulas`, `logic.fuzzy`, `logic.modal`, `math.probability`, `reasoning.answers`, `reasoning.evidence`, `reasoning.routing` | — | — | — | `reasoning/test_u_execution.py` | `reasoning/test_i_execution.py` |
| `reasoning.routing` | `client_requests`, `contracts`, `lexical`, `numeric_syntax` | — | — | — | `reasoning/test_u_routing.py` | `reasoning/test_i_routing.py` |
| `rendering` | — | — | — | — | `test_u_rendering.py` | — |
| `science` | — | — | — | — | `science/test_u_init.py` | — |
| `science.astronomy` | `commands`, `kernel`, `language.records`, `language.source`, `lexical`, `logic.horn`, `ontology`, `science.si` | `language.validation` | — | `language.records` | `science/test_u_astronomy.py` | `science/test_i_astronomy.py` |
| `science.biology` | `commands`, `kernel`, `language.records`, `language.source`, `lexical`, `logic.horn`, `ontology`, `rendering` | `language.validation` | — | `language.records` | `science/test_u_biology.py` | `science/test_i_biology.py` |
| `science.chemistry` | `commands`, `language.source`, `lexical`, `ontology`, `science.si` | — | — | `language.records` | `science/test_u_chemistry.py` | `science/test_i_chemistry.py` |
| `science.geology` | `commands`, `kernel`, `language.records`, `language.source`, `lexical`, `logic.horn`, `ontology`, `science.si` | `language.validation` | — | `language.records` | `science/test_u_geology.py` | `science/test_i_geology.py` |
| `science.meteorology` | `commands`, `kernel`, `language.source`, `lexical`, `ontology`, `science.si` | `language.validation` | — | `language.records`, `logic.horn` | `science/test_u_meteorology.py` | `science/test_i_meteorology.py` |
| `science.physics` | `commands`, `language.source`, `science.si` | — | — | — | `science/test_u_physics.py` | `science/test_i_physics.py` |
| `science.si` | — | — | — | — | `science/test_u_si.py` | `science/test_i_si.py` |
| `storage` | — | — | — | — | `storage/test_u_init.py` | — |
| `storage.benchmark` | `kernel`, `storage.database` | — | — | — | `storage/test_u_benchmark.py` | `storage/test_i_benchmark.py` |
| `storage.database` | `kernel`, `language.constraints`, `language.syntax`, `logic.horn`, `logic.inference`, `provenance`, `storage.revision` | `discovery.analysis`, `logic.modal`, `logic.proofs.prover`, `logic.proofs.search`, `math.probability`, `storage.migration`, `storage.query` | — | — | `storage/test_u_database.py` | `storage/test_i_database.py` |
| `storage.limits` | `kernel` | — | — | — | `storage/test_u_limits.py` | `storage/test_i_limits.py` |
| `storage.migration` | `kernel`, `logic.horn`, `logic.inference`, `storage.revision` | — | — | — | `storage/test_u_migration.py` | `storage/test_i_migration.py` |
| `storage.query` | `kernel`, `language.source`, `lexical`, `logic.horn`, `storage.limits` | `logic.temporal`, `math.probability` | — | `storage.revision` | `storage/test_u_query.py` | `storage/test_i_query.py` |
| `storage.revision` | `kernel`, `logic.horn` | — | — | — | `storage/test_u_revision.py` | `storage/test_i_revision.py` |
| `tech` | — | — | — | — | `tech/test_u_init.py` | — |
| `tech.computer_science` | `commands`, `kernel`, `language.source`, `lexical`, `ontology` | `language.validation` | — | `language.records`, `logic.horn` | `tech/test_u_computer_science.py` | `tech/test_i_computer_science.py` |
| `v1` | `client_requests`, `contracts`, `language.syntax`, `language.validation`, `logic.horn`, `reasoning.execution`, `reasoning.routing` | — | — | — | `test_u_v1.py` | — |
| `verification` | — | — | — | — | `verification/test_u_init.py` | — |
| `verification.certificates` | `kernel`, `logic.horn`, `provenance`, `verification.deduction`, `verification.horn` | — | — | — | `verification/test_u_certificates.py` | `verification/test_i_certificates.py` |
| `verification.deduction` | `kernel` | — | — | — | `verification/test_u_deduction.py` | `verification/test_i_deduction.py` |
| `verification.horn` | `kernel`, `logic.horn` | — | — | — | `verification/test_u_horn.py` | `verification/test_i_horn.py` |
| `verification.serialization` | `kernel` | — | — | — | `verification/test_u_serialization.py` | `verification/test_i_serialization.py` |
| `version` | — | — | — | — | `test_u_version.py` | — |

## Dynamic Targets

| Selector | Resolved module |
| --- | --- |
| `cli: analogy` | `modellang_core.cli.analogy` |
| `cli: astronomy` | `modellang_core.science.astronomy` |
| `cli: biology` | `modellang_core.science.biology` |
| `cli: category` | `modellang_core.math.category` |
| `cli: causal` | `modellang_core.cli.causal` |
| `cli: chemistry` | `modellang_core.science.chemistry` |
| `cli: computer-science` | `modellang_core.tech.computer_science` |
| `cli: conjecture` | `modellang_core.cli.discovery` |
| `cli: construct` | `modellang_core.interactive.construct` |
| `cli: db` | `modellang_core.cli.database` |
| `cli: discover` | `modellang_core.cli.discovery` |
| `cli: document` | `modellang_core.cli.documents` |
| `cli: equivalent` | `modellang_core.natural_language.passages` |
| `cli: explore` | `modellang_core.interactive.explorer` |
| `cli: fuzzy` | `modellang_core.logic.fuzzy` |
| `cli: geology` | `modellang_core.science.geology` |
| `cli: infer` | `modellang_core.cli.reasoning` |
| `cli: information` | `modellang_core.math.information` |
| `cli: lean` | `modellang_core.interop.lean` |
| `cli: meteorology` | `modellang_core.science.meteorology` |
| `cli: modal` | `modellang_core.natural_language.modal` |
| `cli: physics` | `modellang_core.science.physics` |
| `cli: probability` | `modellang_core.natural_language.probability` |
| `cli: refute` | `modellang_core.cli.discovery` |
| `cli: repl` | `modellang_core.interactive.repl` |
| `cli: sdk` | `modellang_core.protocol` |
| `cli: search` | `modellang_core.cli.search` |
| `cli: self-test` | `modellang_core.cli.selftest` |
| `cli: si` | `modellang_core.cli.si` |
| `cli: truth-table` | `modellang_core.logic.truth_tables` |
| `cli: understand` | `modellang_core.natural_language.passages` |
| `selftest: rdflib` | `rdflib` |
| `selftest: sympy` | `sympy` |
| `selftest: z3` | `z3` |

## Cycle Inventory

**Initialization** has 0 cyclic components and 0 reciprocal pairs.

**Runtime** has 2 cyclic components and 2 reciprocal pairs.

- 33 modules — `analogy`, `analogy.mapping`, `analogy.suggestion`, `analogy.theory`, `analogy.transfer`, `analogy.verification`, `distribution.packages`, `distribution.resolver`, `distribution.storage`, `execution`, `language.constraints`, `language.declarations`, `language.domains`, `language.loading`, `language.module_syntax`, `language.resolution`, `language.syntax`, `language.validation`, `logic.frames`, `logic.fuzzy`, `logic.modal`, `logic.proofs.search`, `logic.temporal`, `math.category`, `math.information`, `math.probability`, `natural_language.probability`, `ontology.vocabulary`, `science.astronomy`, `science.biology`, `science.geology`, `science.meteorology`, `tech.computer_science`

- 5 modules — `cli`, `cli.arguments`, `cli.main`, `cli.registry`, `interactive.repl`

- `cli.registry` ↔ `interactive.repl`
- `math.information` ↔ `math.probability`

## Public Bindings

**`modellang_core`** exports 44 names.

| Export | Defining object or value |
| --- | --- |
| `Database` | `modellang_core.storage.database.Database` |
| `ProofSession` | `modellang_core.interactive.construct.ProofSession` |
| `Repl` | `modellang_core.interactive.repl.Repl` |
| `build_document` | `modellang_core.documents.review.build_document` |
| `close` | `modellang_core.logic.horn.close` |
| `compare` | `modellang_core.natural_language.translation.compare` |
| `compile_passage` | `modellang_core.natural_language.passages.compile_passage` |
| `compile_text` | `modellang_core.natural_language.translation.compile_text` |
| `compile_time` | `modellang_core.natural_language.time.compile_time` |
| `decode` | `modellang_core.natural_language.basic.decode` |
| `decode_concepts` | `modellang_core.natural_language.concepts.decode` |
| `decode_modal` | `modellang_core.natural_language.modal.decode` |
| `decode_passage` | `modellang_core.natural_language.passages.decode` |
| `decode_probability` | `modellang_core.natural_language.probability.decode` |
| `decode_time` | `modellang_core.natural_language.time.decode_time` |
| `discover` | `modellang_core.discovery.analysis.analyze` |
| `dump_ir` | `modellang_core.language.serialization.dump_ir` |
| `encode` | `modellang_core.natural_language.basic.encode` |
| `encode_concepts` | `modellang_core.natural_language.concepts.encode` |
| `encode_modal` | `modellang_core.natural_language.modal.encode` |
| `encode_probability` | `modellang_core.natural_language.probability.encode` |
| `equivalent` | `modellang_core.natural_language.passages.equivalent` |
| `explore` | `modellang_core.interactive.explorer.explore` |
| `explorer_html` | `modellang_core.interactive.explorer.explorer_html` |
| `export_lean` | `modellang_core.interop.lean.export_lean` |
| `import_lean` | `modellang_core.interop.lean.import_lean` |
| `lean_roundtrip` | `modellang_core.interop.lean.roundtrip` |
| `normalize` | `modellang_core.natural_language.translation.normalize` |
| `parse` | `modellang_core.language.syntax.parse` |
| `reasons` | `modellang_core.natural_language.concepts.reasons` |
| `render_text` | `modellang_core.natural_language.translation.render_text` |
| `review` | `modellang_core.natural_language.translation.review` |
| `review_document` | `modellang_core.documents.review.review_document` |
| `run` | `modellang_core.execution.run` |
| `search_proofs` | `modellang_core.logic.proofs.search.search_proofs` |
| `serialize` | `modellang_core.language.native.serialize` |
| `suggest` | `modellang_core.natural_language.translation.suggest` |
| `suggest_analogies` | `modellang_core.analogy.suggestion.suggest_analogies` |
| `trace_document` | `modellang_core.documents.tracing.trace_document` |
| `transfer_analogy` | `modellang_core.analogy.transfer.transfer_analogy` |
| `translate` | `modellang_core.natural_language.translation.translate` |
| `verify` | `modellang_core.logic.horn.verify` |
| `verify_analogy` | `modellang_core.analogy.verification.verify_analogy` |
| `verify_lean` | `modellang_core.interop.lean.verify_lean` |

**`modellang_core.v1`** exports 11 names.

| Export | Defining object or value |
| --- | --- |
| `API_VERSION` | `1` |
| `SDKError` | `modellang_core.contracts.SDKError` |
| `ask` | `modellang_core.v1.ask` |
| `check` | `modellang_core.v1.check` |
| `close` | `modellang_core.logic.horn.close` |
| `dump_ir` | `modellang_core.language.serialization.dump_ir` |
| `infer` | `modellang_core.v1.infer` |
| `parse` | `modellang_core.language.syntax.parse` |
| `select` | `modellang_core.v1.select` |
| `serialize` | `modellang_core.language.native.serialize` |
| `verify` | `modellang_core.logic.horn.verify` |

[execution snapshot]: ../../spec/execution-baseline.json
[25 SDK cases]: ../../spec/sdk-v1-cases.json
[cycle edge baseline]: ../../tests/meta/repository/runtime_cycles.json
[source inventory]: ../source-inventory.md
