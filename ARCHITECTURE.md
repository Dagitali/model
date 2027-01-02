<!--
ARCHITECTURE.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

System context, component ownership, execution flow, and trust boundaries.

Maintainer Notes
- Keep optional tool requirements separate from the Python runtime requirements.
- Trace changes across the CLI, SDK, editor, and standalone proof kernel.
- Link to detailed guidance rather than maintaining competing copies.
-->

# Architecture

This guide maps MODEL's public interfaces to the code that parses ontologies, proves claims, and
checks evidence.  The [design guidance] explains the compatibility constraints on these components.

- [System Context](#system-context)
- [Repository Architecture](#repository-architecture)
- [Execution Flow](#execution-flow)
- [Optional Integrations](#optional-integrations)
- [Automation Architecture](#automation-architecture)
- [Trust Boundaries](#trust-boundaries)
- [Change Impact and Sources of Truth](#change-impact-and-sources-of-truth)

## System Context

MODEL exposes the same language through a command line, a Python API, and an editor service.  The
Python package lives in [modellang_core].  The [specification] and [compatibility policy] define
observable behavior.

```mermaid
flowchart LR
    terminal["model or python -m modellang_core"] --> cli["cli.main"]
    cli -->|infer| registry["cli.registry"] --> adapter["cli.reasoning"]
    cli -->|repl| startup["cli.repl"] --> session["interactive.repl"]
    session -->|domain command| domains["interactive.registry"] --> engine
    session -->|infer| shared["interactive.inference"]
    adapter --> shared --> request["reasoning.routing.Request"]
    request --> execute["reasoning.execution.execute"]
    execute --> evidence["reasoning.evidence.Result"]
    execute --> engine["Native language and reasoning engines"]
    node["Node.js SDK"] -->|model sdk| cli
    registry -->|sdk| terminalSDK["cli.sdk"] -->|JSON Lines| protocol["sdk.protocol"]
    protocol --> api["Python SDK v1"]
    terminalSDK -->|--rest| rest["sdk.rest"] --> service["sdk.service"]
    terminalSDK -->|--mcp| mcp["sdk.mcp"] --> service
    service -->|disposable worker| protocol
    python["Python client"] --> api
    python -->|run| runner["runtime.execution.run"]
    cli -->|run, check, prove| runner
    runner --> validation
    runner --> reporting["runtime.reporting"]
    reporting --> formatting["presentation"]
    api --> inputs["sdk.requests"]
    inputs --> validation
    api -->|infer| request
    api -->|check| validation["language.validation"] --> engine
    extension["VS Code extension"] --> server["editor.server"] --> workspace["editor.workspace"]
    workspace --> doc["editor.document"] --> engine
    server --> workbench["editor.workbench"] --> proof["interactive.construct"]
```

## Repository Architecture

| Boundary | Responsibility | Start reading |
| --- | --- | --- |
| Input | Read source positions and compile native syntax | [token patterns], [source syntax], [syntax], [native compiler], [diagnostics] |
| Program data | Store parsed facts, declarations, and domain outputs | [program records], [domain results], [serialization] |
| Module parsing | Separate native source from extension blocks | [module syntax] |
| Standard dictionaries | Index bundled declarations and source lines without loading premises | [standard library] |
| Declarations | Bind symbols, signatures, and localized labels | [declarations], [signatures], [labels], [vocabulary] |
| Domain declarations | Interpret logical formulas, mathematical expressions, scientific observations, and search runs | [domain registration], [domain implementations] |
| Linking | Resolve names, imports, types, and project dependencies | [module loading], [modules], [packages] |
| Source provenance | Describe linked sources for database snapshots and certificate locks | [provenance] |
| Discovery | Generate candidates, measure support, and check each goal against the original premises | [discovery services] |
| Database storage | Preserve revision history, migrate SQLite snapshots, and query stored evidence | [database services] |
| Interoperability | Map structured results to typed facts, exchange RDF and TOON, compare graphs, and translate Lean declarations | [interoperability services] |
| Document processing | Extract and review statements and trace citations to original passages | [document services] |
| Analogy | Rank mappings, verify obligations, and replay selected claims against the target alone | [analogy services] |
| Package storage | Validate dependency locks and write project-local files | [package storage] |
| Validation | Replay derived facts, enforce schema constraints, and check premise consistency | [constraints], [validation] |
| Engine selection | Validate requests and select compatible engines | [routing] |
| Reasoning | Execute requests and evaluate proof obligations | [reasoning], [logic], [prover], [proof search], [solver helpers], [strategies] |
| Propositional logic | Enumerate assignments, compare formulas, and explain arguments | [truth tables], [arguments] |
| Evidence | Render signed atoms and adapt engine results for the SDK, CLI, and REPL | [atom rendering], [evidence] |
| Proof verification | Encode certificates and independently check supported proofs | [certificates], [kernel] |
| Request handling | Validate client inputs, compose temporary questions, and project rows | [client requests], [composition], [binding] |
| Program execution | Run checked programs and print results | [execution], [reporting] |
| Public interfaces | Dispatch commands and expose versioned results | [CLI], [Python v1], [Node SDK] |
| Controlled language | Load vocabulary, translate statements, and compile passages | [lexicon], [translation], [passages] |
| Interactive tools | Resolve references, explain commands, and construct proofs in the shell and editor | [shell], [shell help], [discourse], [proof sessions], [workbench] |
| Editing | Track open documents and answer language service requests | [server], [editor], [extension] |

## Execution Flow

The commands share parsing and linking.  The selected command determines which result the user
receives.  The inspection file from `compile` is optional when running `prove` or a query.

```mermaid
flowchart TD
    A["MODEL source"] --> Parse["language.syntax.parse"]
    Parse --> B["language.loading and language.resolution"]
    B --> P["distribution.packages for pkg imports"]
    B --> S["ontology.standard_library for std imports"]
    K --> V["ontology.vocabulary and ontology.identity"]
    B --> K["Bind declarations with logic, math, science, and tech as needed"]
    K --> C["Resolve names and check types"]
    C --> D["Linked program"]
    D --> F["Derive facts and validate constraints"]
    F -->|compile| E["Inspection IR and module manifest"]
    F --> G["Check proof obligations"]
    F --> H["Evaluate queries"]
    F -->|discover or import a revision with a discovery plan| Discover["discovery.analysis"]
    Discover --> Support["discovery.observations"]
    Discover -->|check goals| Goals["discovery.verification"]
    F -->|prove with certificate| Certificate["verification.certificates"]
    Certificate --> Replay["kernel.replay"]
    G --> I["Verdicts and evidence"]
    H --> J["Matching bindings"]
```

Run `model prove examples/standard.model` from the repository root.

1. The [CLI] reads the [standard example] and selects proof mode, skipping the two `evaluate`
   outputs.
2. The [parser][syntax] reads the ontology header and calls the [linker][modules] to
   resolve the five standard ontology imports.
3. The [logic] engine derives facts from the rules.  The CLI validates the result and the [prover]
   checks consistency before attempting the theorems.
4. The command reports `PROVED` with supporting evidence for `truth`, `inclusion`, `digits`,
   `values`, and `geometry`, then exits with status `0`.

Compare these results with [the release tests].  For changes spanning interfaces, use the
[architecture guide].

## Optional Integrations

The [Node SDK] calls the local `model sdk` command over JSON Lines.  The [protocol] routes requests
to [Python v1].  The [VS Code extension][extension] uses the language server for diagnostics and
navigation.  Both clients need access to a MODEL executable.  The Node.js client can also launch the
executable inside a local container.

The [bounded reasoning services] accept inline source only.  REST authenticates loopback requests
with a bearer token.  MCP relies on private standard streams.  Both use the same worker limits,
deadlines, and cancellation logic before dispatching to the SDK.

For [Lean interchange], translation runs in Python.  Verification and round trips also need the
`lean` executable on PATH.

## Automation Architecture

The [shared guardrails] run through Make in local hooks and GitHub Actions.  Use the
[configuration reference] to trace a check to its settings and the [adoption playbook] to compare
results when upgrading Popo.

The [workflow map] shows which jobs check source, test installations, and validate release records.
The delivery workflow passes the validated wheel and source archive to the upload jobs.  See the
[release contracts] for how each job verifies the files against the original build.

## Trust Boundaries

The [standalone kernel][kernel] checks supported proof certificates independently of the installed
package.  It checks derivations under embedded premises.  For dictionary-backed proofs, use
`model verify PROOF --against SOURCE` with `MODEL_TRUST_FILE` set to check the locked dictionaries
against the consumer’s [publisher policy].  See the [design guidance] for how MODEL handles
uncertainty and the [security policy] for the risks of processing files and invoking external
adapters.

## Change Impact and Sources of Truth

The [source inventory] links public contracts to their implementations and verification commands.
Use the [change-impact map] to select tests for each component and the [test layout] to locate the
suite and its fixtures.  Follow the [contribution guide] to update the affected documentation.

[workflow map]: CI-CD-WORKFLOWS.md
[compatibility policy]: COMPATIBILITY.md
[contribution guide]: CONTRIBUTING.md#documentation-synchronization
[design guidance]: DESIGN.md
[bounded reasoning services]: SDK.md#bounded-reasoning-services
[security policy]: SECURITY.md
[configuration reference]: docs/CONFIGURATION.md#check-selection
[architecture guide]: docs/architecture/README.md
[change-impact map]: docs/architecture/change-impact-map.md
[publisher policy]: docs/distribution/README.md#verify-dictionary-provenance
[shared guardrails]: docs/guardrails.md
[Lean interchange]: docs/interop/lean.md
[adoption playbook]: docs/playbooks/adopt-popo.md
[release contracts]: docs/release-contracts.md
[source inventory]: docs/source-inventory.md
[domain implementations]: docs/source-inventory.md#domain-implementations
[extension]: editors/vscode/README.md
[standard example]: examples/standard.model
[modellang_core]: modellang_core
[analogy services]: modellang_core/analogy
[CLI]: modellang_core/cli/main.py
[discovery services]: modellang_core/discovery
[packages]: modellang_core/distribution/packages.py
[package storage]: modellang_core/distribution/storage.py
[document services]: modellang_core/documents
[editor]: modellang_core/editor/document.py
[server]: modellang_core/editor/server.py
[workbench]: modellang_core/editor/workbench.py
[proof sessions]: modellang_core/interactive/construct.py
[discourse]: modellang_core/interactive/discourse.py
[shell]: modellang_core/interactive/repl.py
[shell help]: modellang_core/interactive/repl_help.py
[interoperability services]: modellang_core/interop
[kernel]: modellang_core/kernel.py
[composition]: modellang_core/language/composition.py
[constraints]: modellang_core/language/constraints.py
[declarations]: modellang_core/language/declarations.py
[diagnostics]: modellang_core/language/diagnostics.py
[domain registration]: modellang_core/language/domains.py
[module loading]: modellang_core/language/loading.py
[module syntax]: modellang_core/language/module_syntax.py
[native compiler]: modellang_core/language/native.py
[provenance]: modellang_core/language/provenance.py
[program records]: modellang_core/language/records.py
[modules]: modellang_core/language/resolution.py
[domain results]: modellang_core/language/results.py
[serialization]: modellang_core/language/serialization.py
[signatures]: modellang_core/language/signatures.py
[source syntax]: modellang_core/language/source.py
[syntax]: modellang_core/language/syntax.py
[validation]: modellang_core/language/validation.py
[token patterns]: modellang_core/lexical.py
[arguments]: modellang_core/logic/arguments.py
[logic]: modellang_core/logic/horn.py
[prover]: modellang_core/logic/proofs/prover.py
[proof search]: modellang_core/logic/proofs/search.py
[solver helpers]: modellang_core/logic/proofs/solver.py
[strategies]: modellang_core/logic/proofs/strategies.py
[truth tables]: modellang_core/logic/truth_tables.py
[lexicon]: modellang_core/natural_language/lexicon.py
[passages]: modellang_core/natural_language/passages.py
[translation]: modellang_core/natural_language/translation.py
[labels]: modellang_core/ontology/labels.py
[standard library]: modellang_core/ontology/standard_library.py
[vocabulary]: modellang_core/ontology/vocabulary.py
[atom rendering]: modellang_core/presentation/rendering.py
[binding]: modellang_core/reasoning/binding.py
[evidence]: modellang_core/reasoning/evidence.py
[reasoning]: modellang_core/reasoning/execution.py
[routing]: modellang_core/reasoning/routing.py
[execution]: modellang_core/runtime/execution.py
[reporting]: modellang_core/runtime/reporting.py
[protocol]: modellang_core/sdk/protocol.py
[client requests]: modellang_core/sdk/requests.py
[database services]: modellang_core/storage
[Python v1]: modellang_core/v1.py
[certificates]: modellang_core/verification/certificates.py
[Node SDK]: sdk/node/README.md
[specification]: spec/SPEC.md
[test layout]: tests/README.md
[the release tests]: tests/integration/test_i_release.py
