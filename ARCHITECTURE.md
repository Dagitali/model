<!--
ARCHITECTURE.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Component ownership, execution flow, and interface boundaries.

Maintainer Notes
- Trace changes across the CLI, SDK, editor, and standalone proof kernel.
-->

# Architecture

MODEL exposes the same language through a command line, a Python API and an editor service.  The
Python package lives in [modellang_core](modellang_core).  The [specification](spec/SPEC.md) and
[compatibility policy](COMPATIBILITY.md) define observable behavior.

| Boundary | Responsibility | Start reading |
| --- | --- | --- |
| Input | Parse text, track locations and report errors | [syntax](modellang_core/syntax.py), [diagnostics](modellang_core/diagnostics.py) |
| Linking | Resolve names, imports, types and project dependencies | [modules](modellang_core/modules.py), [packages](modellang_core/packages.py) |
| Reasoning | Derive consequences and evaluate obligations | [logic](modellang_core/logic.py), [prover](modellang_core/prover.py), [strategies](modellang_core/strategies.py) |
| Evidence | Encode certificates and independently check supported proofs | [certificates](modellang_core/certificates.py), [kernel](modellang_core/kernel.py) |
| Public interfaces | Dispatch commands and expose versioned results | [CLI](modellang_core/cli.py), [Python v1](modellang_core/v1.py), [Node SDK](sdk/node/README.md) |
| Editing | Track open documents and answer language service requests | [server](modellang_core/server.py), [editor](modellang_core/editor.py), [extension](editors/vscode/README.md) |

For a concrete trace, run `model prove examples/standard.model`.  Follow the command from the CLI to
the imported standard ontologies and compare the five proved claims with
[the release tests](tests/test_release.py).  For changes spanning interfaces, use the
[architecture guide](docs/architecture/README.md).
