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
readers use `language.source.bullets` without importing the context evaluator.  `execution.prove`
selects a proof plan and reports its outcome.  Search uses the prover without a reverse import.
Both `execution.prove` and `search_cli.command` use `presentation.format_search` to render reports.
The public `search_proofs` function returns evidence without printing it.  Search charges the fresh
solver replay to the same per-goal budget for proofs and refutations.  Exhaustion before replay
leaves the status `UNKNOWN` and the steps and selected premises empty.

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
`interactive/explorer.py` loads `explorer.html` from the package root.  Python clients still use
`from modellang_core import explore, explorer_html`.  Use
`from modellang_core import Repl, ProofSession` for the public classes.  The editor workbench uses
`interactive.construct` directly.  Proof construction can look up help without importing the shell
event loop.  Conversation parsing stays at the root and uses `logic.learning` for support.

The editor now lives in `modellang_core/editor/`.  Use `editor.document.Doc` for the source index
and `editor.workspace.Workspace` for operations across open files.  The `model-lsp` entry point
calls `editor.server.serve`.  The server uses the workbench for proof sessions.

The following paths are relative to `modellang_core/`.  The [domain suites] list the corresponding
test commands, including the CLI adapters that remain at the package root.

| Former module | Current location |
| --- | --- |
| `database.py` | `storage/database.py` for inference and queries, plus `storage/revision.py` for revision history |
| `benchmark.py`, `migration.py`, `query.py` | Same filenames under `storage/`. Stored queries share `storage/limits.py`. |
| `exchange.py`, `graphview.py`, `lean.py` | Same filenames under `interop/`. TOON serialization moved from `exchange.py` to `interop/toon.py`. |
| `discovery.py` | `discovery/analysis.py`, `discovery/conjectures.py`, `discovery/observations.py`, `discovery/verification.py`, and `discovery_cli.py`. Stored discovery queries live in `storage/query.py`. |
| `document.py` | `documents/extraction.py`, `documents/citation.py`, `documents/review.py`, `documents/tracing.py`, and `document_cli.py` |
| `analogy.py` | `analogy/theory.py`, `analogy/mapping.py`, `analogy/suggestion.py`, `analogy/verification.py`, `analogy/transfer.py`, and `analogy_cli.py` |
| `certificates.py` | `verification/certificates.py`, `verification/deduction.py`, `verification/horn.py`, `verification/serialization.py`, and `verification_cli.py` |

Graph exchange and Lean translation live in `modellang_core.interop`.  Only the graph adapters load
RDFLib.  The Lean command and root exports use `interop.lean` directly.  Graph exchange delegates
table encoding and decoding to `interop.toon`, which uses the shared URI validator.

SQLite persistence lives in `modellang_core.storage`.  The root `Database` export still points to
`storage.database.Database`.  Use `storage.revision` for database history and `logic.revision` for
Horn theory comparisons.  The database stores verified discovery results at load time.  Queries read
those reports without calling the discovery engine.  The database CLI stays alongside the other
command adapters.

Analogy suggestion and verification independently use mapping and theory services.  Only transfer
generates a target-only overlay after verification.  The analogy package re-exports the same three
functions as the root package.  Command parsing and terminal output remain outside the engine.

Document review and tracing share extraction and citation handling.  Neither depends on the other or
on `document_cli`, which owns command parsing and terminal output.

The architecture checks restrict eager imports in the `distribution`, `documents`, `editor`,
`interop`, `ontology`, and `storage` initializers to the Python standard library.  They also trace
deferred imports.  The resolver must stay independent of storage and project commands, and the
standard index must stay independent of identity binding and vocabulary validation.  Position
helpers cannot load document analysis.  The workspace and workbench can use documents independently
of the language server.

### Native Language Services

Use `modellang_core.language` for native MODEL and `modellang_core.natural_language` for
controlled-language translation.  The native initializer loads no services.  The root and SDK v1
exports `parse`, `serialize`, and `dump_ir` refer to the same functions in `language.syntax`.
Direct imports of former internal modules must use the new paths.  Implementation paths start at
`modellang_core/` and test paths at `tests/unit/`.  The shared integration suites stay in place.

| Former source | Current source | Unit suite |
| --- | --- | --- |
| `declarations.py` | `language/declarations.py` | `language/test_u_declarations.py` |
| `module_loading.py` | `language/loading.py` | `language/test_u_loading.py` |
| `module_syntax.py` | `language/module_syntax.py` | `language/test_u_module_syntax.py` |
| `modules.py` | `language/resolution.py` | `language/test_u_resolution.py` |
| `source_syntax.py` | `language/source.py` | `language/test_u_source.py` |
| `syntax.py` | `language/syntax.py` | `language/test_u_syntax.py` |
| `validation.py` | `language/validation.py` | `language/test_u_validation.py` |

## Dependencies and Compatibility

The first column records current imports.  The second gives a representative name used by a
consumer.  Direct internal dependencies and reverse imports include function-local and type-only
imports.  The table summarizes consumers of Horn logic and the prover.  Qualified names distinguish
adapters from engines and expression helpers from shared modules.  The CLI registry and resource
files require separate checks.

| Existing import | Example name | Imports | Imported by |
| --- | --- | --- | --- |
| `modellang_core.analogy.mapping` | `bind` | `analogy.theory`, `kernel` | `analogy.suggestion`, `analogy.transfer`, `analogy.verification`, `analogy_cli` |
| `modellang_core.analogy.suggestion` | `suggest_analogies` | `analogy.mapping`, `analogy.theory`, `kernel` | `analogy` |
| `modellang_core.analogy.theory` | `Theory` | `kernel`, `logic.formulas`, `logic.horn`, `logic.proofs.prover`, `language.loading`, `language.source`, `language.syntax`, `language.validation` | `analogy.mapping`, `analogy.suggestion`, `analogy.verification`, `interactive.explorer` |
| `modellang_core.analogy.transfer` | `transfer_analogy` | `analogy.mapping`, `analogy.verification`, `kernel`, `logic.proofs.search`, `language.validation` | `analogy` |
| `modellang_core.analogy.verification` | `verify_analogy` | `analogy.mapping`, `analogy.theory`, `kernel`, `logic.horn`, `logic.proofs.prover`, `logic.proofs.search`, `language.source`, `language.validation` | `analogy.transfer`, `analogy_cli`, `analogy`, `language.resolution` |
| `modellang_core.discovery.analysis` | `analyze` | `discovery.observations`, `discovery.verification`, `language.syntax`, `language.validation`, `logic.horn`, `logic.proofs.prover`, `math.sequences` | `discovery_cli`, `storage.database` |
| `modellang_core.discovery.conjectures` | `prepare` | `language.declarations`, `language.source`, `language.syntax`, `lexical`, `logic.formulas`, `logic.horn`, `math.sequences` | `language.resolution` |
| `modellang_core.discovery.observations` | `summarize` | `logic.horn` | `discovery.analysis` |
| `modellang_core.discovery.verification` | `check_goal` | `logic.horn`, `logic.proofs.prover` | `discovery.analysis` |
| `modellang_core.distribution.packages` | `Project` | `language.declarations`, `execution`, `logic.horn`, `identity`, `kernel`, `ontology`, `resolver`, `standard_library`, `distribution.storage`, `language.syntax`, `trust`, `language.validation`, `vocabulary` | `cli`, `editor.document`, `editor.workspace`, `language.loading` |
| `modellang_core.distribution.resolver` | `Resolver` | `kernel`, `language.module_syntax` | `packages`, `distribution.storage`, `trust` |
| `modellang_core.distribution.storage` | `read_lock` | `kernel`, `resolver` | `packages` |
| `modellang_core.distribution.trust` | `verify_publishers` | `kernel`, `resolver` | `packages` |
| `modellang_core.documents.citation` | `citations` | `kernel`, `lexical`, `language.syntax` | `documents.review`, `documents.tracing`, `language.resolution` |
| `modellang_core.documents.extraction` | `extract` | `kernel`, `natural_language.passages` | `documents.review`, `documents.tracing` |
| `modellang_core.documents.review` | `review_document` | `documents.citation`, `documents.extraction`, `kernel`, `language.validation` | `document_cli` |
| `modellang_core.documents.tracing` | `trace_document` | `documents.citation`, `documents.extraction`, `kernel`, `language.validation` | `document_cli` |
| `modellang_core.editor.document` | `Doc` | `verification.certificates`, `diagnostics`, `distribution.packages`, `editor.positions`, `execution`, `lexical`, `language.loading`, `ontology`, `standard_library`, `presentation`, `language.syntax`, `language.validation` | `server`, `workbench`, `workspace` |
| `modellang_core.editor.positions` | `span` | `ontology` | `editor.document`, `server`, `workspace` |
| `modellang_core.editor.server` | `serve` | `editor.document`, `positions`, `workbench`, `workspace`, `lexical`, `version` | `cli` |
| `modellang_core.editor.workbench` | `Workbench` | `editor.document`, `interactive.explorer`, `construct`, `kernel` | `server` |
| `modellang_core.editor.workspace` | `Workspace` | `ontology.concepts`, `distribution.packages`, `editor.document`, `positions`, `lexical`, `math.probability`, `ontology`, `standard_library`, `vocabulary`, `language.syntax` | `server` |
| `modellang_core.interactive.construct` | `ProofSession` | `verification.certificates`, `verification.horn`, `provenance`, `logic.horn`, `kernel`, `rendering`, `repl_help`, `language.validation` | Package exports, CLI registry, `repl`, `workbench` |
| `modellang_core.interactive.discourse` | `Context` | `biology`, `conversation`, `logic.horn`, `kernel`, `lexical`, `lexicon`, `passages`, `vocabulary` | `repl` |
| `modellang_core.interactive.explorer` | `explore` | `analogy.theory`, `language.loading`, `language.syntax`, `language.validation`, `logic.horn`, `logic.proofs.search`, `rendering` | Package exports, CLI registry, `editor.workbench`, `interactive.repl` |
| `modellang_core.interactive.repl` | `Repl` | `biology`, `chemistry`, `cli`, `construct`, `conversation`, `discourse`, `execution`, `interactive.explorer`, `logic.horn`, `kernel`, `logic.learning`, `natural_language.modal`, `ontology`, `physics`, `reasoning`, `repl_help`, `logic.revision`, `science.si`, `standard_library`, `language.syntax`, `language.validation` | Package exports, CLI registry |
| `modellang_core.interactive.repl_help` | `lookup` | `conversation` | `construct`, `repl` |
| `modellang_core.interop.exchange` | `build` | `interop.toon`, `logic.horn`, `ontology.identity`, `language.syntax`, `language.validation` | `cli`, `interop.graphview` |
| `modellang_core.interop.graphview` | `diff` | `interop.exchange` | `cli` |
| `modellang_core.interop.lean` | `export_lean` | `kernel`, `lexical`, `parsing`, `language.syntax`, `language.validation` | `verification_cli` |
| `modellang_core.interop.toon` | `from_toon` | `ontology.identity` | `interop.exchange` |
| `modellang_core.language.declarations` | `Module` | `ontology.concepts`, `language.source`, `language.syntax`, `lexical`, `logic.contexts`, `logic.formulas`, `logic.horn`, `logic.proofs.strategies`, `math.algebra`, `math.category`, `math.expressions.validation`, `math.symbolic`, `ontology.vocabulary`, `science.astronomy`, `science.biology`, `science.chemistry`, `science.geology`, `science.meteorology`, `science.physics`, `logic.spatial`, `tech.computer_science`, `logic.temporal` | `discovery.conjectures`, `ontology.concepts`, `distribution.packages`, `language.loading`, `language.module_syntax`, `language.resolution`, `language.syntax`, `natural_language.lexicon`, `natural_language.translation`, `ontology.identity`, `ontology.vocabulary`, `provenance`, `logic.spatial` |
| `modellang_core.language.loading` | `load` | `diagnostics`, `distribution.packages`, `language.declarations`, `language.module_syntax`, `language.source`, `lexical`, `ontology`, `ontology.standard_library` | `analogy.theory`, `editor.document`, `interactive.explorer`, `language.resolution` |
| `modellang_core.language.module_syntax` | `split` | `language.declarations`, `language.source`, `language.syntax`, `lexical`, `logic.formulas`, `logic.frames`, `math.expressions.parser`, `numeric_syntax` | `distribution.resolver`, `language.loading`, `language.resolution` |
| `modellang_core.language.resolution` | `link` | `analogy.verification`, `verification.horn`, `ontology.concepts`, `diagnostics`, `discovery.conjectures`, `documents.citation`, `language.declarations`, `language.loading`, `language.module_syntax`, `language.source`, `language.syntax`, `lexical`, `logic.formulas`, `logic.frames`, `logic.fuzzy`, `logic.horn`, `logic.modal`, `math.induction`, `math.probability`, `natural_language.probability`, `ontology.identity`, `science.biology`, `science.geology`, `logic.spatial`, `logic.temporal` | `ontology.concepts`, `language.syntax`, `language.validation`, `logic.formulas`, `logic.frames`, `logic.proofs.strategies`, `math.algebra`, `math.category`, `math.expressions.parser`, `math.expressions.validation`, `math.probability`, `ontology.identity`, `science.astronomy`, `science.biology`, `science.chemistry`, `science.geology`, `science.meteorology`, `logic.spatial`, `storage.database`, `tech.computer_science`, `logic.temporal` |
| `modellang_core.language.source` | `tree` | `lexical`, `logic.horn` | `analogy.theory`, `analogy.verification`, `math.causal`, `discovery.conjectures`, `execution`, `language.declarations`, `language.loading`, `language.module_syntax`, `language.resolution`, `language.syntax`, `language.validation`, `logic.contexts`, `logic.formulas`, `logic.frames`, `logic.fuzzy`, `logic.proofs.prover`, `math.algebra`, `math.category`, `math.expressions.validation`, `math.information`, `math.probability`, `natural_language.probability`, `natural_language.time`, `natural_language.translation`, `ontology.standard_library`, `ontology.vocabulary`, `science.chemistry`, `science.meteorology`, `storage.query`, `tech.computer_science`, `logic.temporal` |
| `modellang_core.language.syntax` | `parse` | `ontology.concepts`, `language.declarations`, `language.resolution`, `language.source`, `lexical`, `logic.horn`, `math.category`, `science.meteorology`, `science.physics`, `tech.computer_science` | `analogy.theory`, `verification_cli`, `cli`, `ontology.concepts`, `discovery.analysis`, `discovery.conjectures`, `distribution.packages`, `documents.citation`, `editor.document`, `editor.workspace`, `interactive.explorer`, `interactive.repl`, `interop.exchange`, `interop.lean`, `language.declarations`, `language.module_syntax`, `language.resolution`, `language.validation`, `logic.learning`, `logic.arguments`, `logic.frames`, `logic.proofs.prover`, `logic.proofs.strategies`, `logic.revision`, `logic.truth_tables`, `natural_language.concepts`, `natural_language.modal`, `natural_language.passages`, `natural_language.probability`, `natural_language.time`, `natural_language.translation`, `ontology.identity`, `ontology.vocabulary`, `provenance`, `reasoning`, `science.astronomy`, `science.biology`, `science.geology`, `science.physics`, `logic.spatial`, `storage.database`, `logic.temporal`, `v1` |
| `modellang_core.language.validation` | `prepare` | `language.resolution`, `language.source`, `language.syntax`, `logic.horn`, `logic.proofs.prover` | `analogy.theory`, `analogy.transfer`, `analogy.verification`, `math.causal`, `verification_cli`, `discovery.analysis`, `distribution.packages`, `documents.review`, `documents.tracing`, `editor.document`, `execution`, `interactive.explorer`, `interactive.construct`, `interactive.repl`, `interop.exchange`, `interop.lean`, `logic.fuzzy`, `logic.proofs.search`, `logic.revision`, `logic.truth_tables`, `math.category`, `math.information`, `natural_language.concepts`, `natural_language.passages`, `natural_language.translation`, `reasoning`, `science.astronomy`, `science.biology`, `science.geology`, `science.meteorology`, `tech.computer_science`, `v1` |
| `modellang_core.logic.arguments` | `explain_arguments` | `language.syntax`, `truth_tables` | `verification_cli` |
| `modellang_core.logic.contexts` | `evaluate` | `lexical`, `parsing`, `solver`, `language.source` | `language.declarations` |
| `modellang_core.logic.formulas` | `Parser` | `expressions`, `lexical`, `language.resolution`, `parsing`, `language.source` | `analogy.theory`, `language.declarations`, `discovery.conjectures`, `language.module_syntax`, `language.resolution`, `reasoning`, `truth_tables` |
| `modellang_core.logic.frames` | `validate_frame` | `kernel`, `lexical`, `language.resolution`, `parsing`, `language.source`, `language.syntax`, `logic.temporal` | `logic.modal`, `natural_language.modal`, `language.module_syntax`, `language.resolution` |
| `modellang_core.logic.fuzzy` | `grade` | `commands`, `contracts`, `logic.horn`, `kernel`, `lexical`, `numeric_syntax`, `language.source`, `language.validation` | `language.resolution`, `reasoning`, CLI registry |
| `modellang_core.logic.horn` | `close` | `lexical`, `rendering` | Package exports, domain modules, and shared engines |
| `modellang_core.logic.inference` | `extend` | `logic.horn` | `database`, `migration` |
| `modellang_core.logic.learning` | `propose` | `kernel`, `language.syntax`, `logic.horn` | `conversation`, `interactive.repl`, `logic.revision` |
| `modellang_core.logic.modal` | `Checker` | `frames`, `kernel`, `lexical`, `parsing`, `numeric_syntax`, `solver` | `database`, `natural_language.modal`, `language.resolution`, `math.probability`, `reasoning` |
| `modellang_core.logic.proofs.prover` | `Prover` | `expressions.evaluation`, `logic.horn`, `rendering`, `solver`, `language.source`, `strategies`, `symbolic`, `language.syntax` | Validation, execution, and proof consumers |
| `modellang_core.logic.revision` | `Snapshot` | `logic.horn`, `kernel`, `logic.learning`, `search`, `language.syntax`, `language.validation` | `repl` |
| `modellang_core.logic.proofs.search` | `search_proofs` | `logic.horn`, `prover`, `rendering`, `solver`, `strategies`, `language.validation` | Package exports, `analogy.transfer`, `analogy.verification`, `conversation`, `database`, `execution`, `interactive.explorer`, `logic.revision`, `search_cli` |
| `modellang_core.logic.proofs.solver` | `check_claim` | None | `contexts`, `logic.modal`, `prover`, `search`, `logic.temporal` |
| `modellang_core.logic.proofs.strategies` | `build` | `expressions`, `expressions.evaluation`, `kernel`, `language.resolution`, `language.syntax` | `language.declarations`, `execution`, `prover`, `search` |
| `modellang_core.logic.spatial` | `check` | `language.declarations`, `language.resolution`, `language.syntax`, `logic.horn` | `language.declarations`, `language.resolution` |
| `modellang_core.logic.temporal` | `day` | `language.resolution`, `language.source`, `language.syntax`, `lexical`, `logic.horn`, `logic.proofs.prover`, `logic.proofs.solver` | `language.declarations`, `language.resolution`, `logic.frames`, `natural_language.time`, `storage.query` |
| `modellang_core.logic.truth_tables` | `truth_table` | `commands`, `formulas`, `language.syntax`, `language.validation` | `arguments`, `verification_cli`, CLI registry |
| `modellang_core.math.algebra` | `polynomial` | `expressions.parser`, `kernel`, `lexical`, `language.resolution`, `parsing`, `language.source` | `language.declarations` |
| `modellang_core.math.category` | `check_table` | `commands`, `logic.horn`, `kernel`, `lexical`, `language.resolution`, `ontology`, `language.source`, `language.validation` | `language.declarations`, `language.syntax` |
| `modellang_core.math.expressions` | `Expression` | `expressions.parser` | `formulas`, `strategies` |
| `modellang_core.math.expressions.evaluation` | `evaluate` | `expressions.parser`, `expressions.structures`, `integers`, `kernel`, `parsing` | `expressions.validation`, `prover`, `strategies` |
| `modellang_core.math.expressions.parser` | `Expression` | `integers`, `kernel`, `lexical`, `language.resolution`, `parsing` | `algebra`, `expressions`, `expressions.evaluation`, `expressions.validation`, `language.module_syntax` |
| `modellang_core.math.expressions.structures` | `Table` | `kernel` | `expressions.evaluation`, `expressions.validation` |
| `modellang_core.math.expressions.validation` | `setup` | `expressions.evaluation`, `expressions.parser`, `expressions.structures`, `integers`, `kernel`, `lexical`, `language.resolution`, `numeric_syntax`, `language.source` | `language.declarations` |
| `modellang_core.math.induction` | `collect` | `kernel`, `lexical`, `sequences` | `language.resolution` |
| `modellang_core.math.information` | `entropy` | `commands`, `logic.horn`, `kernel`, `lexical`, `numeric_syntax`, `math.probability`, `language.source`, `language.validation` | `math.probability` |
| `modellang_core.math.integers` | `compute` | No internal imports | `expressions.evaluation`, `expressions.parser`, `expressions.validation` |
| `modellang_core.math.causal` | `evaluate` | `commands`, `kernel`, `language.source`, `language.validation`, `lexical`, `logic.horn`, `numeric_syntax` | `math.probability`, CLI registry |
| `modellang_core.math.probability` | `Engine` | `math.causal`, `contracts`, `information`, `kernel`, `lexical`, `logic.modal`, `language.resolution`, `numeric_syntax`, `language.source` | `database`, `editor.workspace`, `information`, `language.resolution`, `natural_language.probability`, `query`, `reasoning` |
| `modellang_core.math.sequences` | `patterns` | No internal imports | `discovery.analysis`, `discovery.conjectures`, `induction` |
| `modellang_core.math.symbolic` | `formula` | `lexical` | `language.declarations`, `passages`, `prover` |
| `modellang_core.natural_language.concepts` | `encode` | `ontology.concepts`, `logic.horn`, `lexical`, `language.syntax`, `translation`, `language.validation` | Package exports, `cli` |
| `modellang_core.natural_language.lexicon` | `Lexicon` | `language.declarations`, `lexical`, `ontology`, `rendering`, `vocabulary` | `discourse`, `semantics`, `translation` |
| `modellang_core.natural_language.modal` | `encode` | `commands`, `frames`, `logic.horn`, `kernel`, `lexical`, `logic.modal`, `language.syntax` | Package exports, `repl`, CLI registry |
| `modellang_core.natural_language.passages` | `compile_passage` | `lexical`, `prover`, `rendering`, `symbolic`, `language.syntax`, `time`, `language.validation` | Package exports, `cli`, `conversation`, `discourse`, `documents.extraction` |
| `modellang_core.natural_language.probability` | `encode` | `kernel`, `lexical`, `math.probability`, `numeric_syntax`, `language.source`, `language.syntax` | Package exports, `language.resolution`, CLI registry |
| `modellang_core.natural_language.semantics` | `read` | `lexicon`, `vocabulary` | `translation` |
| `modellang_core.natural_language.time` | `compile_time` | `lexical`, `language.source`, `language.syntax`, `logic.temporal` | Package exports, `cli`, `passages` |
| `modellang_core.natural_language.translation` | `compile_text` | `language.declarations`, `diagnostics`, `logic.horn`, `lexical`, `lexicon`, `prover`, `semantics`, `language.source`, `language.syntax`, `language.validation`, `vocabulary` | Package exports, `cli`, `natural_language.concepts` |
| `modellang_core.ontology.concepts` | `definition` | `language.declarations`, `language.resolution`, `language.syntax`, `lexical`, `logic.horn` | `editor.workspace`, `language.declarations`, `language.resolution`, `language.syntax`, `natural_language.concepts` |
| `modellang_core.ontology.identity` | `align` | `language.declarations`, `diagnostics`, `logic.horn`, `lexical`, `language.resolution`, `language.syntax` | `distribution.packages`, `interop.exchange`, `interop.toon`, `language.resolution` |
| `modellang_core.ontology.standard_library` | `search` | `lexical`, `ontology`, `language.source` | `cli`, `distribution.packages`, `editor.document`, `editor.workspace`, `language.loading`, `repl`, `vocabulary` |
| `modellang_core.ontology.vocabulary` | `validate_dictionary` | `language.declarations`, `diagnostics`, `lexical`, `ontology`, `language.source`, `standard_library`, `language.syntax` | `language.declarations`, `discourse`, `distribution.packages`, `editor.workspace`, `lexicon`, `semantics`, `translation` |
| `modellang_core.science.physics` | `SYMBOLS` | `commands`, `science.si`, `language.syntax` | `language.declarations`, `repl`, `language.syntax` |
| `modellang_core.science.chemistry` | `ELEMENTS` | `commands`, `lexical`, `language.resolution`, `ontology`, `science.si`, `language.source` | `language.declarations`, `repl` |
| `modellang_core.science.astronomy` | `BODIES` | `commands`, `logic.horn`, `kernel`, `lexical`, `language.resolution`, `ontology`, `science.si`, `language.syntax`, `language.validation` | `language.declarations` |
| `modellang_core.science.geology` | `KINDS` | `commands`, `logic.horn`, `kernel`, `lexical`, `language.resolution`, `ontology`, `science.si`, `language.syntax`, `language.validation` | `language.declarations`, `language.resolution` |
| `modellang_core.science.meteorology` | `Reading` | `commands`, `logic.horn`, `kernel`, `lexical`, `language.resolution`, `ontology`, `science.si`, `language.source`, `language.validation` | `language.declarations`, `language.syntax` |
| `modellang_core.storage.benchmark` | `measure` | `kernel`, `storage.database` | `dbcli` |
| `modellang_core.storage.database` | `Database` | `discovery.analysis`, `kernel`, `logic.horn`, `logic.inference`, `logic.modal`, `logic.proofs.prover`, `logic.proofs.search`, `math.probability`, `language.resolution`, `provenance`, `storage.migration`, `storage.query`, `storage.revision`, `language.syntax` | `dbcli`, `storage.benchmark` |
| `modellang_core.storage.limits` | `row_limit` | `kernel` | `storage.query` |
| `modellang_core.storage.migration` | `migrate` | `kernel`, `logic.horn`, `logic.inference`, `storage.revision` | `storage.database` |
| `modellang_core.storage.query` | `execute` | `kernel`, `lexical`, `logic.horn`, `math.probability`, `language.source`, `storage.limits`, `storage.revision`, `logic.temporal` | `storage.database` |
| `modellang_core.storage.revision` | `RevisionStore` | `kernel`, `logic.horn` | `storage.database`, `storage.migration`, `storage.query` |
| `modellang_core.tech.computer_science` | `search` | `commands`, `logic.horn`, `kernel`, `lexical`, `language.resolution`, `ontology`, `language.source`, `language.validation` | `language.declarations`, `language.syntax` |
| `modellang_core.verification.certificates` | `certificate` | `kernel`, `logic.horn`, `provenance`, `verification.deduction`, `verification.horn` | `conversation`, `editor.document`, `interactive.construct`, `verification_cli` |
| `modellang_core.verification.deduction` | `deduction_payload` | `kernel` | `verification.certificates` |
| `modellang_core.verification.horn` | `derive` | `kernel`, `logic.horn` | `interactive.construct`, `language.resolution`, `verification.certificates` |
| `modellang_core.verification.serialization` | `output` | `kernel` | `verification_cli` |
| `modellang_core.science.biology` | `PHRASES` | `commands`, `logic.horn`, `kernel`, `lexical`, `language.resolution`, `ontology`, `rendering`, `language.syntax`, `language.validation` | `language.declarations`, `discourse`, `language.resolution`, `repl` |
| `modellang_core.science.si` | `parse_unit` | `commands` | `astronomy`, `chemistry`, `geology`, `meteorology`, `physics`, `repl`, `selftest`, CLI registry, SI catalog generator |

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

- Check `cli.COMMAND_MODULES` and REPL dispatch for each subject, including the hyphenated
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
| Distributions | The build includes the package tree and `tests/**/*.py`. The release verifier requires every core Python file in both archives and every Python test file in the source archive. An integration suite may move with its matching implementation. |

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
| Token patterns, shared expression parsing, and diagnostics serve multiple languages. | `diagnostics`, `lexical`, `numeric_syntax`, `parsing` | — |
| Share proof presentation across domains and keep the verifier standalone. | `kernel`, `presentation`, `rendering` | — |
| The package entry points, public SDK contracts, and request execution must stay importable by every client. | `__init__`, `__main__`, `client_requests`, `contracts`, `evidence`, `execution`, `protocol`, `reasoning`, `routing`, `v1` | `reasoning` |
| Command dispatch spans domains. | `analogy_cli`, `cli`, `commands`, `dbcli`, `discovery_cli`, `document_cli`, `search_cli`, `verification_cli` | `discovery_cli`, `document_cli` |
| Conversation parsing serves multiple clients. | `conversation` | `conversation` |
| Provenance spans multiple domains. | `provenance` | — |
| The CLI and language server share the runtime version reader. Release tools load it before installation. | `version` | — |
| Installation checks exercise the whole distribution. | `selftest` | — |

The `analogy_cli` adapter has a unit suite at the root of `tests/unit/`.  Its integration cases
live in `tests/integration/analogy/` alongside the operations they exercise.

Keep the six additional integration suites at the integration root.  `agents` covers modal agents,
and `sdk` and `sdk_transport` exercise clients.  `invariants`, `negation`, and `release` cover
multiple domains.  In particular, keep science negation, CLI help, and the unit suite's syntax round
trips in their shared suites.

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
