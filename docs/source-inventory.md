<!--
source-inventory.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Maintained sources, public contracts, and local verification evidence.

Maintainer Notes
- Keep source links and test commands aligned with component ownership.
- Distinguish tests against a checkout from tests against installed artifacts.
-->

# Source Inventory

| Source | Maintained contract | Local evidence |
| --- | --- | --- |
| [Package exports] | Python helpers and session types | `make test-meta` |
| [SDK] and [wire protocol] | Four structured operations | `make test-integration` |
| [Language specification] | Syntax, semantics and compatibility | `make conformance` |
| [Proof kernel] | Standalone Horn replay | `python -IS modellang_core/kernel.py examples/proofs/squares.modelproof` |
| [Editor] and [Node client] | Editor integration and SDK transport | [Client checks] |
| [Release verification] | Packaged metadata and contents | `make check-release` |

Use the [change impact map] to select additional tests.

[Client checks]: ../DEVELOPMENT.md
[Editor]: ../editors/vscode/README.md
[Package exports]: ../modellang_core/__init__.py
[Proof kernel]: ../modellang_core/kernel.py
[wire protocol]: ../modellang_core/protocol.py
[SDK]: ../modellang_core/v1.py
[Node client]: ../sdk/node/README.md
[Language specification]: ../spec/SPEC.md
[Release verification]: ../tools/verify_release.py
[change impact map]: architecture/change-impact-map.md
