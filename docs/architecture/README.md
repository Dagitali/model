<!--
README.md
model/docs/architecture

Copyright © 2026 Dagitali LLC.  All rights reserved.

Architecture navigation, component ownership, and editor diagnostics.

Maintainer Notes
- Trace saved files and unsaved buffers through their respective entry points.
- Keep the component map and change-impact links current when modules move.
- Keep implementation evidence separate from proposed design changes.
-->

# Architecture Notes

- [Core Dependencies](#core-dependencies)
  - [Engine Selection and Evidence](#engine-selection-and-evidence)
  - [Validation and Replay](#validation-and-replay)
  - [Source Metadata and Package Storage](#source-metadata-and-package-storage)
  - [Import Cycles](#import-cycles)
  - [Behavior Checks](#behavior-checks)
- [Project Names](#project-names)
  - [Possible Future Package Structure](#possible-future-package-structure)

Start with the [architecture overview], then use the [component map] to trace requests from the CLI,
SDK, or editor to the language engines.  The [design decisions] explain the compatibility
constraints.  Before changing a public interface, use the [change-impact map] to select tests and
the [interface checklist] to review the effect on existing clients.  The [shared procedures] index
links each checklist to the corresponding MODEL policy.

For a change that crosses components, trace the request from its entry point to the code that
produces the result.  The [API guide] distinguishes Python exports from SDK v1 operations.  The
[source inventory] pairs each public contract with its implementation and validation command.

To trace an editor issue, compare the same input in a saved file and an unsaved buffer.  If the CLI
reproduces the issue with the saved files, investigate the shared language implementation.  If only
the editor reproduces it, start in the [server], then check the [document index] and
[module resolver].

For example, the [import buffer test] opens an unsaved dependency that defines `Tile` while the file
on disk still defines `Box`.  The importing document's diagnostic clears and Go to Definition finds
`Tile` without a save.  Run the test from the repository root in the [quality environment].

```sh
python -m pytest tests/integration/editor/test_i_workspace.py::TestWorkspace::test_import_buffers
```

## Core Dependencies

The table traces calls within `modellang_core`.  Start with the client that reproduces the issue.
The CLI and SDK share parsing and proof operations, but they enter them through different functions.

| Entry point | Calls and responsibilities |
| --- | --- |
| `model` or `model repl` | `cli.repl.command` starts the terminal loop. `interactive.repl.Repl` handles workspace edits, delegates reference resolution to `interactive.discourse`, and reads help from `interactive.repl_help`. |
| `model dictionary` | `cli.main.dictionary_command` defaults to `ontology.standard_library.search`, which the shell also uses. With `--project`, it opens the locked project through `distribution.packages.installed` and calls `Project.dictionary`. Both paths preserve declaration locations without running inference. |
| `model verify-dictionaries` | `distribution.packages.command` opens an installed project or unpacks an archive into a temporary directory. `distribution.trust.verify_publishers` checks each dictionary against the consumer’s policy. |
| `model db` | `cli.database.command` opens a `storage.database.Database` for stored queries and revision history. The migration command delegates to `storage.migration`. |
| `model document` | `cli.documents.command` sends review and build requests to `documents.review` and citation checks to `documents.tracing`. |
| `model analogy` | `cli.analogy.command` ranks candidates through `analogy.suggestion`, checks plans through `analogy.verification`, and exports rechecked theorems through `analogy.transfer`. |
| `model import`, `export`, `graph`, and `diff` | Mapped result sets use `interop.structured`. Graph commands use `interop.exchange` for RDF and `interop.graphview` for comparisons and HTML. The TOON reader and writer live in `interop.toon`. |
| `model lean` and `model export --format lean` | `model lean` uses `interop.lean`. For Lean export, `cli.verification.dispatch` calls `interop.lean.export_lean` for supported formulas and natural functions or `interop.lean_proofs.lean` for checked Horn derivations. Neither path needs RDFLib. |
| `model construct` | `interactive.construct.ProofSession` manages proof steps and undo. The shell and editor workbench use the same class. Neither batch construction nor editor requests enter the REPL loop. |
| `model discover`, `model conjecture`, and `model refute` | `cli.discovery.command` calls `discovery.analysis.analyze`. Refutation requests verification and filters the results to refuted goals. |
| `model compile` | `cli.verification.dispatch` validates the source with `language.validation.checked` before writing the inspection IR and module lock. |
| `model prove --certificate` and `model verify` | `cli.verification.dispatch` assembles or replays a certificate. With `--against`, verification also compares the payload with a fresh derivation from source. A module lock requires `--against` and is compared with the regenerated manifest without certificate replay. |
| `model diagnose`, `explain-error`, and `fix` | `cli.repairs` handles previews and writes. `language.repairs` shares candidates with editor code actions and checks resolved meaning before automatic normalization. |
| `model guide` | `cli.agents.command` reads command help or a language topic from `cli.guide`. With `--run`, `cli.agents.run_examples` validates built-in inputs through `language.validation.prepare` and compares the results with the guide. |
| `model grammar`, `model operators`, and `model schema` | `cli.inspection` uses `language.introspection` for the packaged EBNF and Boolean operators shared with the editor. Separately, `cli.agents.command` exports the checked ontology JSON Schema. |
| `model map`, `show`, `find`, and `references` | `cli.inspection` uses the bundled standard library or checked modules and the editor workspace. Reference lookup requires a file. |
| `model type`, `signature`, `capabilities`, and `dependencies` | `cli.inspection` inspects expressions, signatures, or routing metadata. For dependencies it traces each claim through the replayed certificate payload. |
| `model describe` and `model check --json` | `cli.agents.inspect_program` prepares the ontology and returns the checked representation or a validation summary. |
| `model trace` and `model counterexample` | `cli.agents.inspect_program` calls `logic.arguments.argument_reports` for propositional evidence. A Horn trace uses `verification.certificates.certificate`. |
| `model run`, plain `model check`, and `model prove` | `cli.main` calls `runtime.execution.run`, also exported as `modellang_core.run`. The runner prints results through `runtime.reporting`. The CLI maps the Boolean result to exit status 0 or 1. |
| `model truth-table` | `cli.truth_tables.command` validates the ontology and calls `logic.truth_tables` to enumerate assignments independently of the axioms. |
| `model explain` | `cli.verification.dispatch` routes propositional claims to `logic.arguments.explain_arguments`, which checks each conclusion against the axioms. Horn explanations use certificate derivations. |
| `model sdk --rest PORT` or `model sdk --mcp` | `cli.sdk.command` selects `sdk.rest.Server` or `sdk.mcp.serve`. Both submit inline requests to `sdk.service.Service`, which runs `sdk.protocol.dispatch` in a disposable worker. |
| `model sdk` | `cli.sdk.command` passes the terminal streams to `sdk.protocol.serve`, which reads JSON Lines. `sdk.protocol.dispatch` calls the corresponding `v1` operation and preserves the request ID in the response. |
| `model infer` and `:infer` | `cli.reasoning.command` reads a file or stdin. The shell uses its live program. Both use `interactive.inference` for argument parsing and evidence output. Shared binding and projection helpers live in `reasoning.binding`. |
| Python SDK | `v1.check` uses `language.validation.checked`. `v1.ask` and `v1.select` use `reasoning.execution._logic` and `reasoning.binding.bind`. `v1.infer` passes a `Request` to `reasoning.execution.execute`. |
| Editor | `editor.server` delegates to `editor.workspace` and `editor.document`. The editor supplies unsaved text through `language.loading.BUFFERS` so imports see open documents before disk contents. |
| Parsing | `language.syntax.parse` selects the legacy parser, `language.native.compile_native`, or `language.resolution.link` based on the source. Controlled-language input goes through `natural_language.translation.compile_text`. |
| Resolution | `language.resolution.link` calls `language.loading.load` to traverse imports, then passes the bound graph to `language.resolution.link_modules`. The loader parses each source with `language.module_syntax.split` and calls `language.declarations.bind` after visiting its dependencies. |
| Reasoning | `language.validation.prepare` parses the source and calls `language.validation.validate_theory`. Its `validated_closure` helper calls `logic.horn.close`, `logic.horn.verify`, and `language.constraints.validate` in that order. Programs with formulas also run `Prover.consistent`. |
| Certificate replay | `verification.certificates` uses `kernel.replay` to verify a serialized Horn proof or formula deduction. The standalone kernel imports only the Python standard library. |

`lexical.py` defines noncapturing token patterns.  Import them directly when a parser needs only
tokens.  The standalone kernel keeps its own validation rules.

| Pattern | Accepts | Rejects |
| --- | --- | --- |
| `ID` | `Tile`, `_item2` | `2Tile`, `M.Tile` |
| `VARIABLE` | `?item` | `?M.item`, `?2` |
| `NATURAL` | `0`, `12` | `01`, `-1` |
| `POSITIVE` | `1`, `12` | `0`, `01` |
| `REF` | `Tile`, `M.Tile` | `M.Sub.Tile`, `?item` |
| `HORN_TERM` | Identifiers, variables, and natural numbers | `M.Tile` |
| `SOURCE_TERM` | References, variables, and natural numbers | `?M.item` |

`natural_language.passages` translates controlled English into constraints, and
`language.declarations` binds their names and checks operand types across premises and goals.
`math.symbolic` supplies the patterns and translates bound constraints into solver terms.
`logic.proofs.solver` checks both polarities of context and temporal claims and recovers sorted
support labels for those checks, the first-order prover, and the modal checker.  The prover and
proof search share `instantiate`, `open_universal`, and `countermodel` to explain rule applications
and show counterexamples.  The modal checker builds its own witnesses from the frame.  Architecture
tests reject direct, indirect, and deferred imports from the translator or solver helpers into proof
orchestration.

`parsing.ExpressionParser` scans tokens and groups operators by precedence and associativity.  The
formula, mathematics, and modal parsers use `TreeParser` to build tuples.  The Lean reader renders
grouped MODEL text and rejects chained comparisons.  Each grammar supplies its own operand rules and
diagnostics.

`logic.frames.collect` builds finite worlds, checks accessibility and agent relations, and keeps the
source row of each formula.  Frame validation can run without loading Z3.  Once the frame is
complete, `logic.modal.evaluate` checks formula references and sorts, then evaluates goals, laws,
and counterfactuals.  Countermodels copy agent relations so inspection cannot change the frame.

`language.source.bullets` reads indented lists for contexts, analogy, discovery, modal logic,
probability, temporal reasoning, and time-language translation.  List parsing preserves the
offending item’s line number.  Only atom parsing needs the Horn reader.  Context evaluation uses a
fresh solver and symbol table for each context.  Children inherit assumptions from their ancestors.
Goals stay local, and siblings can assign different types to their own symbols.

`language.source` reads headers, indentation, fields, and atoms without opening imports.  Each
`Node` retains its physical line.  `language.module_syntax.split` keeps the original text for
formatting and blanks extension lines before calling `language.native.compile_native`.  This
preserves line numbers even when a native fact follows an import block.  Fuzzy and probability proof
requests remain in source order for their respective evaluators.  Each request retains its original
bullet line even when the expression continues on a second line.  Evaluator errors point to that
bullet or to the named entry in an `evaluate` block.

`language.loading.load` resolves relative, standard, and package imports.  A nested `SourceError`
keeps the dependency's path and text as it travels back to the caller.  `language.declarations.bind`
calls `language.domains.register` before `language.signatures.read_schema` so domain symbols are
available to declarations.  It installs the remaining extensions and reads localized labels last
through `ontology.labels.read_labels`.  Label lookup does not load the dictionary parser.

`language.records` holds modules, signatures, facts, and selections.  `language.results` describes
optional domain outputs.  `language.serialization` renders native bodies and inspection JSON.
`language.native.serialize` checks regenerated bodies and preserves original source for modern
linked modules.

Within `natural_language/`, `translation` compiles and renders passages and handles normalization,
comparison, and review.  It calls `semantics` to resolve references and `lexicon` to load a
dictionary.  The semantic reader uses the lexicon's statement type and label lookup.  Neither lower
layer imports the compiler, even inside a function.  The default dictionary remains
`modellang_core/vocabulary.model` in both source and installed packages.

The document reader, `natural_language.conversation`, and discourse resolver use
`natural_language.passages` for advanced English.  The package root exports its `compile_passage`
function.  Concept, modal, probability, and time adapters translate wording for the respective
engines.  The module linker asks the probability adapter to validate quoted claims before
calculating distributions.  These claims remain unasserted.

The information command and probability engine share finite distributions and exact Shannon
measures.  They can evaluate linked data independently.  File commands still validate the whole
program before reporting results.  Modal frames use `language.source.day` to parse dates without
loading temporal reasoning.  `logic.temporal.day` remains available to callers.

The console script and module entry point call `cli.main`.  The dispatcher handles overview and
topic requests through `cli.help` and validates file options through `cli.arguments`.  The public
English codecs live in `natural_language.basic`, so importing the SDK does not load the CLI.  The
domain adapters in `cli/` parse arguments, write results and diagnostics, and return exit codes.
The dispatcher starts `cli.repl` for both `model` and `model repl`.  The shell session itself never
imports the CLI.  Shell and file commands such as `:astronomy` and `model astronomy` resolve their
engine through `interactive.registry.evaluate` only when requested.  The shell passes its current
program directly, bypassing file loading.

For registered adapters, `cli.main.dispatch_registered` uses `cli.registry.command_module` to load
the selected module.  The dispatcher preserves the verb for `guide`, `schema`, `discover`,
`conjecture`, `refute`, `understand`, and `equivalent`.  Other handlers receive the remaining
arguments.  The dispatcher passes registered names to the file parser so `cli.arguments` can build
help without importing the registry.  Callers of `main` receive status 0 for help and 2 for usage
errors.  The executable converts that return value to a process exit status.
`cli.arguments.parse_arguments` handles parser exits for command adapters.
`cli.reporting.run_report` writes results to stdout and diagnostics to stderr.  Physics and
chemistry use status 1 for calculation errors and status 2 for usage errors.

`cli.arguments.file_operations` registers subcommands that take an ontology path first.  Each
command declares its remaining operands in evaluation order and uses
`language.validation.checked_file` to load the ontology.

The SDK uses `sdk.requests.resolve_input` to select text or a file.  Both the SDK and `model infer`
use `reasoning.validation.read_file` for file input.  The same module validates expressions and
translates located failures through `model_errors`.  Numeric engines use
`language.results.Evaluation`.  Shared reasoning records live in `reasoning.results`, and
`sdk.contracts` adds the consistency check response.  The public `modellang_core.contracts` module
re-exports the same objects.

The REPL supplies its live text and
path directly.  Each request retains its own program, proof, index, and optional solver.  The editor
reuses that state for diagnostics and proofs within one request.  A later request checks the current
buffer and imports again.

`reasoning.binding.bind` adds a temporary question without editing the document.  The CLI, SDK, and
REPL use `reasoning.binding.project` to return distinct rows in the same order.  The editor converts
one-based source diagnostics to zero-based UTF-16 ranges.  SDK errors retain the original path,
line, and column, including the location of a failure inside an import.

### Engine Selection and Evidence

For `v1.infer`, trace the request through three steps.

1. `reasoning.routing.Request.route` checks the operation, expression, engine constraint, and optional world
   before loading the ontology.  A combined expression lists each engine once in first-use order.
   Parsers, engines, and the router recognize calls through `numeric_syntax`.  The router assigns
   those names to engines and checks which profiles a request can combine.
2. `reasoning.execution.execute` obtains the required context and invokes the selected engine.  Ground
   questions and projections share `reasoning.execution._logic` with the SDK's ask and select operations.
3. `reasoning.evidence` adapts the native answer without running inference.  `Result.export` copies the SDK
   payload, preserving empty projections.  `render` formats that payload for terminal clients.

When the logical solver cannot decide a necessary check, it returns `INCONCLUSIVE` with a reason.  A
modal timeout can produce `UNKNOWN` with a reason.  The separate `model search` command also reports
`UNKNOWN` when it exhausts its solver budget before replay.  Preserve both the status and the
reason.  An unresolved proof request exits with status 1.  Displayed evidence is separate from the
portable certificate verified by the standalone kernel.

### Validation and Replay

Arrows trace validation, Horn proofs, and formula deductions.  The linker runs only for inputs that
need it.  A client that already has a certificate can replay it without loading the ontology.

```mermaid
flowchart TD
    CLI["runtime.execution.run"] --> Prepare["language.validation.prepare"]
    Editor["Doc.diagnostics"] --> Prepare
    CLI --> Runner["runtime.execution.execute_prepared"]
    Editor --> Proofs["Doc._proofs"] --> Runner
    Editor --> Diagnostic["language.diagnostics.error"]
    Main --> Diagnostic
    Main --> Repairs["cli.repairs.command"] --> Diagnose["language.repairs.diagnose"]
    Diagnose --> Prepare
    Diagnose --> Candidates["language.repairs.report"]
    Editor --> Candidates
    Main --> Candidates
    Requests["reasoning.validation.model_errors"] --> Diagnostic
    Runner --> Report["runtime.reporting.report"]
    Runner --> Commands["runtime.execution.execute_commands"]
    Commands -->|select| Project["reasoning.binding.project"]
    Runner --> Prove["runtime.execution.prove"]
    Prove -->|automatic| SearchReport["runtime.reporting.search"]
    SearchReport --> SearchText["presentation.search.format_search"]
    SearchCLI["cli.search.command"] --> SearchText
    Report --> AnalogyText["presentation.analogy.display_analogy"]
    SDK["v1.check"] --> Check["language.validation.checked"]
    Ask["v1.ask / v1.select"] --> LogicRequest["reasoning.execution._logic"]
    LogicRequest --> Bind["reasoning.binding.bind"]
    LogicRequest -->|select| Project
    REPL["Repl.question"] --> Bind
    REPL -->|select| Commands
    REPL -->|ground question| Answer["reasoning.answers.answer"]
    LogicRequest -->|ground question| Answer
    Bind --> Merge["language.composition.merge"]
    Bind --> Temporary["language.composition.temporary"]
    Bind --> Prepare
    Check --> Prepare
    Prepare --> Parse["language.syntax.parse"]
    Parse --> Link["language.resolution.link"]
    Link --> Load["language.loading.load"]
    Link --> Assemble["language.resolution.link_modules"]
    Assemble --> Extensions["language.resolution._link_extensions"]
    Load --> Packages["distribution.packages.installed"] --> Locks["distribution.storage.read_lock"]
    Packages --> Resolver["distribution.resolver.local"]
    Packages --> Trust["distribution.trust.verify_publishers"]
    Load --> Split["language.module_syntax.split"]
    Split --> Compile["language.native.compile_native"]
    Load --> Declarations["language.declarations.bind"]
    Declarations --> Register["language.domains.register"]
    Declarations --> Signatures["language.signatures.read_schema"]
    Declarations --> Install["language.domains.install"]
    Install --> Contexts["logic.contexts.collect"]
    Declarations --> Logic["logic.formulas.collect"]
    Install --> Math["math.expressions.validation.setup and math.algebra.setup"]
    Extensions --> Probability["math.probability.collect"]
    Probability --> Measures["math.measures"]
    Info["math.information.describe"] --> Measures
    Measures --> Distributions["math.distributions"]
    Probability --> Distributions
    Info --> Distributions
    Register --> Category["math.category.read_block"]
    Register --> Science["science subject readers"]
    Register --> Tech["tech.computer_science.read_block"]
    Compile --> Definitions["ontology.concepts.definition"]
    Declarations --> Concepts["ontology.concepts.signatures and exclusions"]
    Declarations --> Labels["ontology.labels.read_labels"]
    Prepare --> Theory["language.validation.validate_theory"]
    Theory --> Closure["language.validation.validated_closure"]
    Closure --> Close["1. logic.horn.close"]
    Closure --> Verify["2. logic.horn.verify"]
    Closure --> Validate["3. language.constraints.validate"]
    Theory --> Consistency["Prover.consistent for formulas"]
    Extensions --> Plan["discovery.conjectures.prepare"]
    Assemble -->|scripted proof| Derive["verification.horn.derive"]
    Entry["model and python -m modellang_core"] --> Main["cli.main"]
    Main -->|run, check, prove| CLI
    SDKv1["v1.infer"] --> Execute
    Main --> Args["cli.arguments"] --> ProofCLI
    Main --> Registry["cli.registry"] -->|on demand| Infer["cli.reasoning"]
    Infer --> Shared["interactive.inference"] --> Execute["reasoning.execution"]
    Main --> Shell["cli.repl"] --> Session["interactive.repl"]
    Session -->|infer| Shared
    ProofCLI["cli.verification.dispatch"] -->|prove with certificate| Certificate
    ProofCLI -->|Horn proof export| LeanProof["interop.lean_proofs.lean"]
    ProofCLI --> Write["verification.serialization.output"]
    Certificate["verification.certificates.certificate"] --> Horn["verification.horn.horn_payload"]
    Certificate --> Derive
    Certificate --> Deduction["verification.deduction.deduction_payload"]
    Certificate --> Pack["verification.certificates.pack"]
    Pack --> Replay["kernel.replay"]
    ProofCLI -->|verify proof| Replay
    ProofCLI -->|verify proof against source| Certificate
    ProofCLI -->|verify lock against source| Manifest["language.provenance.manifest"]
    Certificate --> Manifest
```

The shell resolves references before `natural_language.conversation.translate` turns a sentence into
a native request.  `reasoning.binding.bind` merges a temporary section into a separate source string
so questions leave the session premises unchanged.  Both clients use `reasoning.answers.answer` for
ground verdicts.  The root package loads `Repl` and `run` on demand.  SDK queries can bind and
project rows without loading the shell or terminal reporting.

Parsing returns the ontology name, facts, rules, and commands.  Resolution must retain the source of
each declaration so an error in an import points to that file.  The CLI keeps the verified proof,
index, and optional prover for command execution.  The SDK check builds its summary from the
validated program.  For ground questions, `reasoning.execution._logic` calls
`reasoning.answers.answer`.  For quantified questions, it parses the formula and asks the prover for
a verdict.  The parser expands restricted quantifiers and unique existence into ordinary binders,
connectives, and equality.  The same fallback handles propositions and declared predicate calls.
Selections project query bindings.

`logic.horn.verify` checks the in-memory derivation against facts and rules.  `kernel.replay` checks
serialized evidence both when the package creates a certificate and when a client verifies one.
Keep parsing, name resolution, and proof search outside the standalone kernel.  The CLI validates
sources through `language.validation` and writes artifacts through
`verification.serialization.output`.

### Source Metadata and Package Storage

Two kinds of locks serve different consumers.  Keep their dependencies separate.

- Certificate assembly uses `language.provenance.manifest`.  Database snapshots use
  `language.provenance.sources`.  Neither consumer imports the other.  Both read the linked module
  graph in depth-first declaration order, recording each namespace once and retaining aliases on
  every parent.  The certificate lock (`MODEL-lock/1`) records versions and source hashes.  Database
  snapshots retain the source text.  Neither operation reopens files.
- `distribution.packages` delegates file access and lock validation to `distribution.storage`.  The
  storage module uses name and commit patterns from `distribution.resolver` and checks
  `MODEL-packages/1` records without constructing a project.  The original storage helpers remain
  available from `packages`.  Archive handling and project commands stay in `packages`.
- `storage.revision.RevisionStore` manages SQLite transactions and revision history.
  `storage.database.Database` extends it with inference, queries, and migration.  The migration
  service copies proof rows through the revision store without importing the database facade.  Both
  `SELECT` and `DISCOVER` use `storage.limits.row_limit` in `storage.query`.
- `cli.discovery` and the root `discover` export use `discovery.analysis.analyze`.  Source linking
  prepares candidates in `discovery.conjectures`.  Direct analysis and database loading both call
  `discovery.analysis.discover` on the original closure.  `discovery.observations` measures support
  and `discovery.verification` checks goals.  Stored queries filter the saved results without
  rerunning inference.

The graph below shows how each client obtains discovery results.  The database saves the checked
rows when loading a revision.  A later query can filter those rows without running the solver.

```mermaid
flowchart TD
    Command["cli.discovery.command"] --> Analyze["discovery.analysis.analyze"]
    Python["modellang_core.discover"] --> Analyze
    Analyze --> Assess["discovery.analysis.discover"]
    Load["storage.database.Database.load"] --> Assess
    Assess --> Observe["discovery.observations.summarize"]
    Assess -->|verification requested| Goal["discovery.verification.check_goal"]
    Assess --> Patterns["math.sequences.patterns"]
    Load --> Sources["language.provenance.sources"]
    Load -->|save results| Snapshot["Revision bindings"]
    Query["storage.query.execute"] -->|read DISCOVER rows| Snapshot
    Query --> Limit["storage.limits.row_limit"]
```

Run the focused tests after changing these boundaries.

```sh
python -m pytest tests/unit/language/test_u_provenance.py tests/unit/distribution tests/unit/storage \
    tests/integration/verification tests/integration/storage tests/integration/discovery \
    tests/integration/distribution
```

The `model document` command delegates to `cli/documents.py` for arguments, output files, and
terminal messages.  In `documents/`, review selects proposed statements for citation rendering.
Tracing independently extracts the original passages and checks their digest, locations, quotations,
and targets.  The module loader reads citations without invoking the command.

### Import Cycles

Run `make test-meta` to check the import graph in `tests/meta/repository/test_m_architecture.py`.
The check rejects initialization cycles and includes deferred and type-only imports in cycle checks
within `cli`, `language`, `logic.proofs`, `discovery`, `reasoning`, and `verification`.  It rejects
reciprocal imports between a native language module and any other module.  It also follows
function-local and type-only imports when tracing paths from reasoning engines to the CLI, REPL, and
editor.  Inference reads session data through a protocol so it can run without importing the REPL.
The standalone kernel may import only standard-library modules.  The checker reads import statements
and literal `importlib.import_module` and `__import__` calls without executing them.  Computed
module names are allowed for client command dispatch but rejected in the kernel, where the checker
must be able to verify each dependency.  The certificate integration tests also run a copy of the
kernel with `python -IS`.

The runtime graph includes package initialization, deferred imports, both command registries, and
self-test loaders.  It excludes type-only imports.  The remaining cyclic group involves the language
linker and domain readers.  Neither command registry loads the shell.
`tests/meta/repository/runtime_cycles.json` records only the edges on those cycles.  A new edge that
closes a cycle fails with its dependency path, even inside an existing group.  The SDK and shell
cannot import each other, the editor, or the CLI, even through a helper.  The SDK boundary includes
the public `contracts` and `v1` modules.  The editor can use proof sessions and graph previews
without importing the CLI.  The CLI initializer exposes `main` and leaves command adapters unloaded.
Startup cannot reach other clients through a helper.  Imports in decorators and default arguments
run when Python defines the function, even if nobody calls it.  The body of a function or lambda
runs later.

The architecture tests also trace deferred, literal dynamic, and type-only imports through
intermediate modules.  Within the five execution packages, the following table lists the allowed
destinations in *other* packages.  A named module permits its initializer but no sibling modules.  A
violation reports a shortest import path from the offending service.

| Importing Package | Allowed Destinations Within This Group |
| --- | --- |
| `interop` | `language`, `presentation.rendering` |
| `language` | `presentation.rendering` |
| `presentation` | None |
| `reasoning` | `language`, `presentation.explanations`, `presentation.rendering` |
| `runtime` | `language`, `presentation`, `reasoning.binding` |

The installed client checks the SDK result against the exported reasoning result before loading the
CLI.  It resolves both console scripts, sends an initialization request to `model-lsp`, checks help
in a fresh interpreter, and loads each registered command from the installation.  The distribution
smoke test exercises both `model` and `python -m modellang_core`.  It compares JSON Lines replies
with the checkout and checks the path, line, and column for malformed standard input.

Several imports occur inside functions.  Moving them to module scope can expose partially
initialized modules.  Check these paths before extracting a function.

- `language.syntax.parse` imports `language.resolution.link` locally.  Single-file compilation uses
  `language.native` directly and never calls back into the parser dispatcher.
- `language.resolution.link_modules` imports `verification.horn.derive` for explicit proofs.  The
  Horn builder receives a manifest from the caller, so it never needs to load the parser or linker.
- `language.resolution._link_extensions` loads `documents.citation.citations` for citation blocks
  and `analogy.verification.evaluate_plan` for analogy plans.  Theory loading and plan reading call
  back into validation.  Keep these imports local so linking can finish initialization.
- The REPL loads `interactive.inference` for `:infer`.  The editor uses `runtime.execution`
  directly.  The SDK binds questions without importing the terminal runner.

### Behavior Checks

Run `make conformance` before and after moving code.  The [conformance runner] compares the
[compatibility baseline] with SDK validation results, CLI exit statuses, and counts by proof
verdict.  Compare verdicts even when the exit status is unchanged.  A refutation and an unanswered
question can both return status 1.

Use the [SDK tests] to check individual requests across clients.  The following fixtures keep
expected results independent of the implementation under test.

| Fixture | Observable behavior |
| --- | --- |
| [Shared cases] | SDK v1 check summaries, ask statuses, ordered select results, inference payloads, and error codes across Python and Node.js. |
| `test_proof_outcome` | Python and JSON Lines return the full answer including the explanation. The CLI prints the same verdict and exits with 0 for `PROVED` or 1 for `DISPROVED` and `UNKNOWN`. |
| `test_diagnostic_location` | Syntax and resolution failures preserve the source path, one-based line and column, and message for stdin and imported files. The CLI exits with 2 and writes the diagnostic to stderr. |

Run these checks on both sides of a move.  Investigate any difference against the original fixture
before changing expectations.  Include editor buffers and standalone replay because neither path is
exercised by an SDK response alone.

```sh
make conformance
python -m pytest tests/unit/sdk tests/integration/sdk tests/integration/editor \
    tests/unit/verification tests/unit/cli/test_u_verification.py tests/unit/test_u_kernel.py
```

## Project Names

The GitHub repository is `Dagitali/model`.  The Python distribution is `modellang-core`, the import
is `modellang_core`, and the executable is `model`.

One installation provides both terminal commands and the Python API.  The arrows show how each
public name reaches the installed code.  Use the distribution name when installing and the
underscore form when importing.

```mermaid
flowchart TD
    D["Install modellang-core"] --> M["model"]
    D --> L["model-lsp"]
    D --> P["import modellang_core"]
    D --> Module
    M --> C["cli.main"]
    Module["python -m modellang_core"] --> C
    A -->|sdk| Transport["cli.sdk"] -->|JSON Lines| Protocol["sdk.protocol"]
    Transport -->|--rest| HTTP["sdk.rest"] --> Service["sdk.service"]
    Transport -->|--mcp| MCP["sdk.mcp"] --> Service
    Service -->|disposable worker| Protocol
    Protocol --> API["Python SDK v1"]
    P --> API
    API --> Requests["sdk.requests"]
    L --> S["editor.server.serve"]
    C -->|repl or no arguments| Startup["cli.repl"] --> R["interactive.repl"]
    C --> A["cli.registry.command_module"]
    A --> Adapter["Domain adapter in cli/"]
    Adapter --> Shared["interactive.registry"]
    R -->|Live program| Shared
    Shared -->|On demand| Engine["Domain engine"]
    S --> E["editor.workspace.Workspace"] --> Doc["editor.document.Doc"]
    Doc --> Positions["editor.positions"]
    S --> W["editor.workbench.Workbench"] --> Proof["interactive.construct.ProofSession"]
```

The [core boundary baseline] records the v0.6.0 import graph, public bindings, test paths, and
proposed moves.  The [execution baseline] maps v0.7.0 callers, proposed extractions, test
coverage, and recorded client and proof results.  The [domain subpackage map] lists current imports
and test locations for domain engines, ontology dictionaries, package management, and interactive
and editor services.

### Possible Future Package Structure

Today one Python distribution, `modellang-core`, includes all six capabilities.  The names below
describe potential boundaries within this repository or across separate projects.  Only the core
package is built today.  The command names remain `model` and `model-lsp`.

| Distribution | Responsibility |
| --- | --- |
| `modellang-core` | Language implementation and reasoning engine |
| `modellang-cli` | Command-line interface and REPL |
| `modellang-sdk` | Programmatic interfaces |
| `modellang-lsp` | Language server |
| `modellang-stdlib` | Standard ontologies |
| `modellang-lean` | Lean interoperability |

[component map]: ../../ARCHITECTURE.md
[design decisions]: ../../DESIGN.md
[architecture overview]: ../../README.md#architecture
[document index]: ../../modellang_core/editor/document.py
[server]: ../../modellang_core/editor/server.py
[module resolver]: ../../modellang_core/language/loading.py
[compatibility baseline]: ../../spec/compatibility-baseline.json
[shared cases]: ../../spec/sdk-v1-cases.json
[import buffer test]: ../../tests/integration/editor/test_i_workspace.py
[SDK tests]: ../../tests/integration/sdk/test_i_sdk.py
[conformance runner]: ../../tools/conformance.py
[quality environment]: ../REPOSITORY_TOOLS.md
[API guide]: ../api/README.md
[shared procedures]: ../engineering.md#shared-procedures
[source inventory]: ../source-inventory.md#maintained-sources
[change-impact map]: change-impact-map.md
[core boundary baseline]: core-boundaries.md
[domain subpackage map]: domain-subpackages.md
[execution baseline]: execution-dependencies.md
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
