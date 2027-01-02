<!--
source-inventory.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Maintained sources, public contracts, and committed source inventories.

Maintainer Notes
- Keep source links and test commands aligned with component ownership.
- Distinguish tests against a checkout from tests against installed artifacts.
- Keep source-only evidence distinct from dependency SBOMs and release approval.
- Preserve explicit revision selection and read-only consumer behavior.
- Verify both output formats against the same committed revision.
-->

# Source Inventory

Use the component map to choose tests for a change.  Popo's `source-inventory` command records files
and hashes from a selected Git commit without running package manifests or changing the checkout.
The report covers committed sources.  It does not establish licensing or release approval.

- [Maintained Sources](#maintained-sources)
  - [Shared Infrastructure](#shared-infrastructure)
  - [Domain Implementations](#domain-implementations)
- [Invocation](#invocation)
- [Revision and File Semantics](#revision-and-file-semantics)
- [Output Contracts](#output-contracts)
- [Errors and Limits](#errors-and-limits)
- [Consumer Adoption](#consumer-adoption)

## Maintained Sources

| Source | Maintained contract | Local evidence |
| --- | --- | --- |
| [Package exports] | Python helpers and session types | `make test-meta` |
| [SDK] and [wire protocol][sdk.protocol.py] | Four structured operations | `make test-integration` |
| [Language specification] | Syntax, semantics, and compatibility | `make conformance` |
| [Proof kernel] | Standalone Horn and deduction replay | [Replay both formats][certificate verification] |
| [Editor] and [Node client] | Editor integration and SDK transport | [Client checks] |
| [Release verification] | Packaged metadata and contents | `make check-release` |

[Distribution checks] verify the [typing marker] and package contents.  The [installation harness]
runs the [typed client] against separate installations of the wheel and source distribution outside
the checkout.  Both `model sdk` and `python -m modellang_core sdk` replay the shared JSON Lines
cases.  Each installation must resolve the root and SDK exports, match discovery results across
clients, regenerate the saved Horn and deduction certificates, and replay them with `python -IS`.

Each installation also runs `model guide --run` and compares the logic topic with the implication
signature and exported grammar.  Keep `modellang_core/language/model.ebnf` in sync with
`spec/model.ebnf`.  The release check compares the wheel resource byte for byte with the
specification.

Use the [change impact map] to select additional tests.  Run `make docs` for the [inventory checks]
and `make test-meta` for the [architecture checks] and [unit suite inventory].

Run `python -m tools.core_boundaries` to list current imports, command targets, public exports, and
test paths.  The inventory maps split adapters to their shared integration suites.  The architecture
checks trace imports across language, reasoning, runtime, presentation, and interoperability, verify
mirrored suites by full path, and compare runtime cycles with
`tests/meta/repository/runtime_cycles.json`.

### Shared Infrastructure

| Responsibility | Sources and consumers |
| --- | --- |
| Dispatch commands | [main.py][cli.main.py] uses [help.py][cli.help.py], [arguments.py][cli.arguments.py], and [registry.py][cli.registry.py]. [reporting.py][cli.reporting.py] prints domain results and diagnostics. [sdk.py][cli.sdk.py] connects standard streams to the [wire protocol][sdk.protocol.py]. [basic.py][natural_language.basic.py] exposes the English codecs independently. |
| Identify the running version | The CLI and language server use [version.py] to identify the checkout or installed distribution. |
| Read source text | [lexical.py] defines identifiers, variables, numbers, references, and the distinct Horn and source term patterns. [source.py] reads headers, indentation, and lists for loaders and domain readers. [parsing.py] supplies expression parsing and precedence rules. |
| Calculate probabilities and information | [distributions.py] reads tables and weighs events. [measures.py] computes exact Shannon quantities for [information.py] and [probability.py]. |
| Recognize numeric calls and parse exact values | [numeric_syntax.py] defines probability, causal, information, and membership call names and parses rational values and comparisons. |
| Parse and render programs | [syntax.py] selects the source parser. [native.py] compiles native bodies and checks serialized output. [records.py] holds program data and [results.py] describes domain results. [serialization.py] renders source and inspection JSON. |
| Execute a program | [execution.py][runtime.execution.py] implements `modellang_core.run`. It prepares the program, checks goals, and runs commands. [reporting.py][runtime.reporting.py] prints the results. |
| Bind questions and project rows | [composition.py] builds temporary source without changing premises. [binding.py][reasoning.binding.py] binds requests and projects distinct rows for selections. |
| Report source errors | [diagnostics.py] locates errors and lint warnings. [validation.py][reasoning.validation.py] preserves their fields across clients. [requests.py][sdk.requests.py] validates SDK inputs. [rest.py][sdk.rest.py] and [mcp.py][sdk.mcp.py] share bounded workers in [service.py][sdk.service.py]. |
| Review repairs | [repairs.py][cli.repairs.py] handles previews and revision-checked writes. [repairs.py] generates candidates and validates normalization for the CLI and editor. [server.py] returns versioned quick fixes. |
| Identify sources | [provenance.py] reads the linked modules for certificate manifests and database snapshots. |
| Link declarations | [loading.py] resolves imports. [declarations.py] coordinates [domains.py], [signatures.py], and [labels.py]. [resolution.py] links the modules. [constraints.py] checks rule heads and derived facts. |
| Discover conjectures | [discovery.py][cli.discovery.py] passes requests to [analysis.py][discovery.analysis.py]. [conjectures.py][discovery.conjectures.py] prepares the plan. [observations.py][discovery.observations.py] measures support and [verification.py][discovery.verification.py] checks each requested goal. |
| Store and query revisions | [database.py][storage.database.py] adds inference to [revision.py][storage.revision.py]. [migration.py][storage.migration.py] copies checked snapshots. [query.py][storage.query.py] checks both `SELECT` and `DISCOVER` with [limits.py][storage.limits.py]. |
| Resolve ontology packages | [resolver.py] selects dependency versions and reads archives. [storage.py] reads locks and stores snapshots. [trust.py] verifies dictionary publishers and licenses. [packages.py] validates dictionaries, searches locked terms, and handles project commands. |
| Render signed atoms | [rendering.py][presentation.rendering.py] supplies domain vocabulary and positive and negated wording for Horn explanations and evidence. |
| Translate controlled passages | [lexicon.py][natural_language.lexicon.py] loads dictionaries. [semantics.py][natural_language.semantics.py] resolves references. [translation.py][natural_language.translation.py] handles bilingual compilation, proposal review, and separate claim checks. [passages.py][natural_language.passages.py] supplies the public `compile_passage` and `equivalent` functions. |
| Translate modal English | [modal.py][natural_language.modal.py] supplies `encode_modal`, `decode_modal`, and frame inspection for [modal.py][cli.modal.py] and the REPL. It uses [modal.py] for formula parsing and queries. |
| Run interactive sessions | [repl.py][cli.repl.py] starts the shell. [registry.py][interactive.registry.py] resolves domain engines on demand, and [inference.py][interactive.inference.py] handles `:infer`. [repl.py][interactive.repl.py] handles commands and edits. [discourse.py][interactive.discourse.py] resolves pronouns and asks for clarification. [conversation.py][natural_language.conversation.py] translates controlled English. [binding.py][reasoning.binding.py] binds temporary questions and [answers.py][reasoning.answers.py] explains verdicts. [repl_help.py][interactive.repl_help.py] supplies command help and examples. |
| Search for proofs | [search.py][logic.proofs.search.py] uses [prover.py][logic.proofs.prover.py] and replays evidence. Both use [solver.py][logic.proofs.solver.py] for universal instantiation and countermodels. [search.py][cli.search.py] handles arguments, JSON, and exit codes. It shares [search.py][presentation.search.py] with [reporting.py][runtime.reporting.py] for terminal output. |
| Compare theories and transfer claims | [analogy.py][cli.analogy.py] dispatches to [suggestion.py], [verification.py], and [transfer.py]. [mapping.py] binds symbols from [theory.py]. |
| Build and trace document ontologies | [documents.py][cli.documents.py] calls [review.py] and [tracing.py]. Both use [extraction.py] and [citation.py]. |
| Edit open buffers | [server.py] routes requests to [workspace.py] and [document.py]. [positions.py] translates file URIs and UTF-16 offsets. |
| Construct proofs | [construct.py][interactive.construct.py] manages signed Horn drafts, hints, and replay for the proof prompt, batch commands, and editor [workbench.py]. |
| Explore reasoning graphs | [explorer.py][interactive.explorer.py] builds graph views for `model explore`, `:graph`, editor previews, and Python callers. [comparison.py][interactive.comparison.py] checks version changes. [explorer.html] supplies the offline viewer. |
| Translate Lean declarations | [lean.py] provides the public translators, verification, and round trips without loading RDFLib. [lean_proofs.py] renders Horn certificate payloads as Lean source. |
| Exchange knowledge graphs | [identity.py] binds URIs, alignments, and provenance. [exchange.py] imports and exports RDF graphs using [vocabularies.py] for signatures and shapes and [toon.py] for tabular serialization. [structured.py] maps result rows to typed facts and provenance. [graphview.py] compares graph closures and renders the offline `model graph` viewer. |
| Validate and route requests | [validation.py] checks programs and derived facts. [routing.py][reasoning.routing.py] selects engines, [execution.py][reasoning.execution.py] invokes them, and [evidence.py][reasoning.evidence.py] formats results. |
| Verify evidence | [verification.py][cli.verification.py] dispatches proof commands. [certificates.py][verification.certificates.py] assembles proofs from [horn.py][verification.horn.py] or [deduction.py][verification.deduction.py] and calls the [Proof kernel] before [serialization.py][verification.serialization.py] writes an artifact. |

### Domain Implementations

Expressions use integer operations.  [Discovery][discovery.analysis.py] and induction share sequence
patterns.  Theory revision compares Horn snapshots.  [learning.py] proposes assumptions for review
without changing the premises.  [temporal.py] evaluates dated claims and [spatial.py] checks spatial
constraints.

Use the [move inventory] to find a renamed module and the [domain suites] to run its tests.  For
math and logic together, run
`python -m pytest tests/unit/math tests/integration/math tests/unit/logic tests/integration/logic`.

| Package | Implementation files |
| --- | --- |
| [`modellang_core.analogy`][analogy package] | [mapping.py], [suggestion.py], [theory.py], [transfer.py], [verification.py] |
| [`modellang_core.cli`][cli package] | [agents.py][cli.agents.py], [analogy.py][cli.analogy.py], [arguments.py][cli.arguments.py], [astronomy.py][cli.astronomy.py], [biology.py][cli.biology.py], [category.py][cli.category.py], [causal.py][cli.causal.py], [chemistry.py][cli.chemistry.py], [computer_science.py][cli.computer_science.py], [database.py][cli.database.py], [discovery.py][cli.discovery.py], [documents.py][cli.documents.py], [fuzzy.py][cli.fuzzy.py], [geology.py][cli.geology.py], [guide.py][cli.guide.py], [help.py][cli.help.py], [information.py][cli.information.py], [inspection.py][cli.inspection.py], [main.py][cli.main.py], [meteorology.py][cli.meteorology.py], [modal.py][cli.modal.py], [passages.py][cli.passages.py], [physics.py][cli.physics.py], [probability.py][cli.probability.py], [reasoning.py][cli.reasoning.py], [registry.py][cli.registry.py], [repairs.py][cli.repairs.py], [repl.py][cli.repl.py], [reporting.py][cli.reporting.py], [sdk.py][cli.sdk.py], [search.py][cli.search.py], [selftest.py][cli.selftest.py], [si.py][cli.si.py], [truth_tables.py][cli.truth_tables.py], [verification.py][cli.verification.py] |
| [`modellang_core.discovery`][discovery package] | [analysis.py][discovery.analysis.py], [conjectures.py][discovery.conjectures.py], [observations.py][discovery.observations.py], [verification.py][discovery.verification.py] |
| [`modellang_core.distribution`][distribution package] | [packages.py], [resolver.py], [storage.py], [trust.py] |
| [`modellang_core.documents`][documents package] | [citation.py], [extraction.py], [review.py], [tracing.py] |
| [`modellang_core.editor`][editor package] | [document.py], [positions.py], [server.py], [workbench.py], [workspace.py] |
| [`modellang_core.interactive`][interactive package] | [comparison.py][interactive.comparison.py], [construct.py][interactive.construct.py], [discourse.py][interactive.discourse.py], [explorer.py][interactive.explorer.py], [inference.py][interactive.inference.py], [registry.py][interactive.registry.py], [repl.py][interactive.repl.py], [repl_help.py][interactive.repl_help.py] |
| [`modellang_core.interop`][interop package] | [exchange.py], [graphview.py], [lean.py], [lean_proofs.py], [structured.py], [toon.py], [vocabularies.py] |
| [`modellang_core.language`][language package] | [composition.py], [constraints.py], [declarations.py], [diagnostics.py], [domains.py], [introspection.py], [loading.py], [module_syntax.py], [native.py], [provenance.py], [records.py], [repairs.py], [resolution.py], [results.py], [serialization.py], [signatures.py], [source.py], [syntax.py], [validation.py] |
| [`modellang_core.logic`][logic package] | [arguments.py], [contexts.py], [formulas.py], [frames.py], [fuzzy.py], [horn.py], [inference.py], [learning.py], [modal.py], [revision.py], [spatial.py], [temporal.py], [truth_tables.py] |
| [`modellang_core.logic.proofs`][logic.proofs package] | [prover.py][logic.proofs.prover.py], [search.py][logic.proofs.search.py], [solver.py][logic.proofs.solver.py], [strategies.py][logic.proofs.strategies.py] |
| [`modellang_core.math`][math package] | [algebra.py], [category.py], [causal.py], [distributions.py], [induction.py], [information.py], [integers.py], [measures.py], [probability.py], [sequences.py], [symbolic.py] |
| [`modellang_core.math.expressions`][math.expressions package] | [evaluation.py][math.expressions.evaluation.py], [parser.py][math.expressions.parser.py], [structures.py][math.expressions.structures.py], [validation.py][math.expressions.validation.py] |
| [`modellang_core.natural_language`][natural_language package] | [basic.py][natural_language.basic.py], [concepts.py][natural_language.concepts.py], [conversation.py][natural_language.conversation.py], [lexicon.py][natural_language.lexicon.py], [modal.py][natural_language.modal.py], [passages.py][natural_language.passages.py], [probability.py][natural_language.probability.py], [semantics.py][natural_language.semantics.py], [time.py][natural_language.time.py], [translation.py][natural_language.translation.py] |
| [`modellang_core.ontology`][ontology package] | [concepts.py], [identity.py], [labels.py], [standard_library.py], [vocabulary.py] |
| [`modellang_core.presentation`][presentation package] | [analogy.py][presentation.analogy.py], [explanations.py][presentation.explanations.py], [rendering.py][presentation.rendering.py], [search.py][presentation.search.py] |
| [`modellang_core.reasoning`][reasoning package] | [answers.py][reasoning.answers.py], [binding.py][reasoning.binding.py], [evidence.py][reasoning.evidence.py], [execution.py][reasoning.execution.py], [results.py][reasoning.results.py], [routing.py][reasoning.routing.py], [validation.py][reasoning.validation.py] |
| [`modellang_core.runtime`][runtime package] | [execution.py][runtime.execution.py], [reporting.py][runtime.reporting.py] |
| [`modellang_core.science`][science package] | [astronomy.py], [biology.py], [chemistry.py], [geology.py], [meteorology.py], [physics.py], [si.py] |
| [`modellang_core.sdk`][sdk package] | [contracts.py][sdk.contracts.py], [mcp.py][sdk.mcp.py], [protocol.py][sdk.protocol.py], [requests.py][sdk.requests.py], [rest.py][sdk.rest.py], [service.py][sdk.service.py] |
| [`modellang_core.storage`][storage package] | [benchmark.py][storage.benchmark.py], [database.py][storage.database.py], [limits.py][storage.limits.py], [migration.py][storage.migration.py], [query.py][storage.query.py], [revision.py][storage.revision.py] |
| [`modellang_core.tech`][tech package] | [computer_science.py] |
| [`modellang_core.verification`][verification package] | [certificates.py][verification.certificates.py], [deduction.py][verification.deduction.py], [horn.py][verification.horn.py], [serialization.py][verification.serialization.py] |

Run `python -m tools.core_boundaries` to inspect the imports and suite paths for each module.  The
`interop`, `language`, `presentation`, `reasoning`, and `runtime` initializers load no services.
The `cli` initializer exposes `main`, and `cli.registry` resolves handlers on demand.  Unit tests
mirror each package, including `test_u_init.py`.  Native readers share the syntax and resolution
integration suites.  CLI commands also use the integration suites for the domains they invoke.

List each package once in alphabetical order and link its initializer.  Sort direct implementations
by filename.  For nested packages and language adapters, use a qualified label such as
`[parser.py][math.expressions.parser.py]` to distinguish repeated filenames.  Use an em dash for a
package with only an initializer.

The [element data], [explorer.html], [typing marker], and [vocabulary.model] live at the package
root.  The [standard ontologies]
live in `modellang_core/stdlib/`.  The [standard vocabulary] lists their import names and
namespaces.  [standard_library.py] derives searchable terms and definition locations from those
files.  Run `model dictionary --module std.geometry` to inspect one module.

## Invocation

After [setting up the environment], run either command from the repository root.  Both print a JSON
document to standard output.  Inventory generation is separate from `make guardrails`.

```sh
popo source-inventory --revision HEAD --name MODEL
popo source-inventory --revision HEAD --name MODEL --format spdx
```

Use `--root` to specify the top of the working tree when running from another directory.
`--revision` is required.  The default name is `Source` and the default format is `json`.  For a
release comparison, pass the same full commit ID to both commands so a change to `HEAD` between runs
cannot change the inputs.

## Revision and File Semantics

Popo resolves a revision or tag to a commit and reads the Git blobs in that commit.  Staged edits,
unstaged changes, and untracked files have no effect on the inventory.  Popo records symlink targets
as text and Git LFS pointers as stored in Git.  It does not follow links or fetch LFS payloads.

## Output Contracts

| Format | Contents | Comparison |
| --- | --- | --- |
| Default JSON | Resolved commit ID and sorted paths with Git modes and SHA-256 hashes | Compare entire reports for the same name and commit. |
| SPDX 2.3 JSON | Source package, file relationships, and checksums | Compare file entries.  The namespace and creation time vary between runs. |

Check `revision` in the default report against the commit in the SPDX document’s `comment`.  For
each JSON `path`, find the SPDX `fileName` with the leading `./` and compare the JSON `sha256` with
the `SHA256` entry in `checksums`.  SPDX also includes a `SHA1` entry.

## Errors and Limits

| Exit status | Result |
| --- | --- |
| `0` | One complete inventory on standard output |
| `1` | Collection or rendering failed.  Read standard error for the diagnostic. |
| `2` | Invalid command arguments, such as omitting `--revision` |

An unavailable Git object, a revision that cannot resolve to a commit, or a submodule entry prevents
a complete inventory.  Check the exit status before using redirected output.  The shell can create
an empty file even when the command fails.  Review paths and hashes before sharing a report.

## Consumer Adoption

For release review, use the commit that produced the artifacts.  A source inventory omits installed
dependencies and generated files outside that commit.  Follow the [release contracts] to verify the
built archives and test installed clients separately.

[Client checks]: ../DEVELOPMENT.md
[Editor]: ../editors/vscode/README.md
[Package exports]: ../modellang_core/__init__.py
[analogy package]: ../modellang_core/analogy/__init__.py
[mapping.py]: ../modellang_core/analogy/mapping.py
[suggestion.py]: ../modellang_core/analogy/suggestion.py
[theory.py]: ../modellang_core/analogy/theory.py
[transfer.py]: ../modellang_core/analogy/transfer.py
[verification.py]: ../modellang_core/analogy/verification.py
[cli package]: ../modellang_core/cli/__init__.py
[cli.agents.py]: ../modellang_core/cli/agents.py
[cli.analogy.py]: ../modellang_core/cli/analogy.py
[cli.arguments.py]: ../modellang_core/cli/arguments.py
[cli.astronomy.py]: ../modellang_core/cli/astronomy.py
[cli.biology.py]: ../modellang_core/cli/biology.py
[cli.category.py]: ../modellang_core/cli/category.py
[cli.causal.py]: ../modellang_core/cli/causal.py
[cli.chemistry.py]: ../modellang_core/cli/chemistry.py
[cli.computer_science.py]: ../modellang_core/cli/computer_science.py
[cli.database.py]: ../modellang_core/cli/database.py
[cli.discovery.py]: ../modellang_core/cli/discovery.py
[cli.documents.py]: ../modellang_core/cli/documents.py
[cli.fuzzy.py]: ../modellang_core/cli/fuzzy.py
[cli.geology.py]: ../modellang_core/cli/geology.py
[cli.guide.py]: ../modellang_core/cli/guide.py
[cli.help.py]: ../modellang_core/cli/help.py
[cli.information.py]: ../modellang_core/cli/information.py
[cli.inspection.py]: ../modellang_core/cli/inspection.py
[cli.main.py]: ../modellang_core/cli/main.py
[cli.meteorology.py]: ../modellang_core/cli/meteorology.py
[cli.modal.py]: ../modellang_core/cli/modal.py
[cli.passages.py]: ../modellang_core/cli/passages.py
[cli.physics.py]: ../modellang_core/cli/physics.py
[cli.probability.py]: ../modellang_core/cli/probability.py
[cli.reasoning.py]: ../modellang_core/cli/reasoning.py
[cli.registry.py]: ../modellang_core/cli/registry.py
[cli.repairs.py]: ../modellang_core/cli/repairs.py
[cli.repl.py]: ../modellang_core/cli/repl.py
[cli.reporting.py]: ../modellang_core/cli/reporting.py
[cli.sdk.py]: ../modellang_core/cli/sdk.py
[cli.search.py]: ../modellang_core/cli/search.py
[cli.selftest.py]: ../modellang_core/cli/selftest.py
[cli.si.py]: ../modellang_core/cli/si.py
[cli.truth_tables.py]: ../modellang_core/cli/truth_tables.py
[cli.verification.py]: ../modellang_core/cli/verification.py
[discovery package]: ../modellang_core/discovery/__init__.py
[discovery.analysis.py]: ../modellang_core/discovery/analysis.py
[discovery.conjectures.py]: ../modellang_core/discovery/conjectures.py
[discovery.observations.py]: ../modellang_core/discovery/observations.py
[discovery.verification.py]: ../modellang_core/discovery/verification.py
[distribution package]: ../modellang_core/distribution/__init__.py
[packages.py]: ../modellang_core/distribution/packages.py
[resolver.py]: ../modellang_core/distribution/resolver.py
[storage.py]: ../modellang_core/distribution/storage.py
[trust.py]: ../modellang_core/distribution/trust.py
[documents package]: ../modellang_core/documents/__init__.py
[citation.py]: ../modellang_core/documents/citation.py
[extraction.py]: ../modellang_core/documents/extraction.py
[review.py]: ../modellang_core/documents/review.py
[tracing.py]: ../modellang_core/documents/tracing.py
[editor package]: ../modellang_core/editor/__init__.py
[document.py]: ../modellang_core/editor/document.py
[positions.py]: ../modellang_core/editor/positions.py
[server.py]: ../modellang_core/editor/server.py
[workbench.py]: ../modellang_core/editor/workbench.py
[workspace.py]: ../modellang_core/editor/workspace.py
[element data]: ../modellang_core/elements.csv
[explorer.html]: ../modellang_core/explorer.html
[interactive package]: ../modellang_core/interactive/__init__.py
[interactive.comparison.py]: ../modellang_core/interactive/comparison.py
[interactive.construct.py]: ../modellang_core/interactive/construct.py
[interactive.discourse.py]: ../modellang_core/interactive/discourse.py
[interactive.explorer.py]: ../modellang_core/interactive/explorer.py
[interactive.inference.py]: ../modellang_core/interactive/inference.py
[interactive.registry.py]: ../modellang_core/interactive/registry.py
[interactive.repl.py]: ../modellang_core/interactive/repl.py
[interactive.repl_help.py]: ../modellang_core/interactive/repl_help.py
[interop package]: ../modellang_core/interop/__init__.py
[exchange.py]: ../modellang_core/interop/exchange.py
[graphview.py]: ../modellang_core/interop/graphview.py
[lean.py]: ../modellang_core/interop/lean.py
[lean_proofs.py]: ../modellang_core/interop/lean_proofs.py
[structured.py]: ../modellang_core/interop/structured.py
[toon.py]: ../modellang_core/interop/toon.py
[vocabularies.py]: ../modellang_core/interop/vocabularies.py
[Proof kernel]: ../modellang_core/kernel.py
[language package]: ../modellang_core/language/__init__.py
[composition.py]: ../modellang_core/language/composition.py
[constraints.py]: ../modellang_core/language/constraints.py
[declarations.py]: ../modellang_core/language/declarations.py
[diagnostics.py]: ../modellang_core/language/diagnostics.py
[domains.py]: ../modellang_core/language/domains.py
[introspection.py]: ../modellang_core/language/introspection.py
[loading.py]: ../modellang_core/language/loading.py
[module_syntax.py]: ../modellang_core/language/module_syntax.py
[native.py]: ../modellang_core/language/native.py
[provenance.py]: ../modellang_core/language/provenance.py
[records.py]: ../modellang_core/language/records.py
[repairs.py]: ../modellang_core/language/repairs.py
[resolution.py]: ../modellang_core/language/resolution.py
[results.py]: ../modellang_core/language/results.py
[serialization.py]: ../modellang_core/language/serialization.py
[signatures.py]: ../modellang_core/language/signatures.py
[source.py]: ../modellang_core/language/source.py
[syntax.py]: ../modellang_core/language/syntax.py
[validation.py]: ../modellang_core/language/validation.py
[lexical.py]: ../modellang_core/lexical.py
[logic package]: ../modellang_core/logic/__init__.py
[arguments.py]: ../modellang_core/logic/arguments.py
[contexts.py]: ../modellang_core/logic/contexts.py
[formulas.py]: ../modellang_core/logic/formulas.py
[frames.py]: ../modellang_core/logic/frames.py
[fuzzy.py]: ../modellang_core/logic/fuzzy.py
[horn.py]: ../modellang_core/logic/horn.py
[inference.py]: ../modellang_core/logic/inference.py
[learning.py]: ../modellang_core/logic/learning.py
[modal.py]: ../modellang_core/logic/modal.py
[logic.proofs package]: ../modellang_core/logic/proofs/__init__.py
[logic.proofs.prover.py]: ../modellang_core/logic/proofs/prover.py
[logic.proofs.search.py]: ../modellang_core/logic/proofs/search.py
[logic.proofs.solver.py]: ../modellang_core/logic/proofs/solver.py
[logic.proofs.strategies.py]: ../modellang_core/logic/proofs/strategies.py
[revision.py]: ../modellang_core/logic/revision.py
[spatial.py]: ../modellang_core/logic/spatial.py
[temporal.py]: ../modellang_core/logic/temporal.py
[truth_tables.py]: ../modellang_core/logic/truth_tables.py
[math package]: ../modellang_core/math/__init__.py
[algebra.py]: ../modellang_core/math/algebra.py
[category.py]: ../modellang_core/math/category.py
[causal.py]: ../modellang_core/math/causal.py
[distributions.py]: ../modellang_core/math/distributions.py
[math.expressions package]: ../modellang_core/math/expressions/__init__.py
[math.expressions.evaluation.py]: ../modellang_core/math/expressions/evaluation.py
[math.expressions.parser.py]: ../modellang_core/math/expressions/parser.py
[math.expressions.structures.py]: ../modellang_core/math/expressions/structures.py
[math.expressions.validation.py]: ../modellang_core/math/expressions/validation.py
[induction.py]: ../modellang_core/math/induction.py
[information.py]: ../modellang_core/math/information.py
[integers.py]: ../modellang_core/math/integers.py
[measures.py]: ../modellang_core/math/measures.py
[probability.py]: ../modellang_core/math/probability.py
[sequences.py]: ../modellang_core/math/sequences.py
[symbolic.py]: ../modellang_core/math/symbolic.py
[natural_language package]: ../modellang_core/natural_language/__init__.py
[natural_language.basic.py]: ../modellang_core/natural_language/basic.py
[natural_language.concepts.py]: ../modellang_core/natural_language/concepts.py
[natural_language.conversation.py]: ../modellang_core/natural_language/conversation.py
[natural_language.lexicon.py]: ../modellang_core/natural_language/lexicon.py
[natural_language.modal.py]: ../modellang_core/natural_language/modal.py
[natural_language.passages.py]: ../modellang_core/natural_language/passages.py
[natural_language.probability.py]: ../modellang_core/natural_language/probability.py
[natural_language.semantics.py]: ../modellang_core/natural_language/semantics.py
[natural_language.time.py]: ../modellang_core/natural_language/time.py
[natural_language.translation.py]: ../modellang_core/natural_language/translation.py
[numeric_syntax.py]: ../modellang_core/numeric_syntax.py
[ontology package]: ../modellang_core/ontology/__init__.py
[concepts.py]: ../modellang_core/ontology/concepts.py
[identity.py]: ../modellang_core/ontology/identity.py
[labels.py]: ../modellang_core/ontology/labels.py
[standard_library.py]: ../modellang_core/ontology/standard_library.py
[vocabulary.py]: ../modellang_core/ontology/vocabulary.py
[parsing.py]: ../modellang_core/parsing.py
[presentation package]: ../modellang_core/presentation/__init__.py
[presentation.analogy.py]: ../modellang_core/presentation/analogy.py
[presentation.explanations.py]: ../modellang_core/presentation/explanations.py
[presentation.rendering.py]: ../modellang_core/presentation/rendering.py
[presentation.search.py]: ../modellang_core/presentation/search.py
[typing marker]: ../modellang_core/py.typed
[reasoning package]: ../modellang_core/reasoning/__init__.py
[reasoning.answers.py]: ../modellang_core/reasoning/answers.py
[reasoning.binding.py]: ../modellang_core/reasoning/binding.py
[reasoning.evidence.py]: ../modellang_core/reasoning/evidence.py
[reasoning.execution.py]: ../modellang_core/reasoning/execution.py
[reasoning.results.py]: ../modellang_core/reasoning/results.py
[reasoning.routing.py]: ../modellang_core/reasoning/routing.py
[reasoning.validation.py]: ../modellang_core/reasoning/validation.py
[runtime package]: ../modellang_core/runtime/__init__.py
[runtime.execution.py]: ../modellang_core/runtime/execution.py
[runtime.reporting.py]: ../modellang_core/runtime/reporting.py
[science package]: ../modellang_core/science/__init__.py
[astronomy.py]: ../modellang_core/science/astronomy.py
[biology.py]: ../modellang_core/science/biology.py
[chemistry.py]: ../modellang_core/science/chemistry.py
[geology.py]: ../modellang_core/science/geology.py
[meteorology.py]: ../modellang_core/science/meteorology.py
[physics.py]: ../modellang_core/science/physics.py
[si.py]: ../modellang_core/science/si.py
[sdk package]: ../modellang_core/sdk/__init__.py
[sdk.contracts.py]: ../modellang_core/sdk/contracts.py
[sdk.mcp.py]: ../modellang_core/sdk/mcp.py
[sdk.protocol.py]: ../modellang_core/sdk/protocol.py
[sdk.requests.py]: ../modellang_core/sdk/requests.py
[sdk.rest.py]: ../modellang_core/sdk/rest.py
[sdk.service.py]: ../modellang_core/sdk/service.py
[standard ontologies]: ../modellang_core/stdlib
[storage package]: ../modellang_core/storage/__init__.py
[storage.benchmark.py]: ../modellang_core/storage/benchmark.py
[storage.database.py]: ../modellang_core/storage/database.py
[storage.limits.py]: ../modellang_core/storage/limits.py
[storage.migration.py]: ../modellang_core/storage/migration.py
[storage.query.py]: ../modellang_core/storage/query.py
[storage.revision.py]: ../modellang_core/storage/revision.py
[tech package]: ../modellang_core/tech/__init__.py
[computer_science.py]: ../modellang_core/tech/computer_science.py
[SDK]: ../modellang_core/v1.py
[verification package]: ../modellang_core/verification/__init__.py
[verification.certificates.py]: ../modellang_core/verification/certificates.py
[verification.deduction.py]: ../modellang_core/verification/deduction.py
[verification.horn.py]: ../modellang_core/verification/horn.py
[verification.serialization.py]: ../modellang_core/verification/serialization.py
[version.py]: ../modellang_core/version.py
[vocabulary.model]: ../modellang_core/vocabulary.model
[Node client]: ../sdk/node/README.md
[Language specification]: ../spec/SPEC.md
[standard vocabulary]: ../spec/SPEC.md#linking-and-standard-vocabulary
[domain suites]: ../tests/README.md#domain-suites
[typed client]: ../tests/e2e/test_e_typed_client.py
[architecture checks]: ../tests/meta/repository/test_m_architecture.py
[inventory checks]: ../tests/meta/repository/test_m_documentation.py
[unit suite inventory]: ../tests/meta/repository/test_m_python_policy.py
[installation harness]: ../tools/test_dist.py
[Distribution checks]: ../tools/verify_distributions.py
[Release verification]: ../tools/verify_release.py
[setting up the environment]: REPOSITORY_TOOLS.md
[change impact map]: architecture/change-impact-map.md
[move inventory]: architecture/domain-subpackages.md#move-inventory
[release contracts]: release-contracts.md
[certificate verification]: verification/README.md
