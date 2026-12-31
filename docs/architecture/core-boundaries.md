<!--
core-boundaries.md
model/docs/architecture

Copyright © 2026 Dagitali LLC.  All rights reserved.

Core import graph, proposed destinations, and pre-move behavior.

Maintainer Notes
- Preserve the measured baseline and compare later snapshots separately.
- Keep proposed destinations distinct from supported imports.
-->

# Core Package Boundaries

The v0.6.0 tag points to `eff1c90eaeaabe74f3fe71b2728619de8a3f3645`.  The starting revision
`e0b57413245b2acdb20bc74b24996f686ded380c` has the same Git tree,
`6453aa657b34bc6d8e8cbf9d80761a19ffc9b361`.  Measurements below precede the inventory tool and any
package moves.  Use the [source inventory] for current paths.

- [Move Plan](#move-plan)
- [Split Responsibilities](#split-responsibilities)
- [Dependency Risks](#dependency-risks)
- [Regression Baseline](#regression-baseline)
- [Comparison Procedure](#comparison-procedure)
- [Import Inventory](#import-inventory)
- [Dynamic Targets](#dynamic-targets)
- [Cycle Inventory](#cycle-inventory)
- [Public Bindings](#public-bindings)

## Move Plan

Of 134 Python modules including initializers, 43 are directly under `modellang_core/`.  This
proposal moves or splits 26 and retains 17.  Start with causal inference and SI units.  Group
temporal, spatial, learning, concept, and explorer services next.  Separate verification and
discovery before changing language processing, reasoning, conversation, and CLI dispatch.  The 91
already nested modules retain their paths and suites in the [import inventory](#import-inventory).

Source and destination paths start at `modellang_core/`.  Unit and integration targets start at
`tests/unit/` and `tests/integration/`.  The import inventory gives the corresponding original suite
paths.  Counts in parentheses belong to the original suites before splitting.  A dash means no
same-path suite.  The last column counts missed statements and missed branch exits per source.

| Source | Proposed primary destination | Unit target | Integration target | Missed statements / exits |
| --- | --- | --- | --- | --- |
| `__init__.py` | `__init__.py` | `test_u_init.py` (20) | — | 0 / 1 |
| `__main__.py` | `__main__.py` | `test_u_main.py` (1) | — | 0 / 0 |
| `analogy_cli.py` | `cli/analogy.py` | `cli/test_u_analogy.py` (1) | — | 0 / 0 |
| `causal.py` | `math/causal.py` | `math/test_u_causal.py` (1) | `math/test_i_causal.py` (29) | 0 / 0 |
| `certificates.py` | `verification/certificates.py` | `verification/test_u_certificates.py` (17) | `verification/test_i_certificates.py` (38) | 4 / 5 |
| `cli.py` | `cli/main.py` | `cli/test_u_main.py` (6) | — | 8 / 9 |
| `client_requests.py` | `client_requests.py` | `test_u_client_requests.py` (3) | — | 0 / 0 |
| `commands.py` | `commands.py` | `test_u_commands.py` (8) | — | 0 / 0 |
| `concepts.py` | `ontology/concepts.py` | `ontology/test_u_concepts.py` (1) | `ontology/test_i_concepts.py` (23) | 0 / 2 |
| `contracts.py` | `contracts.py` | `test_u_contracts.py` (1) | — | 0 / 0 |
| `conversation.py` | `natural_language/conversation.py` | `natural_language/test_u_conversation.py` (9) | `interactive/test_i_conversation.py` (16) | 4 / 7 |
| `dbcli.py` | `cli/database.py` | `cli/test_u_database.py` (1) | — | 0 / 0 |
| `declarations.py` | `language/declarations.py` | `language/test_u_declarations.py` (2) | — | 0 / 0 |
| `diagnostics.py` | `diagnostics.py` | `test_u_diagnostics.py` (1) | — | 0 / 1 |
| `discovery.py` | `discovery/analysis.py` | `discovery/test_u_analysis.py` (4) | `discovery/test_i_analysis.py` (32) | 0 / 4 |
| `document_cli.py` | `cli/documents.py` | `cli/test_u_documents.py` (1) | `cli/test_i_documents.py` (2) | 0 / 0 |
| `evidence.py` | `reasoning/evidence.py` | `reasoning/test_u_evidence.py` (4) | — | 0 / 0 |
| `execution.py` | `execution.py` | `test_u_execution.py` (3) | — | 1 / 3 |
| `explorer.py` | `interactive/explorer.py` | `interactive/test_u_explorer.py` (2) | `interactive/test_i_explorer.py` (22) | 0 / 0 |
| `kernel.py` | `kernel.py` | `test_u_kernel.py` (17) | — | 4 / 6 |
| `learning.py` | `logic/learning.py` | `logic/test_u_learning.py` (4) | `logic/test_i_learning.py` (27) | 2 / 4 |
| `lexical.py` | `lexical.py` | `test_u_lexical.py` (9) | — | 0 / 0 |
| `module_loading.py` | `language/loading.py` | `language/test_u_loading.py` (9) | — | 2 / 1 |
| `module_syntax.py` | `language/module_syntax.py` | `language/test_u_module_syntax.py` (2) | — | 0 / 0 |
| `modules.py` | `language/resolution.py` | `language/test_u_resolution.py` (44) | — | 2 / 2 |
| `numeric_syntax.py` | `numeric_syntax.py` | `test_u_numeric_syntax.py` (9) | — | 0 / 0 |
| `parsing.py` | `parsing.py` | `test_u_parsing.py` (7) | — | 1 / 0 |
| `presentation.py` | `presentation.py` | `test_u_presentation.py` (2) | — | 0 / 0 |
| `protocol.py` | `protocol.py` | `test_u_protocol.py` (2) | — | 0 / 0 |
| `provenance.py` | `provenance.py` | `test_u_provenance.py` (3) | — | 0 / 0 |
| `reasoning.py` | `reasoning/execution.py` | `reasoning/test_u_execution.py` (1) | `reasoning/test_i_execution.py` (19) | 3 / 1 |
| `rendering.py` | `rendering.py` | `test_u_rendering.py` (6) | — | 0 / 0 |
| `routing.py` | `reasoning/routing.py` | `reasoning/test_u_routing.py` (18) | — | 0 / 1 |
| `search_cli.py` | `cli/search.py` | `cli/test_u_search.py` (3) | — | 0 / 0 |
| `selftest.py` | `cli/selftest.py` | `cli/test_u_selftest.py` (4) | — | 0 / 0 |
| `si.py` | `science/si.py` | `science/test_u_si.py` (38) | `science/test_i_si.py` (24) | 0 / 0 |
| `source_syntax.py` | `language/source.py` | `language/test_u_source.py` (4) | — | 0 / 1 |
| `spatial.py` | `logic/spatial.py` | `logic/test_u_spatial.py` (1) | — | 0 / 0 |
| `syntax.py` | `language/syntax.py` | `language/test_u_syntax.py` (145) | — | 1 / 3 |
| `temporal.py` | `logic/temporal.py` | `logic/test_u_temporal.py` (1) | `logic/test_i_temporal.py` (36) | 0 / 0 |
| `v1.py` | `v1.py` | `test_u_v1.py` (4) | — | 0 / 0 |
| `validation.py` | `language/validation.py` | `language/test_u_validation.py` (3) | — | 0 / 0 |
| `version.py` | `version.py` | `test_u_version.py` (8) | — | 0 / 0 |
Keep package entry points, `v1.py`, version lookup, and the standalone kernel at the root.
Lexical, numeric, and parsing helpers serve multiple grammars.  Contracts, diagnostics, client input,
rendering, and source provenance cross service boundaries.  Reassess shared `execution.py`,
`commands.py`, `presentation.py`, and `protocol.py` after the command adapters move.

## Split Responsibilities

Route tests by responsibility when one file splits.  The table gives additional destinations and
their unit suites.  Keep end-to-end scenarios together in the primary integration suites above.

| Source and responsibility | Additional implementation paths | Mirrored unit paths |
| --- | --- | --- |
| `certificates.py` — Horn construction, formula deductions, and artifact output | `verification/horn.py`, `verification/deduction.py`, `verification/serialization.py` | `verification/test_u_horn.py`, `verification/test_u_deduction.py`, `verification/test_u_serialization.py` |
| `discovery.py` — conjectures, observed instances, and goal checks | `discovery/conjectures.py`, `discovery/observations.py`, `discovery/verification.py` | `discovery/test_u_conjectures.py`, `discovery/test_u_observations.py`, `discovery/test_u_verification.py` |
| `syntax.py`, `declarations.py`, and `modules.py` — shared records, signatures, and domain registration | `language/records.py`, `language/signatures.py`, `language/domains.py` | `language/test_u_records.py`, `language/test_u_signatures.py`, `language/test_u_domains.py` |
| `routing.py` — shared numeric names | `numeric_syntax.py` | `test_u_numeric_syntax.py` |
| `conversation.py` — answers, temporary requests, and English help | `reasoning/answers.py`, `execution.py`, `interactive/repl_help.py` | `reasoning/test_u_answers.py`, `test_u_execution.py`, `interactive/test_u_repl_help.py` |
| `cli.py` — arguments, help, and lazy dispatch | `cli/arguments.py`, `cli/help.py`, `cli/registry.py` | `cli/test_u_arguments.py`, `cli/test_u_help.py`, `cli/test_u_registry.py` |
| Terminal handling in `certificates.py`, `discovery.py`, and `reasoning.py` | `cli/verification.py`, `cli/discovery.py`, `cli/reasoning.py` | `cli/test_u_verification.py`, `cli/test_u_discovery.py`, `cli/test_u_reasoning.py` |

Give each new package (`verification`, `discovery`, `language`, `reasoning`, and `cli`) a lightweight
`__init__.py` and a corresponding `tests/unit/<package>/test_u_init.py`.  Keep the CLI entry point
`modellang_core.cli:main`.  The conversation integration suite exercises REPL turns, so its proposed
home is `interactive/`.  Keep the six cross-cutting suites `test_i_agents.py`, `test_i_invariants.py`,
`test_i_negation.py`, `test_i_release.py`, `test_i_sdk.py`, and `test_i_sdk_transport.py` under
`tests/integration/`.  Keep `math/test_i_expressions.py` covering the expressions package.
Retain the repository checks under `tests/meta/repository/`.

## Dependency Risks

- No eager cycle was found.  The full static runtime graph contains two strongly connected
  components with cycles.  The 49-module group includes the syntax reader, linker, and domain
  binders.  Extract shared records before redirecting `syntax` ↔ `modules`.  Separate concept,
  spatial, and temporal checks from registration.  Treat the existing probability and information
  back edge as a separate risk when moving causal inference.
- The two-module group comes from lazy loading of `interactive.repl` by `cli` and a deferred import
  back into `cli`.  Keep the registry independent of the event loop.  Update all dynamic selectors,
  including the three discovery aliases and the two passage aliases.
- Keep numeric identifiers available to modal, fuzzy, and probability parsers without importing
  request routing.  Keep the kernel standard-library-only.  Both verification and storage need
  source provenance.  Retain lazy root access to `Database` and `discover` and test `explorer.html`
  lookup outside the checkout.

## Regression Baseline

On macOS arm64 with Python 3.13.15, all 3,844 collected tests passed under `make coverage`.  The
default collection excludes the installed-client suite.  Counts are pytest items, including
parameterizations.  The SHA-256 of the sorted UTF-8 node IDs with one LF after each ID was
`e9b5496ea581355ed7492fd4c3b4fef9c0ee9e9d0a159e8fba1153103e6964be`.

| Suite | Files | Items |
| --- | ---: | ---: |
| Unit | 134 | 1,065 |
| Integration | 89 | 1,591 |
| Meta | 12 | 1,188 |

Adding the inventory tool preserved all 3,844 baseline node IDs.  The only additions were its header
and source-layout checks in `test_m_python_policy.py`, bringing collection to 3,846.

Statement coverage was 15,566/15,671 (99.33%).  Branch coverage was 6,640/6,782 (97.91%).  The
combined figure was 98.90%, displayed as 99%.  There were 140 partial branches and 142 missed exits.
Compare raw misses as well as rounded percentages.

`make conformance` matched the [101 compatibility results], [40 conformance cases], and
[25 SDK cases].  The compatibility CLI runs produced 339 PROVED, 3 REFUTED, 5 UNKNOWN, and 1
VERIFIED verdict.  The following additional `infer prove` probes on the [profiles example] matched
Python `v1.infer` field for field, including evidence or the error envelope.

| Expression | Engine | Status or error | CLI exit |
| --- | --- | --- | ---: |
| `Sunny` | logic | UNKNOWN | 1 |
| `necessarily Sunny` | modal | REFUTED | 1 |
| `probability(Sunny) = 1` | probability | PROVED | 0 |
| `degree(Sunny, 20) = 1` | fuzzy | PROVED | 0 |
| `probability(Sunny) = 1 → Sunny` | Rejected before execution | ENGINE_MISMATCH | 2 |

Both saved proofs passed isolated replay and source-bound verification.  The digests below are the
embedded payload checksums, independent of JSON file formatting.

| Fixture | Format | Claims | Payload SHA-256 |
| --- | --- | ---: | --- |
| [Squares] | `MODEL-Horn/1` | 1 | `f31a59e5ea9fadcf25648e992d3b52fb89448cf8907adc2eb6ad6147c3467b5b` |
| [Deductions] | `MODEL-Deduction/1` | 4 | `d87fdb36ce5d78a5373ae29c4b350352943c74aaeb64f093abbcf13e2d0a90c4` |

## Comparison Procedure

Run from the checkout root with the quality environment active.  Keep results outside the checkout.
Capture collection separately on the tag and candidate.  Compare node IDs after translating moved
paths, and account for new policy tests when adding Python files.  Investigate missing cases,
changed exports, new cycles, or changed verdicts before accepting a move.

```sh
out=$(mktemp -d)
python -m pytest --collect-only -q > "$out/collection.txt"
python - "$out/collection.txt" <<'PYTHON'
import hashlib
from pathlib import Path
import sys

lines = Path(sys.argv[1]).read_text(encoding='utf-8').splitlines()
ids = sorted(line for line in lines if '::' in line)
print(len(ids), hashlib.sha256(''.join(i + '\n' for i in ids).encode()).hexdigest())
PYTHON
python -m tools.core_boundaries > "$out/boundaries.md"
python - "$out/baseline.md" <<'PYTHON'
from pathlib import Path
import sys

text = Path('docs/architecture/core-boundaries.md').read_text(encoding='utf-8')
start = text.index('\n## Import Inventory\n') + 1
end = text.index('\n[profiles example]:', start)
Path(sys.argv[1]).write_text(text[start:end], encoding='utf-8')
PYTHON
diff -u "$out/baseline.md" "$out/boundaries.md"
make conformance
make coverage
python -m coverage json -o "$out/coverage.json"
for name in squares deductions; do
  python -IS modellang_core/kernel.py "examples/proofs/$name.modelproof"
  model verify "examples/proofs/$name.modelproof" --against "examples/proofs/$name.model"
done
```

The [inventory tool] uses the [architecture checks] to resolve direct internal imports.  Names omit
the `modellang_core.` prefix.  Eager denotes module scope, including conditional branches.  Deferred
denotes function bodies.  Type checking lists imports guarded by `TYPE_CHECKING`.  Dynamic lists
internal loader targets.  The selector table also includes external self-test dependencies.  Cycle
detection includes implicitly loaded parent initializers, excludes type-only edges, and counts a
reciprocal pair once.  These are possible dependencies across execution paths.  A cycle in this
graph need not execute in any one request.  Public bindings record `__all__` names and their actual
defining objects, including deferred exports.

## Import Inventory

| Module | Eager | Deferred | Dynamic | Type checking | Unit | Integration |
| --- | --- | --- | --- | --- | --- | --- |
| `modellang_core` | `analogy`, `cli`, `documents.review`, `documents.tracing`, `explorer`, `interactive.construct`, `interactive.repl`, `interop.lean`, `logic.horn`, `logic.proofs.search`, `natural_language.concepts`, `natural_language.modal`, `natural_language.passages`, `natural_language.probability`, `natural_language.time`, `natural_language.translation`, `syntax` | `discovery`, `storage.database` | — | `discovery`, `storage.database` | `test_u_init.py` | — |
| `__main__` | `cli` | — | — | — | `test_u_main.py` | — |
| `analogy` | `analogy.suggestion`, `analogy.transfer`, `analogy.verification` | — | — | — | `analogy/test_u_init.py` | — |
| `analogy.mapping` | `analogy.theory`, `kernel` | — | — | — | `analogy/test_u_mapping.py` | `analogy/test_i_mapping.py` |
| `analogy.suggestion` | `analogy.mapping`, `analogy.theory`, `kernel` | — | — | — | `analogy/test_u_suggestion.py` | `analogy/test_i_suggestion.py` |
| `analogy.theory` | `kernel`, `logic.formulas`, `logic.horn`, `source_syntax`, `syntax` | `logic.proofs.prover`, `module_loading`, `validation` | — | — | `analogy/test_u_theory.py` | `analogy/test_i_theory.py` |
| `analogy.transfer` | `analogy.mapping`, `analogy.verification`, `kernel` | `logic.proofs.search`, `validation` | — | — | `analogy/test_u_transfer.py` | `analogy/test_i_transfer.py` |
| `analogy.verification` | `analogy.mapping`, `analogy.theory`, `kernel`, `logic.horn`, `source_syntax` | `logic.proofs.search`, `validation` | — | `logic.proofs.prover` | `analogy/test_u_verification.py` | `analogy/test_i_verification.py` |
| `analogy_cli` | `analogy`, `analogy.mapping`, `analogy.verification`, `kernel`, `presentation` | — | — | — | `test_u_analogy_cli.py` | — |
| `causal` | `commands`, `kernel`, `lexical`, `numeric_syntax`, `source_syntax` | `validation` | — | `logic.horn` | `test_u_causal.py` | `test_i_causal.py` |
| `certificates` | `kernel`, `logic.horn`, `provenance`, `syntax`, `validation` | `interop.lean`, `logic.arguments`, `logic.truth_tables`, `presentation` | — | — | `test_u_certificates.py` | `test_i_certificates.py` |
| `cli` | `diagnostics`, `execution`, `lexical`, `logic.horn`, `rendering`, `syntax`, `version` | `certificates`, `distribution.packages`, `editor.server`, `interop.exchange`, `interop.graphview`, `natural_language.concepts`, `natural_language.passages`, `natural_language.time`, `natural_language.translation`, `ontology.standard_library` | `analogy_cli`, `causal`, `dbcli`, `discovery`, `document_cli`, `explorer`, `interactive.construct`, `interactive.repl`, `interop.lean`, `logic.fuzzy`, `logic.truth_tables`, `math.category`, `math.information`, `natural_language.modal`, `natural_language.passages`, `natural_language.probability`, `protocol`, `reasoning`, `science.astronomy`, `science.biology`, `science.chemistry`, `science.geology`, `science.meteorology`, `science.physics`, `search_cli`, `selftest`, `si`, `tech.computer_science` | — | `test_u_cli.py` | — |
| `client_requests` | `contracts`, `diagnostics` | — | — | — | `test_u_client_requests.py` | — |
| `commands` | — | — | — | — | `test_u_commands.py` | — |
| `concepts` | `lexical`, `logic.horn`, `syntax` | `declarations` | — | `modules` | `test_u_concepts.py` | `test_i_concepts.py` |
| `contracts` | — | — | — | — | `test_u_contracts.py` | — |
| `conversation` | `certificates`, `lexical`, `logic.horn`, `natural_language.passages`, `presentation`, `rendering` | `learning`, `logic.horn`, `logic.proofs.prover`, `logic.proofs.search` | — | — | `test_u_conversation.py` | `test_i_conversation.py` |
| `dbcli` | `storage.database` | `storage.benchmark` | — | — | `test_u_dbcli.py` | — |
| `declarations` | `lexical`, `logic.formulas`, `logic.horn`, `math.symbolic`, `ontology.vocabulary`, `source_syntax`, `syntax` | `concepts`, `logic.contexts`, `logic.proofs.strategies`, `math.algebra`, `math.category`, `math.expressions.validation`, `science.astronomy`, `science.biology`, `science.chemistry`, `science.geology`, `science.meteorology`, `science.physics`, `spatial`, `tech.computer_science`, `temporal` | — | — | `test_u_declarations.py` | — |
| `diagnostics` | — | — | — | — | `test_u_diagnostics.py` | — |
| `discovery` | `lexical`, `logic.formulas`, `math.sequences`, `source_syntax`, `storage.limits`, `syntax` | `logic.proofs.prover`, `syntax`, `validation` | — | `logic.horn`, `logic.proofs.prover`, `modules`, `storage.revision` | `test_u_discovery.py` | `test_i_discovery.py` |
| `distribution` | — | — | — | — | `distribution/test_u_init.py` | — |
| `distribution.packages` | `distribution.resolver`, `distribution.storage`, `distribution.trust`, `kernel`, `logic.horn`, `ontology`, `ontology.standard_library` | `execution`, `ontology.identity`, `ontology.vocabulary`, `syntax`, `validation` | — | `declarations`, `syntax` | `distribution/test_u_packages.py` | `distribution/test_i_packages.py` |
| `distribution.resolver` | `kernel` | `module_syntax` | — | — | `distribution/test_u_resolver.py` | `distribution/test_i_resolver.py` |
| `distribution.storage` | `distribution.resolver`, `kernel` | — | — | — | `distribution/test_u_storage.py` | `distribution/test_i_storage.py` |
| `distribution.trust` | `kernel` | — | — | `distribution.resolver` | `distribution/test_u_trust.py` | `distribution/test_i_trust.py` |
| `document_cli` | `documents.review`, `documents.tracing` | — | — | — | `test_u_document_cli.py` | `test_i_document_cli.py` |
| `documents` | — | — | — | — | `documents/test_u_init.py` | — |
| `documents.citation` | `kernel`, `lexical`, `syntax` | — | — | — | `documents/test_u_citation.py` | `documents/test_i_citation.py` |
| `documents.extraction` | `kernel`, `natural_language.passages` | — | — | — | `documents/test_u_extraction.py` | `documents/test_i_extraction.py` |
| `documents.review` | `documents.citation`, `documents.extraction`, `kernel` | `validation` | — | — | `documents/test_u_review.py` | `documents/test_i_review.py` |
| `documents.tracing` | `documents.citation`, `documents.extraction`, `kernel` | `validation` | — | — | `documents/test_u_tracing.py` | `documents/test_i_tracing.py` |
| `editor` | — | — | — | — | `editor/test_u_init.py` | — |
| `editor.document` | `diagnostics`, `editor.positions`, `execution`, `lexical`, `module_loading`, `ontology`, `ontology.standard_library`, `syntax`, `validation` | `certificates`, `distribution.packages`, `presentation` | — | — | `editor/test_u_document.py` | `editor/test_i_document.py` |
| `editor.positions` | `ontology` | — | — | — | `editor/test_u_positions.py` | `editor/test_i_positions.py` |
| `editor.server` | `editor.document`, `editor.positions`, `editor.workbench`, `editor.workspace`, `lexical`, `version` | — | — | — | `editor/test_u_server.py` | `editor/test_i_server.py` |
| `editor.workbench` | `explorer`, `interactive.construct`, `kernel` | — | — | `editor.document` | `editor/test_u_workbench.py` | `editor/test_i_workbench.py` |
| `editor.workspace` | `editor.document`, `editor.positions`, `lexical`, `ontology`, `ontology.standard_library`, `ontology.vocabulary`, `syntax` | `concepts`, `distribution.packages`, `math.probability` | — | — | `editor/test_u_workspace.py` | `editor/test_i_workspace.py` |
| `evidence` | `contracts` | — | — | — | `test_u_evidence.py` | — |
| `execution` | `conversation`, `kernel`, `logic.horn`, `presentation`, `rendering`, `source_syntax`, `validation` | `logic.proofs.search`, `logic.proofs.strategies`, `presentation` | — | `logic.proofs.prover` | `test_u_execution.py` | — |
| `explorer` | `analogy.theory`, `logic.horn`, `logic.proofs.search`, `module_loading`, `rendering`, `syntax`, `validation` | — | — | — | `test_u_explorer.py` | `test_i_explorer.py` |
| `interactive` | — | — | — | — | `interactive/test_u_init.py` | — |
| `interactive.construct` | `certificates`, `kernel`, `logic.horn`, `rendering`, `validation` | `interactive.repl_help` | — | — | `interactive/test_u_construct.py` | `interactive/test_i_construct.py` |
| `interactive.discourse` | `conversation`, `kernel`, `lexical`, `natural_language.lexicon`, `natural_language.passages`, `ontology.vocabulary` | `science.biology` | — | `logic.horn` | `interactive/test_u_discourse.py` | `interactive/test_i_discourse.py` |
| `interactive.repl` | `conversation`, `execution`, `interactive.construct`, `interactive.discourse`, `interactive.repl_help`, `kernel`, `learning`, `logic.horn`, `logic.revision`, `syntax`, `validation` | `cli`, `execution`, `explorer`, `natural_language.modal`, `ontology`, `ontology.standard_library`, `reasoning`, `science.biology`, `science.chemistry`, `science.physics`, `si` | — | — | `interactive/test_u_repl.py` | `interactive/test_i_repl.py` |
| `interactive.repl_help` | `conversation` | — | — | — | `interactive/test_u_repl_help.py` | `interactive/test_i_repl_help.py` |
| `interop` | — | — | — | — | `interop/test_u_init.py` | — |
| `interop.exchange` | `interop.toon`, `logic.horn`, `ontology.identity`, `syntax`, `validation` | — | — | — | `interop/test_u_exchange.py` | `interop/test_i_exchange.py` |
| `interop.graphview` | `interop.exchange` | — | — | — | `interop/test_u_graphview.py` | `interop/test_i_graphview.py` |
| `interop.lean` | `kernel`, `lexical`, `parsing`, `syntax`, `validation` | — | — | — | `interop/test_u_lean.py` | `interop/test_i_lean.py` |
| `interop.toon` | `ontology.identity` | — | — | — | `interop/test_u_toon.py` | `interop/test_i_toon.py` |
| `kernel` | — | — | — | — | `test_u_kernel.py` | — |
| `learning` | `kernel`, `logic.horn`, `syntax` | — | — | — | `test_u_learning.py` | `test_i_learning.py` |
| `lexical` | — | — | — | — | `test_u_lexical.py` | — |
| `logic` | — | — | — | — | `logic/test_u_init.py` | — |
| `logic.arguments` | `logic.truth_tables`, `syntax` | — | — | — | `logic/test_u_arguments.py` | `logic/test_i_arguments.py` |
| `logic.contexts` | `lexical`, `logic.proofs.solver`, `parsing`, `source_syntax` | — | — | — | `logic/test_u_contexts.py` | `logic/test_i_contexts.py` |
| `logic.formulas` | `lexical`, `parsing`, `source_syntax` | `math.expressions` | — | `modules` | `logic/test_u_formulas.py` | `logic/test_i_formulas.py` |
| `logic.frames` | `kernel`, `lexical`, `parsing`, `source_syntax`, `temporal` | — | — | `modules`, `syntax` | `logic/test_u_frames.py` | `logic/test_i_frames.py` |
| `logic.fuzzy` | `commands`, `contracts`, `kernel`, `lexical`, `numeric_syntax`, `routing`, `source_syntax` | `validation` | — | `logic.horn` | `logic/test_u_fuzzy.py` | `logic/test_i_fuzzy.py` |
| `logic.horn` | `lexical`, `rendering` | — | — | — | `logic/test_u_horn.py` | `logic/test_i_horn.py` |
| `logic.inference` | `logic.horn` | — | — | — | `logic/test_u_inference.py` | `logic/test_i_inference.py` |
| `logic.modal` | `kernel`, `lexical`, `logic.frames`, `logic.proofs.solver`, `parsing`, `routing` | — | — | — | `logic/test_u_modal.py` | `logic/test_i_modal.py` |
| `logic.proofs` | — | — | — | — | `logic/proofs/test_u_init.py` | — |
| `logic.proofs.prover` | `logic.horn`, `logic.proofs.solver`, `math.symbolic`, `rendering`, `source_syntax` | `logic.proofs.strategies`, `math.expressions.evaluation` | — | `logic.proofs.strategies`, `syntax` | `logic/proofs/test_u_prover.py` | `logic/proofs/test_i_prover.py` |
| `logic.proofs.search` | `logic.horn`, `logic.proofs.prover`, `logic.proofs.solver`, `rendering` | `logic.proofs.strategies`, `validation` | — | — | `logic/proofs/test_u_search.py` | `logic/proofs/test_i_search.py` |
| `logic.proofs.solver` | — | — | — | — | `logic/proofs/test_u_solver.py` | `logic/proofs/test_i_solver.py` |
| `logic.proofs.strategies` | `kernel`, `math.expressions`, `syntax` | `math.expressions.evaluation` | — | `modules` | `logic/proofs/test_u_strategies.py` | `logic/proofs/test_i_strategies.py` |
| `logic.revision` | `kernel`, `learning`, `logic.horn`, `syntax` | `logic.proofs.search`, `validation` | — | — | `logic/test_u_revision.py` | `logic/test_i_revision.py` |
| `logic.truth_tables` | `commands`, `logic.formulas`, `syntax`, `validation` | — | — | — | `logic/test_u_truth_tables.py` | `logic/test_i_truth_tables.py` |
| `math` | — | — | — | — | `math/test_u_init.py` | — |
| `math.algebra` | `kernel`, `lexical`, `math.expressions.parser`, `parsing`, `source_syntax` | — | — | `modules` | `math/test_u_algebra.py` | — |
| `math.category` | `commands`, `kernel`, `lexical`, `ontology`, `source_syntax` | `validation` | — | `logic.horn`, `modules` | `math/test_u_category.py` | `math/test_i_category.py` |
| `math.expressions` | `math.expressions.parser` | — | — | — | `math/expressions/test_u_init.py` | — |
| `math.expressions.evaluation` | `kernel`, `math.expressions.parser`, `math.expressions.structures`, `math.integers`, `parsing` | — | — | — | `math/expressions/test_u_evaluation.py` | — |
| `math.expressions.parser` | `kernel`, `lexical`, `math.integers`, `parsing` | — | — | `modules` | `math/expressions/test_u_parser.py` | — |
| `math.expressions.structures` | `kernel` | — | — | — | `math/expressions/test_u_structures.py` | — |
| `math.expressions.validation` | `kernel`, `lexical`, `math.expressions.evaluation`, `math.expressions.parser`, `math.expressions.structures`, `math.integers`, `routing`, `source_syntax` | — | — | `modules` | `math/expressions/test_u_validation.py` | — |
| `math.induction` | `kernel`, `lexical`, `math.sequences` | — | — | — | `math/test_u_induction.py` | `math/test_i_induction.py` |
| `math.information` | `commands`, `kernel`, `lexical`, `numeric_syntax`, `routing`, `source_syntax` | `math.probability`, `numeric_syntax`, `validation` | — | `logic.horn`, `math.probability` | `math/test_u_information.py` | `math/test_i_information.py` |
| `math.integers` | — | — | — | — | `math/test_u_integers.py` | `math/test_i_integers.py` |
| `math.probability` | `contracts`, `kernel`, `lexical`, `logic.modal`, `math.information`, `numeric_syntax`, `routing`, `source_syntax` | `causal`, `math.information` | — | `modules` | `math/test_u_probability.py` | `math/test_i_probability.py` |
| `math.sequences` | — | — | — | — | `math/test_u_sequences.py` | `math/test_i_sequences.py` |
| `math.symbolic` | `lexical` | — | — | — | `math/test_u_symbolic.py` | `math/test_i_symbolic.py` |
| `module_loading` | `declarations`, `diagnostics`, `lexical`, `module_syntax`, `ontology`, `ontology.standard_library`, `source_syntax` | `distribution.packages` | — | — | `test_u_module_loading.py` | — |
| `module_syntax` | `declarations`, `lexical`, `logic.formulas`, `math.expressions.parser`, `routing`, `source_syntax`, `syntax` | `logic.frames` | — | — | `test_u_module_syntax.py` | — |
| `modules` | `declarations`, `diagnostics`, `lexical`, `logic.formulas`, `logic.horn`, `module_loading`, `module_syntax`, `source_syntax`, `syntax` | `analogy.verification`, `certificates`, `concepts`, `discovery`, `documents.citation`, `logic.frames`, `logic.fuzzy`, `logic.modal`, `math.induction`, `math.probability`, `natural_language.probability`, `ontology.identity`, `science.biology`, `science.geology`, `spatial`, `temporal` | — | — | `test_u_modules.py` | — |
| `natural_language` | — | — | — | — | `natural_language/test_u_init.py` | — |
| `natural_language.concepts` | `concepts`, `lexical`, `logic.horn`, `natural_language.translation`, `syntax`, `validation` | — | — | — | `natural_language/test_u_concepts.py` | `natural_language/test_i_concepts.py` |
| `natural_language.lexicon` | `lexical`, `ontology`, `ontology.vocabulary`, `rendering` | — | — | `declarations` | `natural_language/test_u_lexicon.py` | `natural_language/test_i_lexicon.py` |
| `natural_language.modal` | `commands`, `kernel`, `lexical`, `logic.frames`, `syntax` | `logic.modal` | — | `logic.horn` | `natural_language/test_u_modal.py` | `natural_language/test_i_modal.py` |
| `natural_language.passages` | `lexical`, `logic.proofs.prover`, `math.symbolic`, `rendering`, `syntax`, `validation` | `natural_language.time` | — | — | `natural_language/test_u_passages.py` | `natural_language/test_i_passages.py` |
| `natural_language.probability` | `kernel`, `lexical`, `numeric_syntax`, `source_syntax`, `syntax` | `math.probability` | — | — | `natural_language/test_u_probability.py` | `natural_language/test_i_probability.py` |
| `natural_language.semantics` | `natural_language.lexicon`, `ontology.vocabulary` | — | — | — | `natural_language/test_u_semantics.py` | `natural_language/test_i_semantics.py` |
| `natural_language.time` | `lexical`, `source_syntax`, `syntax`, `temporal` | — | — | — | `natural_language/test_u_time.py` | `natural_language/test_i_time.py` |
| `natural_language.translation` | `lexical`, `logic.proofs.prover`, `natural_language.lexicon`, `natural_language.semantics`, `ontology.vocabulary`, `source_syntax`, `syntax`, `validation` | `diagnostics` | — | `declarations`, `logic.horn` | `natural_language/test_u_translation.py` | `natural_language/test_i_translation.py` |
| `numeric_syntax` | `kernel`, `parsing` | — | — | — | `test_u_numeric_syntax.py` | — |
| `ontology` | — | — | — | — | `ontology/test_u_init.py` | — |
| `ontology.identity` | `diagnostics`, `lexical`, `logic.horn`, `syntax` | — | — | `declarations`, `modules` | `ontology/test_u_identity.py` | `ontology/test_i_identity.py` |
| `ontology.standard_library` | `lexical`, `ontology`, `source_syntax` | — | — | — | `ontology/test_u_standard_library.py` | `ontology/test_i_standard_library.py` |
| `ontology.vocabulary` | `diagnostics`, `lexical`, `ontology`, `ontology.standard_library`, `source_syntax`, `syntax` | — | — | `declarations` | `ontology/test_u_vocabulary.py` | `ontology/test_i_vocabulary.py` |
| `parsing` | — | — | — | — | `test_u_parsing.py` | — |
| `presentation` | `rendering` | — | — | — | `test_u_presentation.py` | — |
| `protocol` | `commands`, `v1` | — | — | — | `test_u_protocol.py` | — |
| `provenance` | `logic.horn`, `syntax` | — | — | `declarations` | `test_u_provenance.py` | — |
| `reasoning` | `client_requests`, `commands`, `contracts`, `conversation`, `evidence`, `execution`, `lexical`, `logic.formulas`, `logic.fuzzy`, `logic.modal`, `math.probability`, `routing`, `syntax`, `validation` | — | — | — | `test_u_reasoning.py` | `test_i_reasoning.py` |
| `rendering` | — | — | — | — | `test_u_rendering.py` | — |
| `routing` | `client_requests`, `contracts`, `lexical` | — | — | — | `test_u_routing.py` | — |
| `science` | — | — | — | — | `science/test_u_init.py` | — |
| `science.astronomy` | `commands`, `kernel`, `lexical`, `logic.horn`, `ontology`, `si`, `syntax` | `validation` | — | `modules` | `science/test_u_astronomy.py` | `science/test_i_astronomy.py` |
| `science.biology` | `commands`, `kernel`, `lexical`, `logic.horn`, `ontology`, `rendering`, `syntax` | `validation` | — | `modules` | `science/test_u_biology.py` | `science/test_i_biology.py` |
| `science.chemistry` | `commands`, `lexical`, `ontology`, `si`, `source_syntax` | — | — | `modules` | `science/test_u_chemistry.py` | `science/test_i_chemistry.py` |
| `science.geology` | `commands`, `kernel`, `lexical`, `logic.horn`, `ontology`, `si`, `syntax` | `validation` | — | `modules` | `science/test_u_geology.py` | `science/test_i_geology.py` |
| `science.meteorology` | `commands`, `kernel`, `lexical`, `ontology`, `si`, `source_syntax` | `validation` | — | `logic.horn`, `modules` | `science/test_u_meteorology.py` | `science/test_i_meteorology.py` |
| `science.physics` | `commands`, `si`, `syntax` | — | — | — | `science/test_u_physics.py` | `science/test_i_physics.py` |
| `search_cli` | `logic.proofs.search`, `presentation` | — | — | — | `test_u_search_cli.py` | — |
| `selftest` | `commands` | `reasoning`, `si`, `v1` | — | — | `test_u_selftest.py` | — |
| `si` | `commands` | — | — | — | `test_u_si.py` | `test_i_si.py` |
| `source_syntax` | `lexical` | `logic.horn` | — | `logic.horn` | `test_u_source_syntax.py` | — |
| `spatial` | `declarations`, `logic.horn`, `syntax` | — | — | `modules` | `test_u_spatial.py` | — |
| `storage` | — | — | — | — | `storage/test_u_init.py` | — |
| `storage.benchmark` | `kernel`, `storage.database` | — | — | — | `storage/test_u_benchmark.py` | `storage/test_i_benchmark.py` |
| `storage.database` | `kernel`, `logic.horn`, `logic.inference`, `modules`, `provenance`, `storage.revision`, `syntax` | `discovery`, `logic.modal`, `logic.proofs.prover`, `logic.proofs.search`, `math.probability`, `storage.migration`, `storage.query` | — | — | `storage/test_u_database.py` | `storage/test_i_database.py` |
| `storage.limits` | `kernel` | — | — | — | `storage/test_u_limits.py` | `storage/test_i_limits.py` |
| `storage.migration` | `kernel`, `logic.horn`, `logic.inference`, `storage.revision` | — | — | — | `storage/test_u_migration.py` | `storage/test_i_migration.py` |
| `storage.query` | `kernel`, `lexical`, `logic.horn`, `source_syntax`, `storage.limits` | `discovery`, `math.probability`, `temporal` | — | `storage.revision` | `storage/test_u_query.py` | `storage/test_i_query.py` |
| `storage.revision` | `kernel`, `logic.horn` | — | — | — | `storage/test_u_revision.py` | `storage/test_i_revision.py` |
| `syntax` | `lexical`, `logic.horn`, `source_syntax` | `concepts`, `logic.horn`, `modules` | — | `declarations`, `math.category`, `science.meteorology`, `science.physics`, `tech.computer_science` | `test_u_syntax.py` | — |
| `tech` | — | — | — | — | `tech/test_u_init.py` | — |
| `tech.computer_science` | `commands`, `kernel`, `lexical`, `ontology`, `source_syntax` | `validation` | — | `logic.horn`, `modules` | `tech/test_u_computer_science.py` | `tech/test_i_computer_science.py` |
| `temporal` | `lexical`, `logic.proofs.solver`, `source_syntax` | `logic.horn`, `logic.proofs.prover`, `modules` | — | `logic.horn`, `modules`, `syntax` | `test_u_temporal.py` | `test_i_temporal.py` |
| `v1` | `client_requests`, `contracts`, `logic.horn`, `reasoning`, `routing`, `syntax`, `validation` | — | — | — | `test_u_v1.py` | — |
| `validation` | `logic.horn`, `logic.proofs.prover`, `modules`, `source_syntax`, `syntax` | — | — | — | `test_u_validation.py` | — |
| `version` | — | — | — | — | `test_u_version.py` | — |

## Dynamic Targets

| Selector | Resolved module |
| --- | --- |
| `cli: analogy` | `modellang_core.analogy_cli` |
| `cli: astronomy` | `modellang_core.science.astronomy` |
| `cli: biology` | `modellang_core.science.biology` |
| `cli: category` | `modellang_core.math.category` |
| `cli: causal` | `modellang_core.causal` |
| `cli: chemistry` | `modellang_core.science.chemistry` |
| `cli: computer-science` | `modellang_core.tech.computer_science` |
| `cli: conjecture` | `modellang_core.discovery` |
| `cli: construct` | `modellang_core.interactive.construct` |
| `cli: db` | `modellang_core.dbcli` |
| `cli: discover` | `modellang_core.discovery` |
| `cli: document` | `modellang_core.document_cli` |
| `cli: equivalent` | `modellang_core.natural_language.passages` |
| `cli: explore` | `modellang_core.explorer` |
| `cli: fuzzy` | `modellang_core.logic.fuzzy` |
| `cli: geology` | `modellang_core.science.geology` |
| `cli: infer` | `modellang_core.reasoning` |
| `cli: information` | `modellang_core.math.information` |
| `cli: lean` | `modellang_core.interop.lean` |
| `cli: meteorology` | `modellang_core.science.meteorology` |
| `cli: modal` | `modellang_core.natural_language.modal` |
| `cli: physics` | `modellang_core.science.physics` |
| `cli: probability` | `modellang_core.natural_language.probability` |
| `cli: refute` | `modellang_core.discovery` |
| `cli: repl` | `modellang_core.interactive.repl` |
| `cli: sdk` | `modellang_core.protocol` |
| `cli: search` | `modellang_core.search_cli` |
| `cli: self-test` | `modellang_core.selftest` |
| `cli: si` | `modellang_core.si` |
| `cli: truth-table` | `modellang_core.logic.truth_tables` |
| `cli: understand` | `modellang_core.natural_language.passages` |
| `selftest: rdflib` | `rdflib` |
| `selftest: sympy` | `sympy` |
| `selftest: z3` | `z3` |

## Cycle Inventory

**Initialization** has 0 cyclic components and 0 reciprocal pairs.

**Runtime** has 2 cyclic components and 7 reciprocal pairs.

- 49 modules — `analogy`, `analogy.mapping`, `analogy.suggestion`, `analogy.theory`, `analogy.transfer`, `analogy.verification`, `causal`, `certificates`, `concepts`, `conversation`, `declarations`, `discovery`, `distribution.packages`, `distribution.resolver`, `distribution.storage`, `documents.citation`, `execution`, `interop.lean`, `learning`, `logic.arguments`, `logic.frames`, `logic.fuzzy`, `logic.modal`, `logic.proofs.prover`, `logic.proofs.search`, `logic.proofs.strategies`, `logic.truth_tables`, `math.category`, `math.information`, `math.probability`, `module_loading`, `module_syntax`, `modules`, `natural_language.passages`, `natural_language.probability`, `natural_language.time`, `ontology.identity`, `ontology.vocabulary`, `provenance`, `science.astronomy`, `science.biology`, `science.geology`, `science.meteorology`, `science.physics`, `spatial`, `syntax`, `tech.computer_science`, `temporal`, `validation`

- 2 modules — `cli`, `interactive.repl`

- `cli` ↔ `interactive.repl`
- `concepts` ↔ `declarations`
- `concepts` ↔ `syntax`
- `declarations` ↔ `spatial`
- `math.information` ↔ `math.probability`
- `modules` ↔ `syntax`
- `modules` ↔ `temporal`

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
| `decode` | `modellang_core.cli.decode` |
| `decode_concepts` | `modellang_core.natural_language.concepts.decode` |
| `decode_modal` | `modellang_core.natural_language.modal.decode` |
| `decode_passage` | `modellang_core.natural_language.passages.decode` |
| `decode_probability` | `modellang_core.natural_language.probability.decode` |
| `decode_time` | `modellang_core.natural_language.time.decode_time` |
| `discover` | `modellang_core.discovery.analyze` |
| `dump_ir` | `modellang_core.syntax.dump_ir` |
| `encode` | `modellang_core.cli.encode` |
| `encode_concepts` | `modellang_core.natural_language.concepts.encode` |
| `encode_modal` | `modellang_core.natural_language.modal.encode` |
| `encode_probability` | `modellang_core.natural_language.probability.encode` |
| `equivalent` | `modellang_core.natural_language.passages.equivalent` |
| `explore` | `modellang_core.explorer.explore` |
| `explorer_html` | `modellang_core.explorer.explorer_html` |
| `export_lean` | `modellang_core.interop.lean.export_lean` |
| `import_lean` | `modellang_core.interop.lean.import_lean` |
| `lean_roundtrip` | `modellang_core.interop.lean.roundtrip` |
| `normalize` | `modellang_core.natural_language.translation.normalize` |
| `parse` | `modellang_core.syntax.parse` |
| `reasons` | `modellang_core.natural_language.concepts.reasons` |
| `render_text` | `modellang_core.natural_language.translation.render_text` |
| `review` | `modellang_core.natural_language.translation.review` |
| `review_document` | `modellang_core.documents.review.review_document` |
| `run` | `modellang_core.execution.run` |
| `search_proofs` | `modellang_core.logic.proofs.search.search_proofs` |
| `serialize` | `modellang_core.syntax.serialize` |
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
| `dump_ir` | `modellang_core.syntax.dump_ir` |
| `infer` | `modellang_core.v1.infer` |
| `parse` | `modellang_core.syntax.parse` |
| `select` | `modellang_core.v1.select` |
| `serialize` | `modellang_core.syntax.serialize` |
| `verify` | `modellang_core.logic.horn.verify` |

[profiles example]: ../../examples/logic/profiles.model
[Deductions]: ../../examples/proofs/deductions.modelproof
[Squares]: ../../examples/proofs/squares.modelproof
[101 compatibility results]: ../../spec/compatibility-baseline.json
[40 conformance cases]: ../../spec/conformance.json
[25 SDK cases]: ../../spec/sdk-v1-cases.json
[architecture checks]: ../../tests/meta/repository/test_m_architecture.py
[inventory tool]: ../../tools/core_boundaries.py
[source inventory]: ../source-inventory.md
