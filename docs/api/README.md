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
  - [Domain Imports](#domain-imports)

## SDK Operations

| Operation | Required input beyond source or file | Successful result |
| --- | --- | --- |
| `v1.check` | None | `CheckResult` with validity and fact and rule counts |
| `v1.ask` | One ground atom or propositional formula | `AskResult` with status and explanation |
| `v1.select` | A projection and a `where` clause | `SelectResult` with columns and sorted rows |
| `v1.infer` | `prove`, `select`, or `evaluate` and an expression | `InferResult` with engine evidence and optional values or rows |

Supply exactly one of `source` and `file`.  A file provides a base directory for imports.  Python
calls raise `v1.SDKError` for invalid requests or MODEL diagnostics.  The wire service returns an
error envelope and continues with the next line.  For `ask`, `UNKNOWN` means neither the goal nor
its negation follows.  `INCONCLUSIVE` means the solver could not decide.

## Typed Clients

Follow the [installation guide] and run the example from the root of a checkout or extracted source
distribution.  The wheel does not install the examples directory.  For file-based calls with project
imports, see [dependency settings] for the role of the manifest and lockfile.

The wheel includes `py.typed` and [result definitions].  The following example uses the
[negation fixture].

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

Use `parse` to obtain the program, `close` to derive ground facts, and `verify` to replay the
resulting Horn proof.  `dump_ir` and `serialize` expose logical and source representations.  See
[proofs] for the limits of certificate replay and [compatibility] before changing a public contract.

Before changing an operation, review the [public API guidance] and the [interface checklist].
Compare the Python result with the corresponding [JSON Lines] response and check the installed
client against both Python distribution formats.

### Domain Imports

Code that imports domain implementations directly must use the nested paths.  For example, the
former `mathematics` module is now `math.expressions`.  Use the [move inventory] to translate older
imports and the [domain implementations] to find current modules.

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
[proofs]: ../../PROOFS.md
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
[Python policy]: ../python-style.md
[domain implementations]: ../source-inventory.md#domain-implementations
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
