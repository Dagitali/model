<!--
source-inventory.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Maintained sources, public contracts, and local verification evidence.

Maintainer Notes
- Keep source links and test commands aligned with component ownership.
-->

# Source Inventory

| Source | Maintained contract | Local evidence |
| --- | --- | --- |
| [Package exports](../modellang_core/__init__.py) | Python helpers and session types | `make test-meta` |
| [SDK](../modellang_core/v1.py) and [wire protocol](../modellang_core/protocol.py) | Four structured operations | `make test-integration` |
| [Language specification](../spec/SPEC.md) | Syntax, semantics and compatibility | `make conformance` |
| [Proof kernel](../modellang_core/kernel.py) | Standalone Horn replay | `python -IS modellang_core/kernel.py examples/proofs/squares.modelproof` |
| [Editor](../editors/vscode/README.md) and [Node client](../sdk/node/README.md) | Editor integration and SDK transport | [Client checks](../DEVELOPMENT.md) |
| [Release verification](../tools/verify_release.py) | Packaged metadata and contents | `make check-release` |

Use the [change impact map](architecture/change-impact-map.md) to select additional tests.
