<!--
change-impact-map.md
model/docs/architecture

Copyright © 2026 Dagitali LLC.  All rights reserved.

Source, validation, and documentation ownership for scoped repository changes.

Maintainer Notes
- Review all affected interfaces when a change spans several components.
- Verify focused checks against the available Make targets.
- Keep source paths and commands synchronized with the checkout.
-->

# Change-Impact Map

Start with the row for the changed component and follow any other rows affected by the change.
Paths are relative to the repository root.  Activate the [quality environment] before running
commands.  Use the focused checks to investigate failures and run `make check` for the shared
baseline.  The [Python testing guide] covers test scope and deterministic fixtures.

- [Core Dependencies](#core-dependencies)
- [Changed Surfaces](#changed-surfaces)
- [Review Lenses](#review-lenses)
- [Boundary Rules](#boundary-rules)

## Core Dependencies

Use these paths to decide which contracts to test before moving code in `modellang_core`.

| Entry point | Calls and responsibilities | Regression tests under `tests/` |
| --- | --- | --- |
| `language.syntax.parse` | Read the header with `language.source` and dispatch to native, legacy, or linked parsing. `language.module_syntax.split` compiles a single source without following imports. | `unit/language/test_u_source.py`, `unit/language/test_u_syntax.py`, `unit/language/test_u_module_syntax.py`, `integration/language/test_i_syntax.py` |
| `language.resolution.link` | `language.loading.load` resolves dependencies before `language.declarations.bind` validates local declarations and `ontology.labels.read_labels` checks localized names. | `unit/language/test_u_loading.py`, `unit/language/test_u_declarations.py`, `unit/language/test_u_signatures.py`, `unit/language/test_u_domains.py`, `unit/ontology/test_u_labels.py`, `unit/language/test_u_resolution.py`, `integration/language/test_i_resolution.py` |
| `Repl.feed` | Replay help examples, preserve pending proposals across help, and check that `:infer` clears stale answers even after errors. | `unit/interactive/test_u_repl_help.py`, `integration/interactive/test_i_repl_help.py`, `integration/interactive/test_i_discourse.py`, `integration/interactive/test_i_repl.py`, `integration/natural_language/test_i_conversation.py`, `integration/reasoning/test_i_answers.py`, `unit/runtime`, `integration/runtime`, `unit/reasoning/test_u_binding.py`, `unit/language/test_u_composition.py`, `integration/logic/test_i_learning.py`, `integration/reasoning/test_i_execution.py` |
| `runtime.execution.run` | The CLI and editor share `runtime.reporting.report`. SDK and REPL ground queries use `reasoning.binding.bind`. Each request gets its own validated state. | `unit/runtime`, `integration/runtime`, `unit/reasoning/test_u_binding.py`, `unit/language/test_u_composition.py`, `integration/editor`, `integration/interactive/test_i_repl.py` |
| `sdk.requests.resolve_input` | Read a file or accept source text. Preserve SDK errors and translate model failures with `reasoning.validation.model_errors`. | `unit/sdk/test_u_requests.py`, `unit/reasoning/test_u_validation.py`, `integration/sdk/test_i_sdk.py` |
| `language.validation.prepare` | Parse the program, derive facts with `logic.horn.close`, verify the derivation, and validate the linked constraints. Programs with formulas also go through `Prover.consistent`. | `unit/language/test_u_constraints.py`, `unit/language/test_u_validation.py`, `unit/logic/proofs/test_u_prover.py`, `integration/test_i_release.py` |
| `discover` and `Database.load` | Share `discovery.analysis.discover`. Keep observed confidence separate from proof status and store the checked rows with the revision. | `integration/discovery/`, `integration/storage/test_i_limits.py` |
| `language.diagnostics.error` | Preserve the original file, line, Unicode column, and SDK error fields across imports. | `unit/language/test_u_diagnostics.py`, `unit/sdk/test_u_requests.py`, `unit/reasoning/test_u_validation.py`, `integration/sdk/test_i_sdk.py`, `integration/editor/test_i_workspace.py` |
| `language.repairs.report` and `revised` | Compare JSON and TOON ranges with editor actions. Reject stale revisions, require a choice for ambiguous names, and preserve resolved meaning during normalization. | `unit/language/test_u_repairs.py`, `unit/cli/test_u_repairs.py`, `integration/language/test_i_repairs.py`, `integration/cli/test_i_repairs.py`, `integration/editor/test_i_server.py` |
| `language.provenance.manifest` and `sources` | Compare certificate source hashes and aliases with the corresponding stored module text and imports. | `unit/language/test_u_provenance.py`, `integration/verification/test_i_certificates.py`, `integration/storage/test_i_database.py` |
| `verification.certificates.pack` | Call `kernel.replay` on the assembled certificate. Keep the standalone kernel independent of the parser and solver. | `integration/verification/`, `unit/verification/`, `unit/cli/test_u_verification.py`, `unit/test_u_kernel.py` |
| `ProofSession` | Compare file and buffer locks, replay saved steps, and verify that `quit` ends only the current proof session. | `unit/interactive/test_u_construct.py`, `integration/interactive/test_i_construct.py`, `integration/interactive/test_i_repl.py`, `integration/editor/test_i_workbench.py` |
| `reasoning.execution.execute` | `reasoning.routing.Request.route` selects engines. After execution, `reasoning.evidence` prepares the SDK result and terminal report. | `unit/reasoning/test_u_evidence.py`, `unit/reasoning/test_u_execution.py`, `unit/reasoning/test_u_routing.py`, `integration/reasoning/test_i_evidence.py`, `integration/reasoning/test_i_routing.py`, `integration/reasoning/test_i_execution.py`, `integration/test_i_invariants.py` |
| `sdk.protocol.dispatch` | Forward SDK requests to `v1`. The check operation uses `language.validation.checked`, ask and select use `reasoning.execution._logic`, and infer sends a request to `reasoning.execution.execute`. | `integration/sdk/test_i_protocol.py`, `meta/repository/test_m_public_api.py` |

Keep `language.native` independent of the parser dispatcher and linker.  Retain source line numbers
when separating sections so that CLI diagnostics and SDK error fields still identify the original
input.  Run these checks from the repository root to verify the reported source of a malformed
import and the exit status of an undecided proof.

```sh
python -m pytest tests/integration/language/test_i_resolution.py::TestImportDiagnostics::test_import_diagnostic
python -m pytest tests/integration/test_i_release.py::TestRelease::test_unknown
```

## Changed Surfaces

| Changed surface | Evidence to inspect | Focused validation | Documentation to review |
| --- | --- | --- | --- |
| Diagnostic repairs and editor quick fixes | `language/repairs.py`, `cli/repairs.py`, `cli/main.py`, `cli/agents.py`, `editor/document.py`, and `editor/server.py` | `python -m pytest tests/unit/cli/test_u_repairs.py tests/unit/language/test_u_repairs.py tests/integration/cli/test_i_repairs.py tests/integration/language/test_i_repairs.py tests/integration/editor` | [Diagnostic repairs] and [Editor] |
| Built-in executable language guides and inspection | `cli/agents.py`, `cli/guide.py`, `cli/inspection.py`, `language/introspection.py`, `editor/workspace.py`, and both copies of `model.ebnf` | `model guide --run` and `python -m pytest tests/unit/cli tests/integration/cli tests/unit/language/test_u_introspection.py tests/integration/language/test_i_introspection.py` | [Offline inspection] and [audience benchmark] |
| CLI commands and flags | `cli/` adapters, `cli/registry.py`, `cli/arguments.py`, `cli/reporting.py`, and `interactive/repl.py` | `python -m pytest tests/unit/cli tests/integration/cli tests/integration/test_i_release.py` | [Command reference] and [CLI quickstart] |
| Shell and proof construction | `interactive/`, `cli/repl.py`, `cli/main.py`, and `editor/workbench.py` | `python -m pytest tests/unit/interactive tests/integration/interactive tests/integration/editor/test_i_workbench.py` | Replay help, pronoun clarification, undo, editor proof sessions, and saved certificates |
| Offline graph views | `modellang_core/interactive/explorer.py`, `modellang_core/explorer.html`, and `examples/explorer/` | `python -m pytest tests/unit/interactive/test_u_explorer.py tests/integration/interactive/test_i_explorer.py tests/integration/editor/test_i_workbench.py` and `make check-release` | [Explorer controls and snapshots] |
| Ontology version comparisons | `interactive/comparison.py`, `interactive/explorer.py`, and `examples/explorer/` | `python -m pytest tests/unit/interactive/test_u_comparison.py tests/integration/interactive/test_i_comparison.py` | [Explorer controls and snapshots] |
| Proof explanations, analogy reports, and search evidence | `presentation/`, `interop/lean_proofs.py` | `python -m pytest tests/unit/presentation tests/unit/interop/test_u_lean_proofs.py tests/integration/logic/proofs/test_i_search.py tests/integration/interop/test_i_lean.py` | Compare text, LaTeX, and Lean output |
| Structured results, RDF, TOON, graph comparison, and Lean interchange | `ontology/identity.py`, `interop/`, `examples/interop/`, and `examples/lean/` | `python -m pytest tests/unit/ontology tests/integration/ontology/test_i_identity.py tests/unit/interop tests/integration/interop` | [Graph exchange] and [Lean interchange] |
| Parsing and diagnostics | `modellang_core/language/`, `modellang_core/reasoning/validation.py` | `python -m pytest tests/unit/cli tests/integration/cli tests/integration/test_i_release.py tests/unit/language tests/integration/language` | [Specification] and grammar fixtures |
| Execution and CLI boundaries | `language/`, `reasoning/`, `runtime/`, `presentation/`, `interop/`, `cli/`, `interactive/`, `sdk/`, and `tools/core_boundaries.py` | `python -m pytest tests/meta/repository/test_m_architecture.py` and `make check-release` | Trace cycles and client imports, confirm mirrored suites, and compare installed CLI and SDK results |
| Domain imports and packaged resources | `tests/meta/repository/test_m_architecture.py`, `tests/e2e/test_e_typed_client.py` | `make test-meta` and `make check-release` | [Domain implementations], [Domain imports] |
| Conjectures and discovery commands | `discovery/`, `cli/discovery.py`, `storage/query.py` | `python -m pytest tests/unit/discovery tests/integration/discovery tests/unit/cli/test_u_discovery.py tests/integration/cli/test_i_discovery.py` | [Discovery guide], [Database guide] |
| Certificate assembly and replay | `verification/`, `cli/verification.py`, `kernel.py` | `python -m pytest tests/unit/verification tests/integration/verification tests/unit/cli/test_u_verification.py tests/unit/test_u_kernel.py` | [Certificate verification], [Proofs] |
| Probability and information | `math/distributions.py`, `math/measures.py`, `math/probability.py`, `math/information.py`, `cli/probability.py`, and `cli/information.py` | `python -m pytest tests/unit/math tests/integration/math/test_i_probability.py tests/integration/math/test_i_information.py` | [Domain imports] |
| Mathematical domains | `modellang_core/math/`, `discovery/`, `logic/proofs/prover.py`, `natural_language/passages.py`, and `cli/passages.py` | [Math suites][domain suites] and `make test-integration` for shared scenarios | [Domain imports] |
| Natural sciences | `modellang_core/science/`, matching adapters in `cli/`, `tools/build_si.py`, and `modellang_core/elements.csv` | [Science suites][domain suites] and `python -m pytest tests/unit/science/test_u_si.py tests/integration/science/test_i_si.py` for conversions | [Domain implementations] |
| Computer science | `modellang_core/tech/computer_science.py`, `cli/computer_science.py`, and `interactive.registry.COMMAND_MODULES` | [Tech suites][domain suites] including command dispatch | [Domain imports] |
| Propositional equivalence and argument explanations | `logic/truth_tables.py`, `cli/truth_tables.py`, `logic/arguments.py`, and `cli/verification.py` | `python -m pytest tests/unit/logic tests/integration/logic -k 'truth_tables or arguments'` | Check normal forms, named steps, and counterexamples |
| Predicate signatures, quantifiers, and countermodels | `language/signatures.py`, `logic/formulas.py`, and `logic/proofs/` | `python -m pytest tests/unit/logic tests/integration/logic -k 'formulas or prover or search or solver'` | Check argument locations, unique existence, verdicts, and solver timeouts |
| Class definitions and exclusions | `ontology/concepts.py`, `natural_language/concepts.py`, and `language/` | `python -m pytest tests/unit/ontology tests/integration/ontology tests/unit/natural_language tests/integration/natural_language -k concepts` | Check classification, conflict locations, and controlled-language round trips |
| Ontology dictionaries | `ontology/standard_library.py`, `stdlib/`, `ontology/vocabulary.py`, `ontology/identity.py`, and `editor/workspace.py` | `python -m pytest tests/unit/ontology tests/integration/ontology tests/integration/interactive/test_i_discourse.py tests/integration/editor` | [Dictionary lookup], [Editor], and [Specification] |
| Analogy suggestions, verification, and theorem transfer | `analogy/`, `cli/analogy.py`, and `examples/analogy/` | `python -m pytest tests/unit/analogy tests/integration/analogy tests/unit/cli/test_u_analogy.py` | [Analogy guide] |
| Document extraction, review, and tracing | `documents/`, `cli/documents.py`, and `examples/documents/` | `python -m pytest tests/unit/documents tests/integration/documents tests/unit/cli/test_u_documents.py tests/integration/cli/test_i_documents.py` | [Document guide] |
| Controlled-language translation | `natural_language/`, `ontology/vocabulary.py`, and `vocabulary.model` | `python -m pytest tests/unit/natural_language tests/integration/natural_language` | Check English and Spanish round trips, ambiguous labels, semantic comparisons, and review decisions |
| Modal English and frame inspection | `modellang_core/natural_language/modal.py`, `cli/modal.py`, `interactive/repl.py`, `__init__.py` | `python -m pytest tests/unit/natural_language/test_u_modal.py tests/integration/natural_language/test_i_modal.py tests/integration/test_i_agents.py` | Preserve round trips, unsupported-language diagnostics, and agent queries |
| Dated snapshots, spatial constraints, and proposed assumptions | `logic/temporal.py`, `logic/spatial.py`, `logic/learning.py`, and `logic/revision.py` | `python -m pytest tests/unit/logic tests/integration/logic -k "temporal or spatial or learning or revision"` | Check interval endpoints, spatial contradictions, and unchanged premises before approval |
| Context inheritance, modal frames, fuzzy grades, theory revision, and proof search | `modellang_core/logic/`, `numeric_syntax.py`, `runtime/execution.py`, `cli/search.py` | `python -m pytest tests/unit/logic tests/integration/logic tests/integration/test_i_agents.py tests/integration/math/test_i_probability.py` | Preserve exact grades, countermodels, and inconclusive outcomes |
| Proofs and verdicts | `modellang_core/logic/horn.py`, `modellang_core/logic/proofs/`, `modellang_core/kernel.py` | `model prove examples/standard.model` and the standalone kernel command in [design] | [Proofs] and regression cases |
| SQLite snapshots, migrations, and queries | `modellang_core/storage/`, `cli/database.py`, and `discovery/` | `python -m pytest tests/unit/storage tests/integration/storage tests/unit/cli/test_u_database.py tests/unit/discovery tests/integration/discovery` | [Database guide], historical results, and proof steps |
| Import and package resolution | `modellang_core/language/loading.py`, `modellang_core/language/resolution.py`, `modellang_core/distribution/` | `python -m pytest tests/unit/distribution tests/integration/distribution` and `model sync projects/lesson --frozen --offline` | [Packages] and lesson locks |
| Local reasoning services | `cli/sdk.py`, `sdk/service.py`, `sdk/rest.py`, and `sdk/mcp.py` | `python -m pytest tests/unit/sdk tests/integration/sdk` | Verify inline access, limits, cancellation, and SDK parity |
| SDK v1 | `cli/sdk.py`, `modellang_core/v1.py`, `modellang_core/sdk/`, `modellang_core/contracts.py`, `spec/sdk-v1.json` | [SDK interoperability checks] and `python tools/conformance.py` | [SDK] and `spec/sdk-v1-cases.json` |
| Editor and language server | `modellang_core/editor/`, `editors/vscode/client.js` | `python -m pytest tests/integration/editor` and the [client checks] | [Editor] and generated bundle |
| Python exports and type hints | `modellang_core/__init__.py`, `modellang_core/py.typed`, `tests/e2e/test_e_typed_client.py` | `make typecheck test-meta` and `make check-release` | [API guide] and [Python style] |
| Runtime dependencies | `pyproject.toml`, `requirements.txt`, `uv.lock` | `make setup check` after refreshing the lock | [Dependency playbook] and [configuration reference] |
| Packaging and versioning | `tools/release_policy.py`, `tools/verify_distributions.py`, `tools/verify_release.py`, `tools/test_dist.py` | `make check-release` including the isolated typed client | [Release records] and [publishing] |
| Make targets and test selection | `Makefile`, `tests/`, `.github/workflows/` | Run the affected test target and compare with `make test` | [Tests overview] and [testing guide] |
| Guardrail configuration | `pyproject.toml`, `.pre-commit-config.yaml`, `Makefile`, `.github/workflows/ci.yml` | `popo explain --profile guardrails` and `make guardrails` | [Configuration reference] and [guardrails guide] |
| Markdown guides and examples | `tests/meta/repository/test_m_documentation.py`, `pyproject.toml` | `make docs` and the affected example commands | [File policies] and [documentation index] |
| Adding, moving, or removing a root document or indexed guide | `docs/README.md`, inbound links, and `ROOT_DOCUMENTS` or `GUIDES` in `tools/verify_distributions.py` | `make docs` and `make check-release` | [File policies] and [documentation index] |
| GitHub automation | `.github/workflows/`, `.github/actions/`, `tests/meta/repository/test_m_workflows.py` | `make workflows` and `make test-meta` | [Workflow guide] and job permissions |

## Review Lenses

For CLI changes, compare defaults, path resolution, diagnostics, and exit codes for valid and
malformed inputs.  Review the [interface checklist] before changing a public contract.  See
[shared procedures] for the MODEL policies that apply to each review.

For parser changes, compare diagnostic locations as well as accepted syntax.  For reasoning changes,
exercise a proved claim, a counterexample, and a case with insufficient evidence.  Compare SDK
output and CLI verdicts for the same input when a change affects both.

For dependency changes, compare the supported Python versions and runtime requirements with the
[CI dependency matrix].  Keep constraints used only in CI separate from published version ranges.

For delivery changes, check the triggering event, job permissions, pinned actions, required check
names, selected version, and artifact hashes.  Use the [release playbook] to plan validation and the
[hosted settings audit] to verify approvals separately.

## Boundary Rules

Keep domain engines independent of client dispatch.  Discovery must work without storage, and stored
queries must read the revision without invoking discovery.  Keep certificate builders independent of
parsing, proof search, and artifact output.  Add a forbidden import fixture with the expected
dependency path when changing a boundary.

Keep the standalone proof kernel independent of the installed package.  Change editor sources before
rebuilding the bundle.  Preserve existing ontology headers during migration tests.  Follow the
[documentation synchronization guide] when updating public examples and release notes.

[CI dependency matrix]: ../../.github/CI-CD-ALIGNMENT.md#dependency-coverage
[Workflow guide]: ../../CI-CD-WORKFLOWS.md
[documentation synchronization guide]: ../../CONTRIBUTING.md#documentation-synchronization
[testing guide]: ../../CONTRIBUTING.md#testing
[design]: ../../DESIGN.md
[client checks]: ../../DEVELOPMENT.md#language-server-and-client
[Offline inspection]: ../../MANUAL.md#inspect-reasoning-offline
[Diagnostic repairs]: ../../MANUAL.md#review-diagnostic-repairs
[Command reference]: ../../README.md#command-reference
[CLI quickstart]: ../../README.md#quickstart
[SDK]: ../../SDK.md
[SDK interoperability checks]: ../../SDK.md#check-interoperability
[Specification]: ../../spec/SPEC.md
[Tests overview]: ../../tests/README.md
[domain suites]: ../../tests/README.md#domain-suites
[configuration reference]: ../CONFIGURATION.md
[documentation index]: ../README.md
[quality environment]: ../REPOSITORY_TOOLS.md
[Analogy guide]: ../analogy/README.md
[API guide]: ../api/README.md
[Domain imports]: ../api/README.md#domain-imports
[audience benchmark]: ../api/benchmarks.md#audience-benchmark
[Discovery guide]: ../discovery/README.md
[Packages]: ../distribution/README.md
[Document guide]: ../documents/README.md
[Editor]: ../editor/README.md
[shared procedures]: ../engineering.md#shared-procedures
[File policies]: ../file-policies.md
[guardrails guide]: ../guardrails.md
[hosted settings audit]: ../hosted-audit.md
[Explorer controls and snapshots]: ../interactive/explorer.md
[Graph exchange]: ../interop/README.md
[Lean interchange]: ../interop/lean.md
[Proofs]: ../logic/proofs.md
[Dictionary lookup]: ../natural-language/README.md#search-the-standard-library
[Dependency playbook]: ../playbooks/README.md#update-a-runtime-dependency
[publishing]: ../publishing.md
[Python style]: ../python-style.md
[Release records]: ../releases/README.md
[Domain implementations]: ../source-inventory.md#domain-implementations
[Database guide]: ../storage/README.md
[Certificate verification]: ../verification/README.md
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
[Release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[Python testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
