<!--
domain-subpackages.md
model/docs/architecture

Copyright © 2026 Dagitali LLC.  All rights reserved.

Current domain imports, mirrored test suites, and the pre-move baseline.

Maintainer Notes
- Preserve the original measurements when adding comparisons.
- Validate canonical imports against installed packages before moving another group.
-->

# Domain Subpackage Map

Proof engines and theory revision share `modellang_core.logic`.  Probability and information theory
join algebra and expressions in `modellang_core.math`.  The natural sciences share
`modellang_core.science`.  Computer science lives in `modellang_core.tech`.  Each implementation has
a canonical module path.  The test and coverage baseline comes from revision
`431f4355f013843d8a243d8e6f56126620961196`.

- [Move Inventory](#move-inventory)
  - [Native Language Services](#native-language-services)
  - [Reasoning Services](#reasoning-services)
- [Dependencies and Compatibility](#dependencies-and-compatibility)
  - [Tool Discovery](#tool-discovery)
- [Modules That Stay at the Top Level](#modules-that-stay-at-the-top-level)
- [Test and Coverage Baseline](#test-and-coverage-baseline)
- [Public Exports](#public-exports)
- [Comparison Procedure](#comparison-procedure)

## Move Inventory

The first ten implementations moved with their dedicated suites.  Counts refer to baseline pytest
cases.  Algebra and expressions shared integration scenarios at the integration root.

| Original path | Destination | Cases |
| --- | --- | ---: |
| `modellang_core/astronomy.py` | `modellang_core/science/astronomy.py` | — |
| `tests/unit/test_u_astronomy.py` | `tests/unit/science/test_u_astronomy.py` | 1 |
| `tests/integration/test_i_astronomy.py` | `tests/integration/science/test_i_astronomy.py` | 22 |
| `modellang_core/biology.py` | `modellang_core/science/biology.py` | — |
| `tests/unit/test_u_biology.py` | `tests/unit/science/test_u_biology.py` | 1 |
| `tests/integration/test_i_biology.py` | `tests/integration/science/test_i_biology.py` | 25 |
| `modellang_core/chemistry.py` | `modellang_core/science/chemistry.py` | — |
| `tests/unit/test_u_chemistry.py` | `tests/unit/science/test_u_chemistry.py` | 36 |
| `tests/integration/test_i_chemistry.py` | `tests/integration/science/test_i_chemistry.py` | 10 |
| `modellang_core/geology.py` | `modellang_core/science/geology.py` | — |
| `tests/unit/test_u_geology.py` | `tests/unit/science/test_u_geology.py` | 1 |
| `tests/integration/test_i_geology.py` | `tests/integration/science/test_i_geology.py` | 18 |
| `modellang_core/meteorology.py` | `modellang_core/science/meteorology.py` | — |
| `tests/unit/test_u_meteorology.py` | `tests/unit/science/test_u_meteorology.py` | 5 |
| `tests/integration/test_i_meteorology.py` | `tests/integration/science/test_i_meteorology.py` | 23 |
| `modellang_core/physics.py` | `modellang_core/science/physics.py` | — |
| `tests/unit/test_u_physics.py` | `tests/unit/science/test_u_physics.py` | 30 |
| `tests/integration/test_i_physics.py` | `tests/integration/science/test_i_physics.py` | 10 |
| `modellang_core/algebra.py` | `modellang_core/math/algebra.py` | — |
| `tests/unit/test_u_algebra.py` | `tests/unit/math/test_u_algebra.py` | 23 |
| `modellang_core/category.py` | `modellang_core/math/category.py` | — |
| `tests/unit/test_u_category.py` | `tests/unit/math/test_u_category.py` | 1 |
| `tests/integration/test_i_category.py` | `tests/integration/math/test_i_category.py` | 21 |
| `modellang_core/mathematics.py` | `modellang_core/math/expressions/` | — |
| `tests/unit/test_u_mathematics.py` | `tests/unit/math/expressions/` | 63 |
| `modellang_core/computer_science.py` | `modellang_core/tech/computer_science.py` | — |
| `tests/unit/test_u_computer_science.py` | `tests/unit/tech/test_u_computer_science.py` | 1 |
| `tests/integration/test_i_computer_science.py` | `tests/integration/tech/test_i_computer_science.py` | 26 |

The subsequent math moves preserved the root exports.  The existing induction suite exercises
parsing, proof reports, storage, and the CLI, so its 44 cases now run as integration tests.  Focused
unit tests cover polynomial translation separately.

| Original path | Destination | Test coverage |
| --- | --- | --- |
| `modellang_core/integers.py` | `modellang_core/math/integers.py` | Operand checks, signed remainders, and quantified divisibility |
| `modellang_core/symbolic.py` | `modellang_core/math/symbolic.py` | Parity, undecided claims, and source locations for type conflicts |
| `modellang_core/induction.py` | `modellang_core/math/induction.py` | Exact polynomials, invalid bases, and constructor trees |
| `modellang_core/information.py` | `modellang_core/math/information.py` | Entropy, information gain, and CLI reports |
| `modellang_core/probability.py` | `modellang_core/math/probability.py` | Exact event weights, conditional probabilities, and modal queries |
| Sequence patterns in `modellang_core/discovery.py` | `modellang_core/math/sequences.py` | Exact predictions, finite support, and degree limits |

`math.distributions` owns finite tables, joint marginals, event parsing, and exact weighted masses.
`math.measures` computes Shannon expressions and compares symbolic values.  Neither imports the
probability engine or the information command.  The new unit suites are
`math/test_u_distributions.py` and `math/test_u_measures.py`.  The probability and information
integration suites exercise both helpers, including isolated calculations and invalid tables.

The scientific foundations moved with both suites.  The probability engine delegates causal
calculations to `math.causal`.  The science modules and catalog generator share `science.si`.  The
standard ontology remains at `modellang_core/stdlib/si.model`.

| Former source | Current source under `modellang_core/` | Unit and integration suites under `tests/` |
| --- | --- | --- |
| `causal.py` | `math/causal.py` | `unit/math/test_u_causal.py`, `integration/math/test_i_causal.py` |
| `si.py` | `science/si.py` | `unit/science/test_u_si.py`, `integration/science/test_i_si.py` |

The expressions package exposes `Expression` from `parser.py`.  Parsing checks names, precedence,
and natural-function calls without loading evaluation.  `structures.py` represents functions and
relations and checks table lookups.  `evaluation.py` evaluates trees over exact values or solver
terms.  `validation.py` registers declarations and attaches source locations to errors.  Run
`python -m pytest tests/unit/math/expressions tests/integration/math/test_i_expressions.py` for the
package and its CLI and SDK diagnostics.

Each math row in the preceding table has a matching `tests/unit/math/test_u_<stem>.py` and
`tests/integration/math/test_i_<stem>.py`.  Discovery and induction use
`math.sequences.fit_polynomial` to fit exact polynomials.  Discovery formats predictions for
readers.  Induction checks the recurrence against the observations and proves the base and successor
cases separately.  Architecture tests keep both math modules independent of discovery, database, and
query code.  The loader prepares discovery plans only for modules with discovery inputs.  The root
package loads `Database` and `discover` on first access.  Both appear in `dir(modellang_core)`
before they are cached in the package dictionary.

The logic package groups Horn inference, formulas, truth tables, argument explanations, proof
strategies, and search with context, modal, and fuzzy reasoning.  The `natural_language.modal`
adapter calls `logic.modal` for parsing and evaluation.  The evaluator has no dependency on the
adapter.  Probability and fuzzy logic share exact numeric parsing in `numeric_syntax.py`.  List
readers use `language.source.bullets` without importing the context evaluator.
`runtime.execution.prove` selects a proof plan and reports its outcome.  Search uses the prover
without a reverse import.  Both `runtime.reporting.search` and `cli.search.command` use
`presentation.search.format_search` to render reports.  The public `search_proofs` function returns
evidence without printing it.  Search charges the fresh solver replay to the same per-goal budget
for proofs and refutations.  Exhaustion before replay leaves the status `UNKNOWN` and the steps and
selected premises empty.

The four proof implementations and their matching unit and integration suites moved from `logic/`
into `logic/proofs/`.  The initializer loads no engines.  Search and the prover share solver helpers
for universal instantiation and countermodel evidence.  Both use strategy plans.  Strategies depend
on the `ProofContext` protocol for solver state, premise tracking, and obligation checks.  Horn
closure, formula parsing, and truth tables remain directly under `logic/`.  Use
`from modellang_core import search_proofs` for bounded search.

The modules `learning.py`, `spatial.py`, and `temporal.py` moved from `modellang_core/` to
`modellang_core/logic/`.  Learning proposes Horn facts and rules for approval.  Theory revision
reads the assumption markers.  Conjecture discovery lives in `modellang_core/discovery/`.  Spatial
constraints have a dedicated `logic/test_i_spatial.py` integration suite.  Dated snapshots, interval
boundaries, and queries combining time and space use `logic/test_i_temporal.py`.

Horn snapshot comparisons moved from `modellang_core/revision.py` to
`modellang_core/logic/revision.py`.  Each logic module has a matching suite under both
`tests/unit/logic/` and `tests/integration/logic/`.  Use `from modellang_core import close, verify`
for the public Horn operations.  Import implementation types directly, for example
`from modellang_core.logic.horn import Rule`.

Ontology services live in `modellang_core.ontology`.  Its initializer resolves `STD` and
`DEFAULT_VOCABULARY` from the package root without importing the parser.  The dictionary index,
domain modules, package manager, and lexicon share these paths in source and installed builds.

The class implementation moved from `modellang_core/concepts.py` to
`modellang_core/ontology/concepts.py`.  It expands definitions, validates signatures, and records
exclusions.  The adapter in `natural_language/concepts.py` imports `names` and `describe` from the
ontology implementation.  The implementation never imports the adapter.  Both test layers mirror
these paths with separate concept suites under `ontology/` and `natural_language/`.

Each package initializer has a mirrored `test_u_init.py`.  See the [domain suites] for commands that
run the destination paths together.  Shared helpers remain in `tests/support`.

The controlled-language implementation moved from `language.py` and `semantics.py` into
`modellang_core/natural_language/`.  Use `lexicon.py` for dictionaries and statement types,
`semantics.py` for discourse resolution, and `translation.py` for compilation, rendering,
normalization, comparison, and review.  Both test layers mirror those filenames.  The public
translation functions remain available from `modellang_core`.  Its `compile_passage` still refers to
the advanced English compiler, now in `natural_language/passages.py`.  The former
`concept_language`, `modal_language`, `probability_language`, and `time_language` adapters now live
in that package as `concepts`, `modal`, `probability`, and `time`.  Use the same paths in the unit
and integration suites.  Cross-domain scenarios remain in `ontology/test_i_concepts.py`,
`math/test_i_probability.py`, and `logic/test_i_temporal.py` under `tests/integration/`.

The interactive tools moved from the package root to `modellang_core/interactive/` with their
filenames unchanged.  The unit and integration suites mirror the move.  The graph renderer in
`interactive/explorer.py` loads `explorer.html` from the package root.  The comparison engine in
`interactive/comparison.py` evaluates each ontology independently and reports changes in support.
Python clients still use `from modellang_core import explore, explorer_html`.  Use
`from modellang_core import Repl, ProofSession` for the public classes.  The editor workbench uses
`interactive.construct` directly.  Proof construction can look up help without importing the shell
event loop.  The terminal loop lives in `cli.repl`.  Interactive sessions resolve domain engines
through `interactive.registry` and share inference parsing and reporting with the CLI through
`interactive.inference`.  Conversation parsing lives in `natural_language.conversation`.

The editor now lives in `modellang_core/editor/`.  Use `editor.document.Doc` for the source index
and `editor.workspace.Workspace` for operations across open files.  The `model-lsp` entry point
calls `editor.server.serve`.  The server uses the workbench for proof sessions.

The following paths are relative to `modellang_core/`.  The [domain suites] list the corresponding
test commands, including the command adapters under `cli/`.

| Former module | Current location |
| --- | --- |
| `database.py` | `storage/database.py` for inference and queries, plus `storage/revision.py` for revision history |
| `benchmark.py`, `migration.py`, `query.py` | Same filenames under `storage/`. Stored queries share `storage/limits.py`. |
| `exchange.py`, `graphview.py`, `lean.py` | Same filenames under `interop/`. TOON serialization moved from `exchange.py` to `interop/toon.py`. |
| `discovery.py` | `discovery/analysis.py`, `discovery/conjectures.py`, `discovery/observations.py`, `discovery/verification.py`, and `cli/discovery.py`. Stored discovery queries live in `storage/query.py`. |
| `document.py` | `documents/extraction.py`, `documents/citation.py`, `documents/review.py`, `documents/tracing.py`, and `cli/documents.py` |
| `analogy.py` | `analogy/theory.py`, `analogy/mapping.py`, `analogy/suggestion.py`, `analogy/verification.py`, `analogy/transfer.py`, and `cli/analogy.py` |
| `certificates.py` | `verification/certificates.py`, `verification/deduction.py`, `verification/horn.py`, `verification/serialization.py`, and `cli/verification.py` |

The `modellang_core.interop` package handles structured results, graph exchange, and Lean
translation.  The CLI calls `interop.structured.import_data` for mapped files.  Python callers can
pass an executed cursor to `interop.structured.from_cursor`.  Only the graph adapters load RDFLib.
The Lean command and root exports use `interop.lean` directly.  Graph exchange delegates RDF
signature and shape mapping to `interop.vocabularies` and table encoding and decoding to
`interop.toon`, which uses the shared URI validator.

SQLite persistence lives in `modellang_core.storage`.  The root `Database` export still points to
`storage.database.Database`.  Use `storage.revision` for database history and `logic.revision` for
Horn theory comparisons.  The database stores verified discovery results at load time.  Queries read
those reports without calling the discovery engine.  The database CLI stays alongside the other
command adapters.

Analogy suggestion and verification independently use mapping and theory services.  Only transfer
generates a target-only overlay after verification.  The analogy package re-exports the same three
functions as the root package.  Command parsing and terminal output remain outside the engine.

Document review and tracing share extraction and citation handling.  Neither depends on the other or
on `cli.documents`, which owns command parsing and terminal output.

The architecture checks restrict eager imports in the `distribution`, `documents`, `editor`,
`interop`, `ontology`, and `storage` initializers to the Python standard library.  They also trace
deferred imports.  The resolver must stay independent of storage and project commands, and the
standard index must stay independent of identity binding and vocabulary validation.  Position
helpers cannot load document analysis.  The workspace and workbench can use documents independently
of the language server.

### Native Language Services

Use `modellang_core.language` for native MODEL and `modellang_core.natural_language` for
controlled-language translation.  The native initializer loads no services.  The root and SDK v1
exports `parse`, `serialize`, and `dump_ir` still refer to the functions exposed by
`language.syntax`.  Direct imports of former internal modules must use the new paths.
Implementation paths start at `modellang_core/` and test paths at `tests/unit/`.  Under
`tests/integration/language/`, `test_i_syntax.py` checks root and SDK round trips and
`test_i_resolution.py` checks imported diagnostics and standard module lookup.

| Former source | Current source | Unit suite |
| --- | --- | --- |
| `modules.py` | `language/constraints.py` | `language/test_u_constraints.py` |
| `declarations.py` | `language/declarations.py` | `language/test_u_declarations.py` |
| `diagnostics.py` | `language/diagnostics.py` | `language/test_u_diagnostics.py` |
| `declarations.py` | `language/domains.py` | `language/test_u_domains.py` |
| `module_loading.py` | `language/loading.py` | `language/test_u_loading.py` |
| `module_syntax.py` | `language/module_syntax.py` | `language/test_u_module_syntax.py` |
| `syntax.py` | `language/native.py` | `language/test_u_native.py` |
| `provenance.py` | `language/provenance.py` | `language/test_u_provenance.py` |
| `syntax.py`, `declarations.py` | `language/records.py` | `language/test_u_records.py` |
| `modules.py` | `language/resolution.py` | `language/test_u_resolution.py` |
| `syntax.py` | `language/results.py` | `language/test_u_results.py` |
| `syntax.py` | `language/serialization.py` | `language/test_u_serialization.py` |
| `declarations.py` | `language/signatures.py` | `language/test_u_signatures.py` |
| `source_syntax.py` | `language/source.py` | `language/test_u_source.py` |
| `syntax.py` | `language/syntax.py` | `language/test_u_syntax.py` |
| `validation.py` | `language/validation.py` | `language/test_u_validation.py` |

Source diagnostics use only the standard library.  The shared `SDKError` is defined in
`reasoning.validation` and re-exported by `sdk.contracts`, `contracts`, and `v1`.
`language.provenance` reads existing records and source headers.  It does not import database access
or certificate assembly.  Moving it into the lightweight language package adds no cycle.

The binder uses `ontology/labels.py` for term lookup and registration.  Only standalone dictionary
validation in `ontology/vocabulary.py` needs the parser.  The label suites are
`tests/unit/ontology/test_u_labels.py` and `tests/integration/ontology/test_i_labels.py`.

### Reasoning Services

The former `conversation.py` split by responsibility.  Single-turn English translation lives in
`natural_language/conversation.py`, temporary questions in `language/composition.py`, and English
examples in `interactive/repl_help.py`.  Proof explanations belong to the answer service.

The executor calls the router before running an engine and passes the native answer to the evidence
formatter.  Neither routing nor formatting imports the executor or the other service.  The module
`reasoning/binding.py` provides shared binding and projection helpers.

| Previous module | Current module | Unit suite | Integration suite |
| --- | --- | --- | --- |
| `conversation.py` | `reasoning/answers.py` | `reasoning/test_u_answers.py` | `reasoning/test_i_answers.py` |
| `evidence.py` | `reasoning/evidence.py` | `reasoning/test_u_evidence.py` | `reasoning/test_i_evidence.py` |
| `reasoning.py` | `reasoning/execution.py` | `reasoning/test_u_execution.py` | `reasoning/test_i_execution.py` |
| `routing.py` | `reasoning/routing.py` | `reasoning/test_u_routing.py` | `reasoning/test_i_routing.py` |

The former `execution.py` served both single questions and whole programs.  The CLI passes
`modellang_core.run` to the package command so import resolution can load packages without importing
the runner.  The editor passes validated state directly to `execute_prepared`.

| Responsibility | Current module | Unit suite | Integration suite |
| --- | --- | --- | --- |
| Temporary source | `language/composition.py` | `language/test_u_composition.py` | `interactive/test_i_repl.py` |
| Binding and projection | `reasoning/binding.py` | `reasoning/test_u_binding.py` | `reasoning/test_i_execution.py` |
| Command order and proofs | `runtime/execution.py` | `runtime/test_u_execution.py` | `runtime/test_i_execution.py` |
| Terminal output | `runtime/reporting.py` | `runtime/test_u_reporting.py` | `runtime/test_i_execution.py` |

Presentation services consume structured results without dispatching commands.  Horn logic uses only
atom rendering.  The package initializer imports no formatters.  The Horn proof exporter produces
Lean source independently of formula interchange and RDF exchange.

| Previous module | Current module | Unit suite | Integration suite |
| --- | --- | --- | --- |
| `presentation.py` | `presentation/analogy.py` | `presentation/test_u_analogy.py` | `analogy/test_i_verification.py` |
| `presentation.py` | `presentation/explanations.py` | `presentation/test_u_explanations.py` | `reasoning/test_i_answers.py` |
| `rendering.py` | `presentation/rendering.py` | `presentation/test_u_rendering.py` | `test_i_negation.py` |
| `presentation.py` | `presentation/search.py` | `presentation/test_u_search.py` | `logic/proofs/test_i_search.py` |
| `presentation.py` | `interop/lean_proofs.py` | `interop/test_u_lean_proofs.py` | `interop/test_i_lean.py` |

## Dependencies and Compatibility

The first column records current imports.  The second gives a representative name used by a
consumer.  Direct internal dependencies and reverse imports include function-local and type-only
imports.  The table summarizes consumers of Horn logic and the prover.  Qualified names distinguish
adapters from engines and expression helpers from shared modules.  The CLI registry and resource
files require separate checks.

| Existing import | Example name | Imports | Imported by |
| --- | --- | --- | --- |
| `modellang_core.analogy.mapping` | `bind` | `analogy.theory`, `kernel` | `analogy.suggestion`, `analogy.transfer`, `analogy.verification`, `cli.analogy`, `interactive.explorer` |
| `modellang_core.analogy.suggestion` | `suggest_analogies` | `analogy.mapping`, `analogy.theory`, `kernel` | `analogy` |
| `modellang_core.analogy.theory` | `Theory` | `kernel`, `language.loading`, `language.records`, `language.source`, `language.validation`, `logic.formulas`, `logic.horn`, `logic.proofs.prover` | `analogy.mapping`, `analogy.suggestion`, `analogy.verification`, `interactive.explorer` |
| `modellang_core.analogy.transfer` | `transfer_analogy` | `analogy.mapping`, `analogy.verification`, `kernel`, `logic.proofs.search`, `language.validation` | `analogy` |
| `modellang_core.analogy.verification` | `verify_analogy` | `analogy.mapping`, `analogy.theory`, `kernel`, `language.source`, `language.validation`, `logic.horn`, `logic.proofs.prover`, `logic.proofs.search` | `analogy`, `analogy.transfer`, `cli.analogy`, `language.resolution` |
| `modellang_core.cli.agents` | `command` | `cli.arguments`, `cli.guide`, `cli.help`, `language.diagnostics`, `language.records`, `language.repairs`, `language.serialization`, `language.source`, `language.validation`, `logic.arguments`, `logic.truth_tables`, `verification.certificates`, `version` | `cli.main` |
| `modellang_core.cli.analogy` | `command` | `analogy`, `analogy.mapping`, `analogy.verification`, `cli.arguments`, `kernel`, `presentation.analogy` | — |
| `modellang_core.cli.arguments` | `parse_file_arguments` | `cli.help` | `cli.agents`, `cli.analogy`, `cli.category`, `cli.causal`, `cli.computer_science`, `cli.database`, `cli.discovery`, `cli.documents`, `cli.fuzzy`, `cli.inspection`, `cli.main`, `cli.meteorology`, `cli.passages`, `cli.probability`, `cli.reasoning`, `cli.repairs`, `cli.repl`, `cli.reporting`, `cli.sdk`, `cli.search`, `cli.selftest`, `cli.si` |
| `modellang_core.cli.astronomy` | `command` | `cli.reporting`, `interactive.registry`, `language.validation` | — |
| `modellang_core.cli.biology` | `command` | `cli.reporting`, `language.validation`, `science.biology` | — |
| `modellang_core.cli.category` | `command` | `cli.arguments`, `cli.reporting`, `interactive.registry`, `language.validation` | — |
| `modellang_core.cli.causal` | `command` | `cli.arguments`, `cli.reporting`, `interactive.registry`, `language.validation` | — |
| `modellang_core.cli.chemistry` | `command` | `cli.reporting`, `science.chemistry` | — |
| `modellang_core.cli.computer_science` | `command` | `cli.arguments`, `cli.reporting`, `interactive.registry`, `language.validation` | — |
| `modellang_core.cli.database` | `command` | `cli.arguments`, `storage.benchmark`, `storage.database` | — |
| `modellang_core.cli.discovery` | `command` | `cli.arguments`, `discovery.analysis` | — |
| `modellang_core.cli.documents` | `command` | `cli.arguments`, `documents.review`, `documents.tracing` | — |
| `modellang_core.cli.fuzzy` | `command` | `cli.arguments`, `cli.reporting`, `interactive.registry`, `language.validation`, `numeric_syntax` | — |
| `modellang_core.cli.geology` | `command` | `cli.reporting`, `interactive.registry`, `language.validation` | — |
| `modellang_core.cli.guide` | `topic` | `language.introspection` | `cli.agents` |
| `modellang_core.cli.help` | `show_help` | — | `cli.agents`, `cli.arguments`, `cli.main` |
| `modellang_core.cli.information` | `command` | `cli.reporting`, `interactive.registry`, `language.validation` | — |
| `modellang_core.cli.inspection` | `command` | `cli.arguments`, `editor.workspace`, `language.introspection`, `language.records`, `language.source`, `language.validation`, `logic.formulas`, `logic.truth_tables`, `math.expressions`, `math.expressions.evaluation`, `math.expressions.structures`, `ontology.standard_library`, `reasoning.routing`, `science.si`, `verification.certificates` | — |
| `modellang_core.cli.main` | `main` | `cli.agents`, `cli.arguments`, `cli.help`, `cli.registry`, `cli.repl`, `cli.verification`, `distribution.packages`, `editor.server`, `interop.exchange`, `interop.graphview`, `interop.structured`, `language.diagnostics`, `language.repairs`, `language.syntax`, `natural_language.basic`, `natural_language.concepts`, `natural_language.passages`, `natural_language.time`, `natural_language.translation`, `ontology.standard_library`, `runtime.execution`, `version` | `__main__`, `cli` |
| `modellang_core.cli.meteorology` | `command` | `cli.arguments`, `cli.reporting`, `interactive.registry`, `language.validation` | — |
| `modellang_core.cli.modal` | `command` | `cli.reporting`, `language.syntax`, `natural_language.modal` | — |
| `modellang_core.cli.passages` | `command` | `cli.arguments`, `natural_language.passages`, `natural_language.time` | — |
| `modellang_core.cli.physics` | `command` | `cli.reporting`, `science.physics` | — |
| `modellang_core.cli.probability` | `command` | `cli.arguments`, `kernel`, `language.syntax`, `math.probability`, `natural_language.probability` | — |
| `modellang_core.cli.reasoning` | `command` | `cli.arguments`, `interactive.inference`, `reasoning.validation` | — |
| `modellang_core.cli.registry` | `command_module` | — | `cli.main` |
| `modellang_core.cli.repairs` | `command` | `cli.arguments`, `language.repairs`, `ontology` | — |
| `modellang_core.cli.repl` | `command` | `cli.arguments`, `interactive.repl`, `interactive.repl_help` | `cli.main` |
| `modellang_core.cli.reporting` | `run_report` | `cli.arguments` | `cli.astronomy`, `cli.biology`, `cli.category`, `cli.causal`, `cli.chemistry`, `cli.computer_science`, `cli.fuzzy`, `cli.geology`, `cli.information`, `cli.meteorology`, `cli.modal`, `cli.physics`, `cli.truth_tables` |
| `modellang_core.cli.sdk` | `command` | `cli.arguments`, `sdk.mcp`, `sdk.protocol`, `sdk.rest` | — |
| `modellang_core.cli.search` | `command` | `cli.arguments`, `logic.proofs.search`, `presentation.search` | — |
| `modellang_core.cli.selftest` | `command` | `cli.arguments`, `reasoning.execution`, `reasoning.routing`, `science.si`, `v1` | — |
| `modellang_core.cli.si` | `command` | `cli.arguments`, `science.si` | — |
| `modellang_core.cli.truth_tables` | `command` | `cli.reporting`, `language.records`, `language.validation`, `logic.truth_tables` | — |
| `modellang_core.cli.verification` | `dispatch` | `interop.lean`, `interop.lean_proofs`, `kernel`, `language.provenance`, `language.records`, `language.serialization`, `language.source`, `language.validation`, `logic.arguments`, `logic.truth_tables`, `presentation.explanations`, `verification.certificates`, `verification.serialization` | `cli.main` |
| `modellang_core.discovery.analysis` | `analyze` | `discovery.observations`, `discovery.verification`, `language.records`, `language.syntax`, `language.validation`, `logic.horn`, `logic.proofs.prover`, `math.sequences` | `cli.discovery`, `storage.database` |
| `modellang_core.discovery.conjectures` | `prepare` | `language.records`, `language.source`, `lexical`, `logic.formulas`, `logic.horn`, `math.sequences` | `language.resolution` |
| `modellang_core.discovery.observations` | `summarize` | `logic.horn` | `discovery.analysis` |
| `modellang_core.discovery.verification` | `check_goal` | `logic.horn`, `logic.proofs.prover` | `discovery.analysis` |
| `modellang_core.distribution.packages` | `Project` | `distribution.resolver`, `distribution.storage`, `distribution.trust`, `kernel`, `language.records`, `language.serialization`, `language.validation`, `logic.horn`, `ontology`, `ontology.identity`, `ontology.standard_library`, `ontology.vocabulary` | `cli.main`, `editor.document`, `editor.workspace`, `language.loading` |
| `modellang_core.distribution.resolver` | `Resolver` | `kernel`, `language.module_syntax` | `distribution.packages`, `distribution.storage`, `distribution.trust` |
| `modellang_core.distribution.storage` | `read_lock` | `distribution.resolver`, `kernel` | `distribution.packages` |
| `modellang_core.distribution.trust` | `verify_publishers` | `distribution.resolver`, `kernel` | `distribution.packages` |
| `modellang_core.documents.citation` | `citations` | `kernel`, `language.source`, `lexical` | `documents.review`, `documents.tracing`, `language.resolution` |
| `modellang_core.documents.extraction` | `extract` | `kernel`, `natural_language.passages` | `documents.review`, `documents.tracing` |
| `modellang_core.documents.review` | `review_document` | `documents.citation`, `documents.extraction`, `kernel`, `language.validation` | `cli.documents` |
| `modellang_core.documents.tracing` | `trace_document` | `documents.citation`, `documents.extraction`, `kernel`, `language.validation` | `cli.documents` |
| `modellang_core.editor.document` | `Doc` | `distribution.packages`, `editor.positions`, `language.diagnostics`, `language.loading`, `language.repairs`, `language.source`, `language.validation`, `lexical`, `ontology`, `ontology.standard_library`, `presentation.explanations`, `runtime.execution`, `verification.certificates` | `editor.server`, `editor.workbench`, `editor.workspace` |
| `modellang_core.editor.positions` | `span` | `ontology` | `editor.document`, `editor.server`, `editor.workspace` |
| `modellang_core.editor.server` | `serve` | `editor.document`, `editor.positions`, `editor.workbench`, `editor.workspace`, `language.repairs`, `lexical`, `version` | `cli.main` |
| `modellang_core.editor.workbench` | `Workbench` | `editor.document`, `interactive.construct`, `interactive.explorer`, `kernel` | `editor.server` |
| `modellang_core.editor.workspace` | `Workspace` | `distribution.packages`, `editor.document`, `editor.positions`, `language.introspection`, `language.syntax`, `lexical`, `math.probability`, `ontology`, `ontology.concepts`, `ontology.standard_library`, `ontology.vocabulary` | `cli.inspection`, `editor.server` |
| `modellang_core.interactive.comparison` | `compare_versions` | `language.provenance`, `language.validation`, `logic.horn`, `logic.learning`, `logic.proofs.prover`, `logic.proofs.solver`, `presentation.rendering` | `interactive.explorer` |
| `modellang_core.interactive.construct` | `ProofSession` | `interactive.repl_help`, `kernel`, `language.provenance`, `language.validation`, `logic.horn`, `presentation.rendering`, `verification.certificates`, `verification.horn` | `editor.workbench`, `interactive.repl` |
| `modellang_core.interactive.discourse` | `Context` | `kernel`, `lexical`, `logic.horn`, `natural_language.conversation`, `natural_language.lexicon`, `natural_language.passages`, `ontology.vocabulary`, `science.biology` | `interactive.repl` |
| `modellang_core.interactive.explorer` | `explore` | `analogy.mapping`, `analogy.theory`, `interactive.comparison`, `kernel`, `language.loading`, `language.provenance`, `language.source`, `language.validation`, `logic.horn`, `logic.proofs.search`, `presentation.rendering` | `editor.workbench`, `interactive.repl` |
| `modellang_core.interactive.inference` | `infer` | `reasoning.evidence`, `reasoning.execution`, `reasoning.routing`, `reasoning.validation` | `cli.reasoning`, `interactive.repl` |
| `modellang_core.interactive.registry` | `evaluate` | `logic.horn` | `cli.astronomy`, `cli.category`, `cli.causal`, `cli.computer_science`, `cli.fuzzy`, `cli.geology`, `cli.information`, `cli.meteorology`, `interactive.repl` |
| `modellang_core.interactive.repl` | `Repl` | `interactive.construct`, `interactive.discourse`, `interactive.explorer`, `interactive.inference`, `interactive.registry`, `interactive.repl_help`, `kernel`, `language.composition`, `language.serialization`, `language.validation`, `logic.horn`, `logic.learning`, `logic.revision`, `natural_language.modal`, `ontology`, `ontology.standard_library`, `reasoning.answers`, `reasoning.binding`, `runtime.execution`, `science.biology`, `science.chemistry`, `science.physics`, `science.si` | `cli.repl` |
| `modellang_core.interactive.repl_help` | `lookup` | — | `cli.repl`, `interactive.construct`, `interactive.repl` |
| `modellang_core.interop.exchange` | `build` | `interop.toon`, `interop.vocabularies`, `language.syntax`, `language.validation`, `logic.horn`, `ontology.identity` | `cli.main`, `interop.graphview` |
| `modellang_core.interop.graphview` | `diff` | `interop.exchange` | `cli.main` |
| `modellang_core.interop.lean` | `export_lean` | `kernel`, `language.records`, `language.source`, `language.validation`, `lexical`, `parsing` | `cli.verification` |
| `modellang_core.interop.lean_proofs` | `lean` | — | `cli.verification` |
| `modellang_core.interop.structured` | `import_data` | `language.records`, `language.validation`, `lexical`, `ontology.identity` | `cli.main` |
| `modellang_core.interop.toon` | `from_toon` | `ontology.identity` | `interop.exchange` |
| `modellang_core.interop.vocabularies` | `normalize` | — | `interop.exchange` |
| `modellang_core.language.composition` | `merge` | `kernel`, `language.source` | `interactive.repl`, `reasoning.binding` |
| `modellang_core.language.constraints` | `validate` | `language.records`, `language.source`, `logic.horn`, `logic.spatial`, `ontology.concepts`, `science.biology`, `science.geology` | `language.resolution`, `language.validation`, `logic.temporal`, `storage.database` |
| `modellang_core.language.declarations` | `bind` | `language.domains`, `language.records`, `language.signatures`, `language.source`, `lexical`, `logic.formulas`, `logic.proofs.strategies`, `math.symbolic`, `ontology.concepts`, `ontology.labels` | `language.loading` |
| `modellang_core.language.diagnostics` | `SourceError` | — | `cli.agents`, `cli.main`, `editor.document`, `language.loading`, `language.repairs`, `language.resolution`, `natural_language.translation`, `ontology.identity`, `ontology.vocabulary`, `reasoning.validation` |
| `modellang_core.language.domains` | `register` | `language.records`, `language.source`, `logic.contexts`, `logic.spatial`, `logic.temporal`, `math.algebra`, `math.category`, `math.expressions.validation`, `science.astronomy`, `science.biology`, `science.chemistry`, `science.geology`, `science.meteorology`, `science.physics`, `tech.computer_science` | `language.declarations` |
| `modellang_core.language.introspection` | `grammar` | `language.source`, `logic.formulas` | `cli.guide`, `cli.inspection`, `editor.workspace`, `language.repairs` |
| `modellang_core.language.loading` | `load` | `distribution.packages`, `language.declarations`, `language.diagnostics`, `language.module_syntax`, `language.records`, `language.source`, `lexical`, `ontology`, `ontology.standard_library` | `analogy.theory`, `editor.document`, `interactive.explorer`, `language.resolution` |
| `modellang_core.language.module_syntax` | `split` | `language.native`, `language.records`, `language.source`, `lexical`, `logic.formulas`, `logic.frames`, `math.expressions.parser`, `numeric_syntax` | `distribution.resolver`, `language.loading`, `language.resolution` |
| `modellang_core.language.native` | `compile_native` | `language.records`, `language.serialization`, `language.source`, `lexical`, `logic.horn`, `ontology.concepts` | `language.module_syntax`, `language.resolution`, `language.syntax` |
| `modellang_core.language.provenance` | `manifest` | `language.records`, `language.source`, `logic.horn` | `cli.verification`, `interactive.comparison`, `interactive.construct`, `interactive.explorer`, `storage.database`, `verification.certificates` |
| `modellang_core.language.records` | `Module` | `language.results`, `language.serialization`, `language.source`, `lexical`, `logic.horn`, `ontology.labels` | `analogy.theory`, `cli.agents`, `cli.inspection`, `cli.truth_tables`, `cli.verification`, `discovery.analysis`, `discovery.conjectures`, `distribution.packages`, `interop.lean`, `interop.structured`, `language.constraints`, `language.declarations`, `language.domains`, `language.loading`, `language.module_syntax`, `language.native`, `language.provenance`, `language.repairs`, `language.resolution`, `language.signatures`, `language.syntax`, `language.validation`, `logic.arguments`, `logic.formulas`, `logic.frames`, `logic.proofs.prover`, `logic.proofs.strategies`, `logic.spatial`, `logic.temporal`, `logic.truth_tables`, `math.algebra`, `math.category`, `math.expressions.parser`, `math.expressions.validation`, `math.probability`, `natural_language.lexicon`, `natural_language.translation`, `ontology.concepts`, `ontology.identity`, `ontology.vocabulary`, `reasoning.execution`, `science.astronomy`, `science.biology`, `science.chemistry`, `science.geology`, `science.meteorology`, `tech.computer_science` |
| `modellang_core.language.repairs` | `diagnose` | `language.diagnostics`, `language.introspection`, `language.records`, `language.serialization`, `language.validation`, `lexical` | `cli.agents`, `cli.main`, `cli.repairs`, `editor.document`, `editor.server` |
| `modellang_core.language.resolution` | `link` | `analogy.verification`, `discovery.conjectures`, `documents.citation`, `language.constraints`, `language.diagnostics`, `language.loading`, `language.module_syntax`, `language.native`, `language.records`, `language.results`, `language.source`, `lexical`, `logic.formulas`, `logic.frames`, `logic.fuzzy`, `logic.horn`, `logic.modal`, `logic.temporal`, `math.induction`, `math.probability`, `natural_language.probability`, `ontology.identity`, `science.biology`, `verification.horn` | `language.syntax` |
| `modellang_core.language.results` | `DomainResults` | `math.category`, `science.meteorology`, `science.physics`, `tech.computer_science` | `language.records`, `language.resolution`, `language.syntax`, `logic.fuzzy`, `math.distributions`, `math.probability`, `reasoning.evidence`, `sdk.contracts` |
| `modellang_core.language.serialization` | `render` | `lexical`, `logic.horn` | `cli.agents`, `cli.verification`, `distribution.packages`, `interactive.repl`, `language.native`, `language.records`, `language.repairs`, `language.syntax`, `logic.learning`, `logic.revision` |
| `modellang_core.language.signatures` | `read_schema` | `language.records`, `language.source`, `logic.formulas` | `language.declarations` |
| `modellang_core.language.source` | `tree` | `lexical`, `logic.horn` | `analogy.theory`, `analogy.verification`, `cli.agents`, `cli.inspection`, `cli.verification`, `discovery.conjectures`, `documents.citation`, `editor.document`, `interactive.explorer`, `interop.lean`, `language.composition`, `language.constraints`, `language.declarations`, `language.domains`, `language.introspection`, `language.loading`, `language.module_syntax`, `language.native`, `language.provenance`, `language.records`, `language.resolution`, `language.signatures`, `language.syntax`, `language.validation`, `logic.contexts`, `logic.formulas`, `logic.frames`, `logic.fuzzy`, `logic.learning`, `logic.proofs.prover`, `logic.proofs.strategies`, `logic.revision`, `logic.spatial`, `logic.temporal`, `math.algebra`, `math.category`, `math.causal`, `math.distributions`, `math.expressions.validation`, `math.probability`, `natural_language.probability`, `natural_language.time`, `natural_language.translation`, `ontology.concepts`, `ontology.identity`, `ontology.labels`, `ontology.standard_library`, `science.astronomy`, `science.biology`, `science.chemistry`, `science.geology`, `science.meteorology`, `science.physics`, `storage.query`, `tech.computer_science` |
| `modellang_core.language.syntax` | `parse` | `language.native`, `language.records`, `language.resolution`, `language.results`, `language.serialization`, `language.source`, `lexical`, `logic.horn` | `cli.main`, `cli.modal`, `cli.probability`, `discovery.analysis`, `editor.workspace`, `interop.exchange`, `language.validation`, `natural_language.basic`, `natural_language.concepts`, `natural_language.passages`, `natural_language.time`, `natural_language.translation`, `ontology.vocabulary`, `storage.database`, `v1` |
| `modellang_core.language.validation` | `prepare` | `language.constraints`, `language.records`, `language.source`, `language.syntax`, `logic.horn`, `logic.proofs.prover` | `analogy.theory`, `analogy.transfer`, `analogy.verification`, `cli.agents`, `cli.astronomy`, `cli.biology`, `cli.category`, `cli.causal`, `cli.computer_science`, `cli.fuzzy`, `cli.geology`, `cli.information`, `cli.inspection`, `cli.meteorology`, `cli.truth_tables`, `cli.verification`, `discovery.analysis`, `distribution.packages`, `documents.review`, `documents.tracing`, `editor.document`, `interactive.comparison`, `interactive.construct`, `interactive.explorer`, `interactive.repl`, `interop.exchange`, `interop.lean`, `interop.structured`, `language.repairs`, `logic.proofs.search`, `logic.revision`, `natural_language.concepts`, `natural_language.passages`, `natural_language.translation`, `reasoning.binding`, `reasoning.execution`, `runtime.execution`, `runtime.reporting`, `sdk.requests` |
| `modellang_core.logic.arguments` | `explain_arguments` | `language.records`, `logic.truth_tables` | `cli.agents`, `cli.verification` |
| `modellang_core.logic.contexts` | `evaluate` | `language.source`, `lexical`, `logic.proofs.solver`, `parsing` | `language.domains` |
| `modellang_core.logic.formulas` | `Parser` | `language.records`, `language.source`, `lexical`, `math.expressions`, `parsing` | `analogy.theory`, `cli.inspection`, `discovery.conjectures`, `language.declarations`, `language.introspection`, `language.module_syntax`, `language.resolution`, `language.signatures`, `logic.truth_tables`, `reasoning.execution` |
| `modellang_core.logic.frames` | `validate_frame` | `kernel`, `language.records`, `language.source`, `lexical`, `parsing` | `language.module_syntax`, `language.resolution`, `logic.modal`, `natural_language.modal` |
| `modellang_core.logic.fuzzy` | `grade` | `kernel`, `language.results`, `language.source`, `lexical`, `logic.horn`, `numeric_syntax` | `language.resolution`, `reasoning.execution` |
| `modellang_core.logic.horn` | `close` | `lexical`, `presentation.rendering` | Package exports, domain modules, and shared engines |
| `modellang_core.logic.inference` | `extend` | `logic.horn` | `storage.database`, `storage.migration` |
| `modellang_core.logic.learning` | `propose` | `kernel`, `language.serialization`, `language.source`, `logic.horn` | `interactive.comparison`, `interactive.repl`, `logic.revision`, `reasoning.answers` |
| `modellang_core.logic.modal` | `Checker` | `kernel`, `lexical`, `logic.frames`, `logic.proofs.solver`, `numeric_syntax`, `parsing` | `language.resolution`, `math.distributions`, `math.probability`, `natural_language.modal`, `reasoning.execution`, `storage.database` |
| `modellang_core.logic.proofs.prover` | `Prover` | `language.records`, `language.source`, `logic.horn`, `logic.proofs.solver`, `logic.proofs.strategies`, `math.expressions.evaluation`, `math.symbolic`, `presentation.rendering` | Validation, execution, and proof consumers |
| `modellang_core.logic.revision` | `Snapshot` | `kernel`, `language.serialization`, `language.source`, `language.validation`, `logic.horn`, `logic.learning`, `logic.proofs.search` | `interactive.repl` |
| `modellang_core.logic.proofs.search` | `search_proofs` | `language.validation`, `logic.horn`, `logic.proofs.prover`, `logic.proofs.solver`, `logic.proofs.strategies`, `presentation.rendering` | `analogy.transfer`, `analogy.verification`, `cli.search`, `interactive.explorer`, `logic.revision`, `reasoning.answers`, `runtime.execution`, `storage.database` |
| `modellang_core.logic.proofs.solver` | `check_claim` | None | `interactive.comparison`, `logic.contexts`, `logic.modal`, `logic.proofs.prover`, `logic.proofs.search`, `logic.temporal` |
| `modellang_core.logic.proofs.strategies` | `build` | `kernel`, `language.records`, `language.source`, `math.expressions`, `math.expressions.evaluation` | `language.declarations`, `logic.proofs.prover`, `logic.proofs.search`, `runtime.execution` |
| `modellang_core.logic.spatial` | `check` | `language.records`, `language.source`, `logic.horn` | `language.constraints`, `language.domains` |
| `modellang_core.logic.temporal` | `day` | `language.constraints`, `language.records`, `language.source`, `lexical`, `logic.horn`, `logic.proofs.prover`, `logic.proofs.solver` | `language.domains`, `language.resolution`, `natural_language.time`, `storage.query` |
| `modellang_core.logic.truth_tables` | `truth_table` | `language.records`, `logic.formulas` | `cli.agents`, `cli.inspection`, `cli.truth_tables`, `cli.verification`, `logic.arguments` |
| `modellang_core.math.algebra` | `polynomial` | `kernel`, `language.records`, `language.source`, `lexical`, `math.expressions.parser`, `parsing` | `language.domains` |
| `modellang_core.math.category` | `check_table` | `kernel`, `language.records`, `language.source`, `lexical`, `logic.horn`, `ontology` | `language.domains`, `language.results` |
| `modellang_core.math.distributions` | `Distribution` | `kernel`, `language.results`, `language.source`, `lexical`, `logic.modal`, `numeric_syntax` | `math.information`, `math.measures`, `math.probability` |
| `modellang_core.math.expressions` | `Expression` | `math.expressions.parser` | `cli.inspection`, `logic.formulas`, `logic.proofs.strategies` |
| `modellang_core.math.expressions.evaluation` | `evaluate` | `kernel`, `math.expressions.parser`, `math.expressions.structures`, `math.integers`, `parsing` | `cli.inspection`, `logic.proofs.prover`, `logic.proofs.strategies`, `math.expressions.validation` |
| `modellang_core.math.expressions.parser` | `Expression` | `kernel`, `language.records`, `lexical`, `math.integers`, `parsing` | `language.module_syntax`, `math.algebra`, `math.expressions`, `math.expressions.evaluation`, `math.expressions.validation` |
| `modellang_core.math.expressions.structures` | `Table` | `kernel` | `cli.inspection`, `math.expressions.evaluation`, `math.expressions.validation` |
| `modellang_core.math.expressions.validation` | `setup` | `kernel`, `language.records`, `language.source`, `lexical`, `math.expressions.evaluation`, `math.expressions.parser`, `math.expressions.structures`, `math.integers`, `numeric_syntax` | `language.domains` |
| `modellang_core.math.induction` | `collect` | `kernel`, `lexical`, `math.sequences` | `language.resolution` |
| `modellang_core.math.information` | `entropy` | `kernel`, `logic.horn`, `math.distributions`, `math.measures`, `numeric_syntax` | — |
| `modellang_core.math.integers` | `compute` | No internal imports | `math.expressions.evaluation`, `math.expressions.parser`, `math.expressions.validation` |
| `modellang_core.math.causal` | `evaluate` | `kernel`, `language.source`, `lexical`, `logic.horn`, `numeric_syntax` | `math.probability` |
| `modellang_core.math.measures` | `evaluate` | `kernel`, `math.distributions` | `math.information`, `math.probability` |
| `modellang_core.math.probability` | `Engine` | `kernel`, `language.records`, `language.results`, `language.source`, `lexical`, `logic.modal`, `math.causal`, `math.distributions`, `math.measures`, `numeric_syntax` | `cli.probability`, `editor.workspace`, `language.resolution`, `reasoning.execution`, `storage.database`, `storage.query` |
| `modellang_core.math.sequences` | `patterns` | No internal imports | `discovery.analysis`, `discovery.conjectures`, `math.induction` |
| `modellang_core.math.symbolic` | `formula` | `lexical` | `language.declarations`, `logic.proofs.prover`, `natural_language.passages` |
| `modellang_core.natural_language.basic` | `encode` | `language.syntax`, `lexical`, `logic.horn`, `natural_language.passages`, `presentation.rendering` | `cli.main` |
| `modellang_core.natural_language.concepts` | `encode` | `language.syntax`, `language.validation`, `lexical`, `logic.horn`, `natural_language.translation`, `ontology.concepts` | `cli.main` |
| `modellang_core.natural_language.conversation` | `translate` | `lexical`, `natural_language.passages` | `interactive.discourse` |
| `modellang_core.natural_language.lexicon` | `Lexicon` | `language.records`, `lexical`, `ontology`, `ontology.vocabulary`, `presentation.rendering` | `interactive.discourse`, `natural_language.semantics`, `natural_language.translation` |
| `modellang_core.natural_language.modal` | `encode` | `kernel`, `lexical`, `logic.frames`, `logic.horn`, `logic.modal` | `cli.modal`, `interactive.repl` |
| `modellang_core.natural_language.passages` | `compile_passage` | `language.syntax`, `language.validation`, `lexical`, `logic.proofs.prover`, `math.symbolic`, `presentation.rendering` | `cli.main`, `cli.passages`, `documents.extraction`, `interactive.discourse`, `natural_language.basic`, `natural_language.conversation` |
| `modellang_core.natural_language.probability` | `encode` | `kernel`, `language.source`, `lexical`, `numeric_syntax` | `cli.probability`, `language.resolution` |
| `modellang_core.natural_language.semantics` | `read` | `natural_language.lexicon`, `ontology.vocabulary` | `natural_language.translation` |
| `modellang_core.natural_language.time` | `compile_time` | `language.source`, `language.syntax`, `lexical`, `logic.temporal` | `cli.main`, `cli.passages` |
| `modellang_core.natural_language.translation` | `compile_text` | `language.diagnostics`, `language.records`, `language.source`, `language.syntax`, `language.validation`, `lexical`, `logic.horn`, `logic.proofs.prover`, `natural_language.lexicon`, `natural_language.semantics`, `ontology.vocabulary` | `cli.main`, `natural_language.concepts` |
| `modellang_core.ontology.concepts` | `definition` | `language.records`, `language.source`, `lexical`, `logic.horn` | `editor.workspace`, `language.constraints`, `language.declarations`, `language.native`, `natural_language.concepts` |
| `modellang_core.ontology.identity` | `align` | `language.diagnostics`, `language.records`, `language.source`, `lexical`, `logic.horn` | `distribution.packages`, `interop.exchange`, `interop.structured`, `interop.toon`, `language.resolution` |
| `modellang_core.ontology.labels` | `dictionary_terms` | `language.source`, `lexical`, `ontology`, `ontology.standard_library` | `language.declarations`, `language.records`, `ontology.vocabulary` |
| `modellang_core.ontology.standard_library` | `search` | `language.source`, `lexical`, `ontology` | `cli.inspection`, `cli.main`, `distribution.packages`, `editor.document`, `editor.workspace`, `interactive.repl`, `language.loading`, `ontology.labels` |
| `modellang_core.ontology.vocabulary` | `validate_dictionary` | `language.diagnostics`, `language.records`, `language.syntax`, `ontology.labels` | `distribution.packages`, `editor.workspace`, `interactive.discourse`, `natural_language.lexicon`, `natural_language.semantics`, `natural_language.translation` |
| `modellang_core.presentation.analogy` | `display_analogy` | — | `cli.analogy`, `runtime.reporting` |
| `modellang_core.presentation.explanations` | `explain` | `presentation.rendering` | `cli.verification`, `editor.document`, `reasoning.answers` |
| `modellang_core.presentation.rendering` | `render` | — | `interactive.comparison`, `interactive.construct`, `interactive.explorer`, `logic.horn`, `logic.proofs.prover`, `logic.proofs.search`, `natural_language.basic`, `natural_language.lexicon`, `natural_language.passages`, `presentation.explanations`, `reasoning.answers`, `runtime.execution`, `runtime.reporting`, `science.biology` |
| `modellang_core.presentation.search` | `format_search` | — | `cli.search`, `runtime.reporting` |
| `modellang_core.reasoning.answers` | `answer` | `logic.horn`, `logic.learning`, `logic.proofs.prover`, `logic.proofs.search`, `presentation.explanations`, `presentation.rendering`, `verification.certificates` | `interactive.repl`, `reasoning.execution` |
| `modellang_core.reasoning.binding` | `bind` | `kernel`, `language.composition`, `language.validation`, `logic.horn`, `logic.proofs.prover` | `interactive.repl`, `reasoning.execution`, `runtime.execution` |
| `modellang_core.reasoning.evidence` | `Result` | `language.results`, `reasoning.results` | `interactive.inference`, `reasoning.execution` |
| `modellang_core.reasoning.execution` | `execute` | `language.records`, `language.validation`, `logic.formulas`, `logic.fuzzy`, `logic.modal`, `math.probability`, `reasoning.answers`, `reasoning.binding`, `reasoning.evidence`, `reasoning.results`, `reasoning.routing`, `reasoning.validation` | `cli.selftest`, `interactive.inference`, `sdk.requests`, `v1` |
| `modellang_core.reasoning.results` | `InferResult` | — | `reasoning.evidence`, `reasoning.execution`, `reasoning.routing`, `sdk.contracts` |
| `modellang_core.reasoning.validation` | `model_errors` | `language.diagnostics` | `cli.reasoning`, `interactive.inference`, `reasoning.execution`, `reasoning.routing`, `sdk.contracts`, `sdk.requests` |
| `modellang_core.reasoning.routing` | `Request` | `lexical`, `numeric_syntax`, `reasoning.results`, `reasoning.validation` | `cli.inspection`, `cli.selftest`, `interactive.inference`, `reasoning.execution`, `v1` |
| `modellang_core.science.physics` | `SYMBOLS` | `language.source`, `science.si` | `cli.physics`, `interactive.repl`, `language.domains`, `language.results` |
| `modellang_core.science.chemistry` | `ELEMENTS` | `language.records`, `language.source`, `lexical`, `ontology`, `science.si` | `cli.chemistry`, `interactive.repl`, `language.domains` |
| `modellang_core.runtime.execution` | `run` | `language.validation`, `logic.horn`, `logic.proofs.prover`, `logic.proofs.search`, `logic.proofs.strategies`, `presentation.rendering`, `reasoning.binding`, `runtime.reporting` | `cli.main`, `editor.document`, `interactive.repl` |
| `modellang_core.runtime.reporting` | `report` | `language.validation`, `logic.horn`, `presentation.analogy`, `presentation.rendering`, `presentation.search` | `runtime.execution` |
| `modellang_core.science.astronomy` | `BODIES` | `kernel`, `language.records`, `language.source`, `lexical`, `logic.horn`, `ontology`, `science.si` | `language.domains` |
| `modellang_core.science.geology` | `KINDS` | `kernel`, `language.records`, `language.source`, `lexical`, `logic.horn`, `ontology`, `science.si` | `language.constraints`, `language.domains` |
| `modellang_core.science.meteorology` | `Reading` | `kernel`, `language.records`, `language.source`, `lexical`, `logic.horn`, `ontology`, `science.si` | `language.domains`, `language.results` |
| `modellang_core.sdk.contracts` | `CheckResult` | `language.results`, `reasoning.results`, `reasoning.validation` | `contracts`, `sdk.requests`, `v1` |
| `modellang_core.sdk.mcp` | `serve` | `sdk.protocol`, `sdk.service`, `version` | `cli.sdk` |
| `modellang_core.sdk.protocol` | `serve` | `v1` | `cli.sdk`, `sdk.mcp`, `sdk.rest`, `sdk.service` |
| `modellang_core.sdk.requests` | `resolve_input` | `language.validation`, `reasoning.execution`, `reasoning.validation`, `sdk.contracts` | `v1` |
| `modellang_core.sdk.rest` | `Server` | `sdk.protocol`, `sdk.service` | `cli.sdk` |
| `modellang_core.sdk.service` | `Service` | `sdk.protocol` | `sdk.mcp`, `sdk.rest` |
| `modellang_core.storage.benchmark` | `measure` | `kernel`, `storage.database` | `cli.database` |
| `modellang_core.storage.database` | `Database` | `discovery.analysis`, `kernel`, `language.constraints`, `language.provenance`, `language.syntax`, `logic.horn`, `logic.inference`, `logic.modal`, `logic.proofs.prover`, `logic.proofs.search`, `math.probability`, `storage.migration`, `storage.query`, `storage.revision` | `cli.database`, `storage.benchmark` |
| `modellang_core.storage.limits` | `row_limit` | `kernel` | `storage.query` |
| `modellang_core.storage.migration` | `migrate` | `kernel`, `logic.horn`, `logic.inference`, `storage.revision` | `storage.database` |
| `modellang_core.storage.query` | `execute` | `kernel`, `language.source`, `lexical`, `logic.horn`, `logic.temporal`, `math.probability`, `storage.limits`, `storage.revision` | `storage.database` |
| `modellang_core.storage.revision` | `RevisionStore` | `kernel`, `logic.horn` | `storage.database`, `storage.migration`, `storage.query` |
| `modellang_core.tech.computer_science` | `search` | `kernel`, `language.records`, `language.source`, `lexical`, `logic.horn`, `ontology` | `language.domains`, `language.results` |
| `modellang_core.verification.certificates` | `certificate` | `kernel`, `language.provenance`, `logic.horn`, `verification.deduction`, `verification.horn` | `cli.agents`, `cli.inspection`, `cli.verification`, `editor.document`, `interactive.construct`, `reasoning.answers` |
| `modellang_core.verification.deduction` | `deduction_payload` | `kernel` | `verification.certificates` |
| `modellang_core.verification.horn` | `derive` | `kernel`, `logic.horn` | `interactive.construct`, `language.resolution`, `verification.certificates` |
| `modellang_core.verification.serialization` | `output` | `kernel` | `cli.verification` |
| `modellang_core.science.biology` | `PHRASES` | `kernel`, `language.records`, `language.source`, `lexical`, `logic.horn`, `ontology`, `presentation.rendering` | `cli.biology`, `interactive.discourse`, `interactive.repl`, `language.constraints`, `language.domains`, `language.resolution` |
| `modellang_core.science.si` | `parse_unit` | — | `cli.inspection`, `cli.selftest`, `cli.si`, `interactive.repl`, `science.astronomy`, `science.chemistry`, `science.geology`, `science.meteorology`, `science.physics` |

Update direct imports to use the qualified package names.  The pilot's `physical_sciences` directory
is now `science`, and the former `mathematics.py` is `math/expressions/`.  Use `import math` for
Python's standard library.

```python
from modellang_core.logic import revision
from modellang_core.math import algebra, category, induction, information, integers
from modellang_core.math import probability, sequences, symbolic
from modellang_core.math.expressions import Expression
from modellang_core.science import astronomy, biology, chemistry, geology, meteorology, physics
from modellang_core.science.physics import Quantity
from modellang_core.tech.computer_science import search
```

The root package exports, SDK v1 calls, CLI commands, and ontology syntax remain unchanged.

- Check both `cli.registry` and `interactive.registry` for shared names, including the hyphenated
  `computer-science` command.  Keep `std.*` imports and the existing examples unchanged.
- Keep `elements.csv` and `stdlib/` under the package root.  Chemistry reads the CSV at import time
  and uses SymPy for balancing.  Preserve `tools/build_chemistry.py` and its import of `ELEMENTS`.
  Resolve standard ontologies from the package root.  Check resource access from both installed
  archives outside the checkout.
- Run the [architecture checks] after each move.  They verify one import path per domain, check a
  representative symbol, and require mirrored suites for each dedicated test layer.  The
  [unit suite inventory] also checks package initializers.

### Tool Discovery

| Check | How to Preserve Coverage |
| --- | --- |
| pytest | Keep suites below `tests/unit` and `tests/integration`. Collection is recursive, and the first directory under `tests` determines the suite marker. Keep the existing naming prefixes and use package initializers. |
| Ruff and coverage.py | Ruff scans the repository recursively. Coverage measures `modellang_core`. Check discovery with `ruff check --show-files .` and compare coverage by implementation path. |
| mypy and Popo | Both strict lists in `pyproject.toml` select explicit files. When moving a selected file, replace its path in both lists. The lists include the logic initializer, Horn engine, and truth tables. Run the broader audit below as well. |
| Source policy | The meta suite checks headers, docstrings, annotations, and parameter layout recursively. Match the qualified module name to its new path. |
| Distributions | The build includes the package tree and `tests/**/*.py`. The release verifier requires every core Python file in both archives and every Python test file in the source archive. The source archive also carries the runtime cycle baseline. Both installed clients check the console entry points and lazy CLI imports. |

Run this annotation audit from the repository root with the quality environment active.  It checks
the package and tools for untyped definitions with missing imports ignored.  Use `make typecheck`
for the configured strict files and typed client.  The separate `make type-audit` applies the
project’s strict settings to the entire package and can report additional findings.

```sh
mypy --config-file=/dev/null --explicit-package-bases --ignore-missing-imports \
  --disallow-untyped-defs modellang_core tools
```

## Modules That Stay at the Top Level

The following groups account for the shared modules at the top level.  Each has a direct import path
under `modellang_core` and its `tests/unit/test_u_<name>.py` suite.  Use `init` and `main` for the
two special filenames.  The last column identifies existing `tests/integration/test_i_<name>.py`
suites by suffix.  A dash means there is no same-name integration suite.

| Reason to retain the group | Module stems | Integration suite suffixes |
| --- | --- | --- |
| Token patterns and shared expression parsing serve multiple languages. | `lexical`, `numeric_syntax`, `parsing` | — |
| Replay certificates independently of the installed package. | `kernel` | — |
| Preserve the package entry points and documented Python SDK imports. | `__init__`, `__main__`, `contracts`, `v1` | — |
| The CLI, MCP server, and language server share the runtime version reader. Release tools load it before installation. | `version` | — |

The `cli` package exposes `main` and loads command adapters on demand.  Unit suites mirror the
modules under `tests/unit/cli/`.  Integration tests cover dispatch, discovery, and document commands in
`tests/integration/cli/` and exercise domain operations in their respective suites.

The SDK unit suites mirror the contracts, requests, protocol, worker, and transport modules under
`tests/unit/sdk/`.  Under `tests/integration/sdk/`, `test_i_sdk.py` checks the public operations and
shared wire cases, and `test_i_protocol.py` checks empty projections across the transport.  The
service, REST, and MCP suites check access, cancellation, and SDK parity.

Four suites remain at the integration root.  `agents` covers modal agents, and `invariants`,
`negation`, and `release` cover multiple domains.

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
| `algebra` | 23 | — | 92/93 | 34/36 |
| `mathematics` (now `expressions`) | 63 | — | 462/464 | 246/248 |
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
   inventory tests.  Compare class, method, and parameter IDs.
2. Compare statements and branches for each implementation at its new path.  Review missing lines
   and branches even if rounded totals agree.
3. Compare both export lists, `v1.API_VERSION` (1), callable signatures, and the imported objects in
   the table.  Check the [shared SDK cases], CLI results, diagnostic locations, and independent
   proof replay before accepting each group.

[shared SDK cases]: ../../spec/sdk-v1-cases.json
[domain suites]: ../../tests/README.md#domain-suites
[architecture checks]: ../../tests/meta/repository/test_m_architecture.py
[API tests]: ../../tests/meta/repository/test_m_public_api.py
[unit suite inventory]: ../../tests/meta/repository/test_m_python_policy.py
