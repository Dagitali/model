<!--
README.md
model/docs/api

Copyright © 2026 Dagitali LLC.  All rights reserved.

Public Python interfaces, SDK operations, and structured results.

Maintainer Notes
- Keep package exports distinct from the versioned wire protocol.
- Review CLI flags, configuration, diagnostics, and exit codes for compatibility.
- Check result fields and error behavior against the installed SDK client tests.
-->

# API Documentation

For structured Python calls, import `v1` from `modellang_core`.  The same operations are available
over [JSON Lines] through `model sdk`.  The [package root] also exports compilers, translators,
proof sessions, and database helpers.  Its broader set of helpers does not define additional SDK
wire methods.

Use the [CLI quickstart] to try a command and the [configuration reference] to check defaults and
paths.  For the request and response format, see the [local protocol].

- [SDK Operations](#sdk-operations)
- [Typed Clients](#typed-clients)
- [Lower-Level Interfaces](#lower-level-interfaces)
  - [Package Exports](#package-exports)
  - [Domain Imports](#domain-imports)

## SDK Operations

| Operation | Required input beyond source or file | Successful result |
| --- | --- | --- |
| `v1.check` | None | `CheckResult` with validity and compiled fact and rule counts |
| `v1.ask` | One ground atom, propositional formula, or closed first-order formula | `AskResult` with status and explanation |
| `v1.select` | A projection and a `where` clause | `SelectResult` with columns and sorted rows |
| `v1.infer` | `prove`, `select`, or `evaluate` and an expression | `InferResult` with engine evidence and optional values or rows |

`v1.check` counts ground facts before inference and includes rules generated from declarations.  For
example, `v1.check(file="examples/interop/geometry.model")` reports one fact and five rules.  The
instance supplies the fact.  Two subclass links, both directions of a class equivalence, and one
inherited property supply the rules.  Checking does not discharge the file’s proof obligations.

Supply exactly one of `source` and `file`.  A file provides a base directory for imports.  Python
calls raise `v1.SDKError` for invalid requests or MODEL diagnostics.  The wire service returns an
error envelope and continues with the next line.  For `ask`, `UNKNOWN` means neither the goal nor
its negation follows.  `INCONCLUSIVE` means the solver could not decide.

## Typed Clients

Follow the [installation guide] and run the example from the root of a checkout or extracted source
distribution.  The wheel does not install the examples directory.  For file-based calls with project
imports, see [dependency settings] for the role of the manifest and lockfile.

The wheel includes `py.typed` and [result definitions].  Import the types from
`modellang_core.contracts`.  This public module re-exports the same objects used by SDK v1.  The
following example uses the [negation fixture].

```python
from modellang_core import v1
from modellang_core.contracts import AskResult

answer: AskResult = v1.ask('Tile is_a Circle', file='examples/negation.model')
assert answer['status'] == 'DISPROVED'
print(answer['explanation'])
```

Type hints describe the Python interface.  Runtime checks still validate external inputs.  Internal
modules are being typed incrementally.  The [consumer test] checks the four operations against
installed packages.  See the [Python policy] for the strict checking scope.

## Lower-Level Interfaces

For a Horn derivation, unpack the program returned by `parse`.  Pass the original facts and rules to
`verify` so it can replay the proof independently of the index built by `close`.

```python
from pathlib import Path
from modellang_core import close, parse, verify

path = Path('examples/negation.model')
name, facts, rules, commands = parse(path.read_text(encoding='utf-8'), path)
proof, index = close(facts, rules)
verify(proof, facts, rules)
```

A successful replay returns `None`.  An invalid step raises `ValueError`.  Replay checks the
supplied steps.  It does not execute the pending commands.  See [proofs] for the limits of
certificate replay and [compatibility] before changing a public contract.

Before changing an operation, review the [public API guidance] and the [interface checklist].
Compare the Python result with the corresponding [JSON Lines] response and check the installed
client against both Python distribution formats.

### Package Exports

Import these names directly from `modellang_core`.  The five names in the first row are also
available from `modellang_core.v1` alongside the four SDK operations, `API_VERSION`, and `SDKError`.
Only the four operations have JSON Lines methods.

| Task | Python names |
| --- | --- |
| Parse, derive, replay, and serialize | `parse`, `close`, `verify`, `dump_ir`, `serialize` |
| Run an ontology or edit it interactively | `run`, `Repl` |
| Construct or search for proofs | `ProofSession`, `search_proofs` |
| Store and query ontologies | `Database` |
| Build graph views, compare ontology versions, and render HTML | `explore`, `explorer_html` |
| Evaluate discovery requests | `discover` |
| Rank, check, and transfer analogies | `suggest_analogies`, `verify_analogy`, `transfer_analogy` |
| Review documents and trace citations | `review_document`, `build_document`, `trace_document` |
| Exchange and verify Lean declarations | `export_lean`, `import_lean`, `verify_lean`, `lean_roundtrip` |
| Translate simple English | `encode`, `decode` |
| Compile and compare passages | `compile_passage`, `decode_passage`, `equivalent` |
| Explain concept hierarchies | `encode_concepts`, `decode_concepts`, `reasons` |
| Translate controlled language | `compile_text`, `render_text`, `translate` |
| Compare statements and review proposals | `normalize`, `compare`, `suggest`, `review` |
| Translate modal expressions | `encode_modal`, `decode_modal` |
| Translate probability expressions | `encode_probability`, `decode_probability` |
| Translate timelines | `compile_time`, `decode_time` |

`run(source, path)` prints program results and returns a Boolean.  Use `check_only=True` to validate
the source or `prove_only=True` to skip selections and require proof obligations.  See
[program execution] for the corresponding CLI exit statuses.

`search_proofs` returns one report per requested goal.  Use a short or qualified theorem or lemma
name, or the full rendered name of a ground request.  The [proof search guide] explains per-goal
budgets, replay, and the difference between REFUTED and UNKNOWN.

### Domain Imports

Code that imports domain implementations directly must use the nested paths.  For example, the
former `mathematics` module is now the `math.expressions` package.  The package exports `Expression`
without loading the evaluator.  Use the [move inventory] to translate older imports and the
[domain implementations] to find current modules.

```python
from modellang_core.logic.horn import Rule
from modellang_core.math.expressions import Expression
from modellang_core.science.physics import Quantity
from modellang_core.tech.computer_science import search
```

These imports are implementation details.  The package exports and SDK v1 operations are unchanged.
Use `computer-science` on the command line and `std.computer_science` in ontology imports.

[compatibility]: ../../COMPATIBILITY.md
[public API guidance]: ../../CONTRIBUTING.md#public-api-and-type-checking
[installation guide]: ../../README.md#installation
[CLI quickstart]: ../../README.md#quickstart
[JSON Lines]: ../../SDK.md
[local protocol]: ../../SDK.md#local-protocol
[negation fixture]: ../../examples/negation.model
[package root]: ../../modellang_core/__init__.py
[result definitions]: ../../modellang_core/contracts.py
[consumer test]: ../../tests/e2e/test_e_typed_client.py
[configuration reference]: ../CONFIGURATION.md
[dependency settings]: ../CONFIGURATION.md#dependency-settings
[move inventory]: ../architecture/domain-subpackages.md#move-inventory
[proofs]: ../logic/proofs.md
[proof search guide]: ../logic/search.md
[Python policy]: ../python-style.md
[program execution]: ../runtime/README.md
[domain implementations]: ../source-inventory.md#domain-implementations
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
