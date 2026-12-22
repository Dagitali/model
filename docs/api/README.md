<!--
README.md
model/docs/api

Copyright © 2026 Dagitali LLC.  All rights reserved.

Public Python interfaces, SDK operations, and structured results.

Maintainer Notes
- Keep package exports distinct from the versioned wire protocol.
-->

# API Documentation

For structured Python calls, import `v1` from `modellang_core`.  The same operations are available
over [JSON Lines](../../SDK.md) through `model sdk`.  The
[package root](../../modellang_core/__init__.py) also exports compilers, translators, proof sessions
and database helpers.  Its broader set of helpers does not define additional SDK wire methods.

| Operation | Required input beyond source or file | Successful result |
| --- | --- | --- |
| `v1.check` | None | `CheckResult` with validity and fact and rule counts |
| `v1.ask` | One ground goal | `AskResult` with status and explanation |
| `v1.select` | Projection and where clause | `SelectResult` with columns and sorted rows |
| `v1.infer` | Operation and expression | `InferResult` with engine evidence and optional values or rows |

Supply exactly one of `source` and `file`.  A file provides a base directory for imports.  Python
calls raise `v1.SDKError` for invalid requests or MODEL diagnostics.  The wire service returns an
error envelope and continues with the next line.  An UNKNOWN verdict is a successful evaluation of a
claim for which the engine lacks decisive evidence.

- [Typed Clients](#typed-clients)
- [Lower-Level Interfaces](#lower-level-interfaces)

## Typed Clients

The wheel includes `py.typed` and [result definitions](../../modellang_core/contracts.py).  The
following example uses the [negation fixture](../../examples/negation.model).

```python
from modellang_core import v1
from modellang_core.contracts import AskResult

answer: AskResult = v1.ask('Tile is_a Circle', file='examples/negation.model')
assert answer['status'] == 'DISPROVED'
print(answer['explanation'])
```

Type hints describe the Python interface.  Runtime checks still validate external inputs.  Internal
modules are being typed incrementally.  The [consumer test](../../tests/e2e/test_e_typed_client.py)
checks the four operations against installed packages.  See the [Python policy](../python-style.md)
for the strict checking scope.

## Lower-Level Interfaces

Use `parse` to obtain the program, `close` to derive ground facts and `verify` to replay the
resulting Horn proof.  `dump_ir` and `serialize` expose logical and source representations.  See
[proofs](../../PROOFS.md) for the limits of certificate replay and
[compatibility](../../COMPATIBILITY.md) before changing a public contract.
