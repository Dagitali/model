<!--
CHANGELOG.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

History of user-visible changes and compatibility corrections.

Maintainer Notes
- Preserve dated entries and group pending changes under Unreleased.
- Keep release headings aligned with the roadmap and versioned notes.
- Keep version headings unlinked and put per-version links in the release archive.
- Keep local links and documented behavior consistent with repository sources.
-->

# Changelog

This changelog groups pending changes by the part of MODEL they affect.  The [release notes archive]
links each version to its compatibility guidance, validation evidence, and rollback instructions.
Use the [reading guide] to check the evidence for a particular release.

- [Unreleased](#unreleased)
- [\[0.9.0\] - 2027-01-02](#090---2027-01-02)
- [\[0.8.0\] - 2027-01-02](#080---2027-01-02)
- [\[0.7.4\] - 2027-01-01](#074---2027-01-01)
- [\[0.7.3\] - 2027-01-01](#073---2027-01-01)
- [\[0.7.2\] - 2027-01-01](#072---2027-01-01)
- [\[0.7.1\] - 2027-01-01](#071---2027-01-01)
- [\[0.7.0\] - 2026-12-31](#070---2026-12-31)
- [\[0.6.2\] - 2026-12-31](#062---2026-12-31)
- [\[0.6.1\] - 2026-12-31](#061---2026-12-31)
- [\[0.6.0\] - 2026-12-31](#060---2026-12-31)
- [\[0.5.2\] - 2026-12-30](#052---2026-12-30)
- [\[0.5.1\] - 2026-12-30](#051---2026-12-30)
- [\[0.5.0\] - 2026-12-30](#050---2026-12-30)
- [\[0.4.2\] - 2026-12-30](#042---2026-12-30)
- [\[0.4.1\] - 2026-12-30](#041---2026-12-30)
- [\[0.4.0\] - 2026-12-30](#040---2026-12-30)
- [\[0.3.1\] - 2026-12-29](#031---2026-12-29)
- [\[0.3.0\] - 2026-12-29](#030---2026-12-29)
- [\[0.2.3\] - 2026-12-29](#023---2026-12-29)
- [\[0.2.2\] - 2026-12-28](#022---2026-12-28)
- [\[0.2.1\] - 2026-12-28](#021---2026-12-28)
- [\[0.2.0\] - 2026-12-28](#020---2026-12-28)
- [\[0.1.4\] - 2026-12-26](#014---2026-12-26)
- [\[0.1.3\] - 2026-12-26](#013---2026-12-26)
- [\[0.1.2\] - 2026-12-25](#012---2026-12-25)
- [\[0.1.1\] - 2026-12-25](#011---2026-12-25)
- [\[0.1.0\] - 2026-12-23](#010---2026-12-23)
  - [Python Package and SDK](#python-package-and-sdk)
  - [Repository Guardrails](#repository-guardrails)
  - [Dependencies and Installation](#dependencies-and-installation)
  - [Release Artifacts and Publication](#release-artifacts-and-publication)
  - [TestPyPI Verification](#testpypi-verification)
- [\[0.0.0\] - 2026-12-21](#000---2026-12-21)
  - [Language and Reasoning](#language-and-reasoning)
  - [Developer Tools](#developer-tools)

## Unreleased

- Split unique existence into existence and at-most-one constraints to reduce the risk of solver
  cancellation.  First-order verdicts now include the configured time limit on timeout or
  cancellation.
- Security checks reject stale Python and editor locks.  CI retains filtered dependency results,
  secret scan outcomes, and static analysis counts even when a check fails.
- Raised minimum versions for cryptography, RDFLib, SymPy, and Z3 while retaining the RDFLib 8 upper
  bound.  Pinned external pre-commit hooks and the enterprise example base image.  Hook installation
  and configuration changes now require full commit IDs for external repositories.
- Added cross-platform dependency audits, redacted Git history checks, Python security checks, and
  an inventory and vulnerability scan for the enterprise image.  Container builds now require the
  hashed runtime export described in `SDK.md`.  The pinned Trixie base supports the locked Z3 wheel
  on Linux ARM64.  CI checks the image inventory against the locked Python environment.

## [0.9.0] - 2027-01-02

[MODEL v0.9.0] — Added bounded REST and MCP reasoning, review of AI-generated claims, and matching
Python and Node.js examples for business rules.

## [0.8.0] - 2027-01-02

[MODEL v0.8.0] — Added interactive proof trees, ontology comparisons that explain lost support, and
offline dictionary navigation in VS Code.

## [0.7.4] - 2027-01-01

[MODEL v0.7.4] — Fixed embedded CLI exits on help and usage errors, separated shell commands from
CLI startup, and isolated SDK requests and JSON Lines transport.

## [0.7.3] - 2027-01-01

[MODEL v0.7.3] — Patched minimatch in the VS Code extension, required dependency audits for pull
requests and merge queues, and added a verified editor inventory to release assets.

## [0.7.2] - 2027-01-01

[MODEL v0.7.2] — Fixed SDK comparisons in automated distribution checks and exposed errors from
failed SDK processes.

## [0.7.1] - 2027-01-01

[MODEL v0.7.1] — Separated program execution from evidence formatting and shared exact calculations
between probability and information theory.

## [0.7.0] - 2026-12-31

[MODEL v0.7.0] — Extended RDF vocabulary mappings and added typed imports for CSV, JSON, SQL, and
SPARQL results with row and column citations.

## [0.6.2] - 2026-12-31

[MODEL v0.6.2] — Separated parsing, reasoning, and command dispatch while preserving SDK v1
responses, CLI exit codes, and proof evidence.

## [0.6.1] - 2026-12-31

[MODEL v0.6.1] — Reorganized language and domain services, discovery, and proof verification while
preserving public Python exports, CLI commands, and both certificate formats.

## [0.6.0] - 2026-12-31

[MODEL v0.6.0] — Extended independent proof replay to selected natural deduction, resolution,
equality, and finite set rules.  Defined reasoning profiles and documented four experimental logic
fragments.

## [0.5.2] - 2026-12-30

[MODEL v0.5.2] — Moved eleven guides into topic folders and retired five forwarding pages.  The
guide index and source archive checks now cover all 16 root Markdown files and 45 guides.

## [0.5.1] - 2026-12-30

[MODEL v0.5.1] — Reorganized storage, interoperability, document processing, and analogy while
preserving public Python imports and CLI commands.  Analogy transfer now requires a target-only
proof for every selected theorem.

## [0.5.0] - 2026-12-30

[MODEL v0.5.0] — Added distributed ontology dictionaries, publisher verification, and offline proof
replay across independent sources.  Conflict reports distinguish empty classes from inconsistent
premises.

## [0.4.2] - 2026-12-30

[MODEL v0.4.2] — Organized 28 guides by Python subpackage and added a single index for finding them.
Release checks now verify each guide’s location and contents in the source archive.

## [0.4.1] - 2026-12-30

[MODEL v0.4.1] — Reorganized ontology, package management, and editor services into separate Python
subpackages.  Public Python exports, CLI commands, and package locks remain compatible.

## [0.4.0] - 2026-12-30

[MODEL v0.4.0] — Added ontology dictionaries with stable term IDs, multilingual labels, and conflict
diagnostics.  Search standard terms and open their original declarations from the CLI or shell.

## [0.3.1] - 2026-12-29

[MODEL v0.3.1] — Grouped controlled-language translation and interactive tools into separate Python
subpackages.  Public imports, CLI commands, and saved proofs remain compatible.

## [0.3.0] - 2026-12-29

[MODEL v0.3.0] — Added typed predicate signatures, restricted quantifiers, unique existence, and
countermodels.  Controlled English now recognizes adjectives, irregular plurals, and directed verbs.

## [0.2.3] - 2026-12-29

[MODEL v0.2.3] — Rebuilt the editor extension with the updated language client and raised the
minimum supported VS Code version to 1.91.

## [0.2.2] - 2026-12-28

[MODEL v0.2.2] — Updated Commitizen, Ruff, and mypy pre-commit hooks and synchronized package
versions.

## [0.2.1] - 2026-12-28

[MODEL v0.2.1] — Updated GitHub Actions for Node.js setup, Python setup, and Python package
publishing.

## [0.2.0] - 2026-12-28

[MODEL v0.2.0] — Named propositions, deterministic truth tables, and explanations with inference
steps or counterexamples.

- Declare named propositions and combine them with Boolean constants, negation, conjunction,
  disjunction, XOR, implication, and equivalence.  Reject undeclared propositions and inconsistent
  premises before proving claims.
- Generate deterministic truth tables with `model truth-table`.  Classify formulas as tautologies,
  contradictions, or contingencies and set a row limit with `--max-rows`.
- Check propositional validity, satisfiability, and equivalence with `model truth-table`.  Report a
  counterexample when formulas differ and generate bounded CNF and DNF expressions.
- Explain propositional arguments with `model explain`.  Follow numbered modus ponens and modus
  tollens steps, or inspect a counterexample when the conclusion does not follow.
- Group Horn inference, formulas, proof strategies, search, contexts, modal logic, and fuzzy logic
  under `modellang_core.logic`, with proof strategies and search in `logic.proofs`.  The public
  `close`, `verify`, `search_proofs`, `encode_modal`, and `decode_modal` imports remain unchanged.
- Import `SOURCE_TERM` from `modellang_core.lexical` in place of `syntax.TERM` or
  `source_syntax.TERM`.  Use `HORN_TERM` from the same module in place of `logic.TERM`.
- Share exact polynomial fits between discovery and induction.  Load the package exports `Database`
  and `discover` on first access so standalone induction avoids database and query code.
- Clarify when proof verification requires identical steps and how to check alternative proofs.  Run
  complete guide ontologies and check code samples and command names during `make docs`.
- Normalize LF, CRLF, and CR line endings in buffered sources and imports so drafts resume against
  matching files.  Accept tabs in proof commands and stop `model construct --do` batches at `quit`.
- Match short proof-search names only to lemmas and theorems.  Select unnamed ground requests by
  their full reported name.  Reject Boolean and fractional solver budgets in Python.
- Match RDF viewer links by property identity so that shared names and built-in labels do not mix
  unrelated statements.  Require exactly two spaces before each TOON data row.
- Show supporting facts as Fact nodes in explorer proofs, label numeric property values correctly,
  and preserve domain wording in short inference labels.  Refresh the offline geometry snapshot.
- Clear stale explanations and learning proposals when a new `:infer` request starts in the REPL.
  Help still preserves the current question.  Explain the difference between UNKNOWN and
  INCONCLUSIVE in `:help negation`.
- Include domain evaluations and proof requests in `model docs` without publishing verdicts or
  dependency requests.  Distinguish missing HTTPS snapshots from offline tag resolution and reject
  empty project names or a blocked source directory before writing the starter manifest.
- Reject malformed UTC offsets and out-of-range instants before selecting or reverting database
  revisions.  Apply revision and row limits even to long decimal inputs.  Document timestamp
  boundaries and distinguish graph, probability, and discovery plans.
- Preserve the declaring file for imported domain errors and locate malformed quoted claims.
  Identify invalid joint distribution rows and report exact totals at the table header.
- Require ASCII row counts in joint tables and integer display precision from 1 through 100 for
  probability calculations.  Specify Boolean event syntax and independence results.
- Document the Python package exports and explain how SDK checks count compiled facts and rules.
  Have `make docs` compare the export table with the package and validate complete MODEL examples.
- Keep edits to returned distributions and Bayesian traces from changing later calculations.
  Identify Bayesian updates in compound expressions and locate invalid inputs at their source.
- Locate world weight errors in the declaring module and report the exact total for an invalid
  distribution.  Distinguish inconclusive solver checks from events left open by the facts.
- Isolate returned modal alternatives, agent relations, and countermodels so editing a Python result
  cannot change later verdicts on the same frame.
- Preserve modal prefix scope and nested implications when translating controlled English.  Specify
  modal operator precedence and associativity in the grammar.
- Locate malformed modal formulas and counterfactual fields in the declaring file.  List the
  accepted modal systems, valuations, and selection policy in the grammar.
- Locate modal frame errors at the relevant option, world field, or accessibility row.  Report
  unknown destinations before checking symmetry and transitivity.
- Locate invalid context parents, inheritance cycles, malformed assumptions, and mistyped goals at
  the offending declaration.  Clarify which context fields are required.
- Check for conflicting intersections and disjointness only when both predicates are declared under
  `spatial` in the same namespace.  Ordinary relations keep their declared behavior.
- Reject nested dates under `undated` instead of silently discarding them.  Clarify timeline
  references and interval field order in the temporal grammar.
- Report `INCONCLUSIVE` with the solver reason for undecided context and interval goals.  Reserve
  `UNKNOWN` for claims where both alternatives are possible.
- Report first-order errors for invalid quantifiers, predicate calls, and comparisons when the
  mathematical parser also rejects the statement.
- Keep the same propositional counterexample when switching `model explain` to formal output.
- Keep truth-table labels independent of import order when several aliases refer to the same
  proposition.  Reject noninteger row and term limits in Python, including booleans and NaN.
- Read shared module dependencies once per load.  Locate cycles, excessive import depth, and
  incompatible language versions at the import declaration that triggered the error.
- Clarify support for explicit negation in Horn certificates, interactive proofs, and learning.
  Distinguish standalone proof replay from source and module lock verification.
- Reject proposition declarations in strict RDF export, graph generation, and comparison.  Report
  omitted proposition names when exporting or viewing a partial graph with `--project`.
- Show declared propositions and the contents of local proof assumptions in the graph explorer.
  Refresh source line references in the three offline examples.
- Render named queries with their projections and conditions in `model docs`.  Include evaluation
  names and preserve qualified labels for tentative memberships.
- Allow graph queries to use predicates named `and` and `limit` without misreading them as joins or
  row limits during planning or execution.
- Keep proof explanations and retraction previews from attributing an unrelated rule named
  `assumption_N` to an approved fact with the same number.
- Match named discovery conjectures to generated goals across bound variable renames.  Count each
  goal once, retain its observations, and report duplicate claims at the repeated statement.
- Preserve XOR and Boolean constants when verifying and exporting first-order analogies.  Reject
  noninteger suggestion limits and document typed attribute mappings and candidate selection.
- Locate spatial declaration errors on the affected domain row and identify unknown or repeated
  relations by name, including automatically declared inverses.
- Merge contiguous periods in temporal English regardless of sentence order.  Locate invalid dates,
  ordering statements, and temporal goals at their source declarations.
- Point modal diagnostics to invalid knowledge cells and belief rows.  When a frame lacks `worlds`,
  identify the first modal section that requires it.
- Validate modal formulas even at worlds without successors.  Preserve solver uncertainty when
  checking scenario compatibility and include timeout reasons with available countermodels.
- Locate causal graph errors at the affected declarations and document mixed observations and
  interventions in the CLI help.
- Report invalid fuzzy and probability proofs at the original proof bullet and invalid probability
  calculations at the named evaluation.
- Respect parentheses in joint entropy and mutual information requests.  The CLI also preserves a
  quoted conjunction supplied as one event.
- Reject malformed probability conditions when planning database queries.  Reject zero-probability
  evidence during execution even when there are no candidate events.
- Allow database queries, plans, and fact explanations to use a relation named `at` without treating
  its object as a date.
- Accept `-` for standard input in `model infer` and `model search`.  Use a file path for ontologies
  with imports.
- Make REPL help examples replayable from the repository root and add `:help propositions` for
  Boolean proof outcomes.
- Preserve open document URIs in language server navigation and rename edits when filesystem paths
  resolve through symbolic links.
- Keep disproved goals, diagnostics, and proof links on the correct editor lines.  Complete domain
  section names and `\xor`, highlight propositional syntax, and offer all bundled ontologies in the
  VS Code import snippet.
- Include qualified proposition names in `model docs` and use Title Case for generated headings.
- Reject empty or malformed `model install --sha256` values.  Accept either hexadecimal case and
  install the exact archive bytes checked against the supplied digest.
- Align the SDK v1 JSON Schema with single-line expressions, world identifiers, one-based
  diagnostics, and the engines reported by selection and numeric evaluation.
- Clarify `model explain --help` so users can distinguish Horn and propositional options and
  interpret the exit code when an argument has a counterexample.
- Move `integers`, `symbolic`, `induction`, `probability`, and `information` into
  `modellang_core.math` and `revision` into `modellang_core.logic`.  Update direct imports of these
  modules.  Discovery and induction now share `modellang_core.math.sequences`.

## [0.1.4] - 2026-12-26

[MODEL v0.1.4] — Consistent runtime versions, automated release preparation, and checks for drift
across documentation and packages.

- Check release indexes during Markdown pre-commit validation.  Report both line numbers for
  duplicate version entries and derive release records from Markdown headings, links, and rows.
- Detect version drift across release records, manifests, runtime clients, and built artifacts.
  Build development distributions in a temporary copy of the verified source.
- Derive release summaries and links from dated notes and keep measured evidence with each note.
- Preview and apply release versions across Python, uv, Node.js, and VS Code with one command.
  Preparation rejects dependency changes and leaves synchronized files untouched.
- Report the running version consistently in CLI help, `model --version`, and language server
  initialization.  Source and editable runs follow the local project version even when an older
  distribution is installed.  Development builds no longer rewrite Python source files.
- Keep general guides independent of patch versions.  Put exact pins, artifact names, and rollback
  instructions in dated release notes.

## [0.1.3] - 2026-12-26

[MODEL v0.1.3] — Domain subpackages, mirrored test suites, updated documentation, and installed
distribution checks.

- Move astronomy, biology, chemistry, geology, meteorology, and physics to `modellang_core.science`.
  Update direct imports such as `from modellang_core.science.physics import Quantity`.
- Move algebra and category theory to `modellang_core.math`.  Import `Expression` from
  `modellang_core.math.expressions` instead of `modellang_core.mathematics`.
- Move computer science to `modellang_core.tech.computer_science`.  Update Python imports to
  `from modellang_core.tech.computer_science import search`.  The root API, SDK v1, CLI commands,
  and ontology imports are unchanged.
- Map domain dependencies and mirror the package layout in unit and dedicated integration suites.
  Check nested imports, initializers, and dependency boundaries in the architecture tests.
- Update architecture diagrams, API references, test commands, and module descriptions.  Standardize
  Oxford commas in documentation, docstrings, and comments.
- Verify nested modules, typing markers, and package data in both Python distributions.  Run domain
  examples and replay saved certificates with each installed distribution outside the checkout.

## [0.1.2] - 2026-12-25

[MODEL v0.1.2] corrects input handling, calculations, and diagnostics.  Existing ontologies, proof
certificates, and SDK v1 clients require no migration.

- Separate parsing from import resolution and engine selection from inference.  Share request
  validation across clients and reuse the validated program within each request.
- Check import boundaries, compare bounded reasoning with independent results, and replay saved
  certificates with the standalone kernel.  Add installed-wheel timing and memory benchmarks.
- Report nonliteral RDF labels as import errors and preserve Unicode separators inside quoted TOON
  cells.
- Count a generated formula that matches a named conjecture only once at the 500-goal discovery
  limit.
- Keep Markdown code samples out of document claims and prevent indented headings from turning later
  statements into conjectures.
- Report the line of an indented Lean declaration that would otherwise be discarded with a proof.
  Accept continued proofs when a tab separates the theorem or lemma keyword from its name.
- Reject trailing line breaks in adapter proposals and saved review sentences.
- Show each proof step once in the graph explorer when the same goal is requested more than once.
- Reject truncated language server messages and keep the editor session open after a JSON `null`
  request.  Reject missing and boolean proof choices before applying an editor action.
- Keep package conflict reports specific to the current project when reusing a resolver.  Report a
  missing parent directory for relative dependencies in detached snapshots.
- Accept tabs as well as spaces between REPL commands and their arguments, including file paths and
  clarification choices.
- Keep probability calculations independent after symbolic proofs.  The `--digits` option now adds a
  decimal approximation without duplicating evidence in the calculation trace.
- Check discovery limits and probability variable names consistently during planning and execution.
  Report missing revision zero and reject revision numbers beyond SQLite's integer range.
- Validate proposals against the original sentences even when a Python provider edits its input.
  Reuse one vocabulary snapshot for both sides of a translation or comparison.
- Correct `model decode --help` and list all supported commands in the option errors for `--lang`,
  `--vocab`, and `--format`.

## [0.1.1] - 2026-12-25

[MODEL v0.1.1] updates the test and release tooling.  The CLI, SDK v1, ontology format, and proof
semantics remain compatible with v0.1.0.

- Run unit, integration, and repository tests with pytest 9.2 or later in the 9.x series.  Use
  shared fixtures and parameterized cases to report failures independently.
- Expand regression coverage for proof outcomes, diagnostic locations, document provenance,
  numerical calculations, and rejected interactive edits.
- Keep pytest in the development environment.  Run clean installation checks separately with
  `make test-e2e`, including the typed SDK client against both Python archives.
- Check the new test layout in the source archive and exercise the dependency matrix in CI without
  replacing the runtime versions under test.
- Include only the three required Makefile fragments in the source archive so local drafts stay out
  of the distribution.

## [0.1.0] - 2026-12-23

[MODEL v0.1.0] introduces the typed `modellang_core` package and expands cross-platform
installation and delivery checks.  All `.model` files use `version: 1`.  Basic blocks and tables
use `declarations: implicit`.  The SI ontology uses `Meter` for the meter (symbol `m`).
Readers accept earlier version headers.  The CLI commands and SDK v1 protocol remain unchanged.

### Python Package and SDK

- Write construction sessions and proof certificates with LF line endings on every platform.
- Rename the Python distribution to `modellang-core` and the import to `modellang_core`.  Keep the
  commands `model` and `model-lsp`.
- Ship inline Python typing information and structured SDK result types.  Document exported
  functions and constructors with NumPy-style parameter and return contracts.
- Verify SDK clients against installed Python archives and check source conventions, repository
  policies, and coverage through shared Make targets.

### Repository Guardrails

- Add opt-in GitHub settings and Git history audits.  Check pull request workflow permissions.
- Direct sensitive reports to the security policy and exclude local credentials from Git.
- Accept an unnumbered roadmap target when it includes a focus and an acceptance example.
- Add locked Popo checks, local Make targets, optional Git hooks, and a documentation index.
- Align Python formatting and lint rules with Popo and type-check release tooling.
- Check Markdown headings, GitHub release categories, and issue form labels for Title Case with
  Popo.
- Check each contents entry against its target heading in `make docs`, including capitalization.
- Check GitFlow triggers, installation matrices, and delivery permissions directly in workflow YAML.
- Run repository guardrails and type checks on both Python 3.13 and 3.14 in PR Gates.
- Check dependency compatibility after installing the locked quality tools in `make setup`.
- Add pytest and pytest-cov to the quality group for migration testing.  Make and CI continue to run
  unittest, and the installed SDK client still runs separately.

### Dependencies and Installation

- Add an interactive quickstart and a first ontology tutorial that work outside a checkout.
- Give PyPI and TestPyPI a standalone quickstart with absolute links to MODEL documentation.
- Preserve Windows drive paths and spaces when Make invokes the uv executable.
- Raise the minimum Python version to 3.13 and use the standard library's `tomllib`.  Python 3.10
  through 3.12 are no longer supported.  Test Python 3.13 and 3.14 across all three CI platforms.
- Include the [tests overview] in the source archive alongside the test suites.
- Test the newest and lowest direct runtime dependencies separately from the locked CI matrix.
  Lower-bound tests use the locked Z3 version and require RDFLib 7.1.4 or later on Python 3.14.
- Validate wheel and source metadata with Twine before each CI and manual installation test.
- Verify the embedded name and version in both Python archives before installing either package.
- Test clean wheel and source installations on Linux with each supported Python version and on macOS
  and Windows with the default version.

### Release Artifacts and Publication

- Attach the VS Code extension and Node.js SDK to stable GitHub releases with SHA-256 checksums.
- Test the packaged Node.js client against the installed Python wheel before publication.
- Verify MIT metadata and license contents in both Python archives and check the VSIX notices.
- Install the verified wheel from PyPI or TestPyPI and check the CLI, SDK import, and self-test.
- License MODEL under the [MIT License].
- Add GitFlow pull request checks, isolated installation tests, dependency auditing, SBOMs, and
  environment-scoped Trusted Publishing.
- Check the release runtime before generating its SBOM and include checksums for all release files.
- Run the full quality checks before delivery and use a separate GitHub release environment.  Keep
  historical releases from replacing the latest release.
- Skip duplicate automatic GitHub releases and recheck the annotated tag before GitHub release
  creation and each PyPI upload attempt.
- Reuse the validated artifact name and package version when retrying delivery jobs.
- Reject missing, extra, or incorrectly named distributions before GitHub, TestPyPI, and PyPI
  uploads.
- Verify the complete checksum manifest before publication and when checking published files.
- Require an explicit tag for manual delivery and reserve automatic tag selection for pushes.

### TestPyPI Verification

- Preserve the declared package version when adding the development build suffix.
- Verify the downloaded TestPyPI wheel against the build and run the installed CLI self-test.
- Isolate TestPyPI download attempts, limit their duration, and reject unexpected wheels.
- Test version and help commands through both `model` and `python -m modellang_core` before
  publication and after downloading the TestPyPI wheel.
- Report the development version and overall TestPyPI verification result even when installation is
  skipped.

## [0.0.0] - 2026-12-21

[MODEL v0.0.0] is the initial release.  See the [roadmap] for a guide to the available features.

### Language and Reasoning

- Read indented ontology blocks, tables, and period-terminated statements.
- Query relationships, search for proofs, and construct and replay proof certificates.
- Support fuzzy comparisons in proofs and probability expressions spanning multiple lines.

### Developer Tools

- Provide the `model` CLI, interactive REPL, and `model-lsp` language server.
- Expose SDK v1 through Python and Node.js clients with shared conformance cases.
- Include the VS Code extension, standard library, examples, and installation self-test.

[MIT License]: LICENSE
[roadmap]: ROADMAP.md
[release notes archive]: docs/releases/README.md
[reading guide]: docs/releases/README.md#reading-the-records
[MODEL v0.0.0]: docs/releases/v0.0.0.md
[MODEL v0.1.0]: docs/releases/v0.1.0.md
[MODEL v0.1.1]: docs/releases/v0.1.1.md
[MODEL v0.1.2]: docs/releases/v0.1.2.md
[MODEL v0.1.3]: docs/releases/v0.1.3.md
[MODEL v0.1.4]: docs/releases/v0.1.4.md
[MODEL v0.2.0]: docs/releases/v0.2.0.md
[MODEL v0.2.1]: docs/releases/v0.2.1.md
[MODEL v0.2.2]: docs/releases/v0.2.2.md
[MODEL v0.2.3]: docs/releases/v0.2.3.md
[MODEL v0.3.0]: docs/releases/v0.3.0.md
[MODEL v0.3.1]: docs/releases/v0.3.1.md
[MODEL v0.4.0]: docs/releases/v0.4.0.md
[MODEL v0.4.1]: docs/releases/v0.4.1.md
[MODEL v0.4.2]: docs/releases/v0.4.2.md
[MODEL v0.5.0]: docs/releases/v0.5.0.md
[MODEL v0.5.1]: docs/releases/v0.5.1.md
[MODEL v0.5.2]: docs/releases/v0.5.2.md
[MODEL v0.6.0]: docs/releases/v0.6.0.md
[MODEL v0.6.1]: docs/releases/v0.6.1.md
[MODEL v0.6.2]: docs/releases/v0.6.2.md
[MODEL v0.7.0]: docs/releases/v0.7.0.md
[MODEL v0.7.1]: docs/releases/v0.7.1.md
[MODEL v0.7.2]: docs/releases/v0.7.2.md
[MODEL v0.7.3]: docs/releases/v0.7.3.md
[MODEL v0.7.4]: docs/releases/v0.7.4.md
[MODEL v0.8.0]: docs/releases/v0.8.0.md
[MODEL v0.9.0]: docs/releases/v0.9.0.md
[tests overview]: tests/README.md
