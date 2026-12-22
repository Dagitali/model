<!--
ARCHITECTURE.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Component ownership, execution flow, and interface boundaries.

Maintainer Notes
- Trace changes across the CLI, SDK, editor, and standalone proof kernel.
-->

# Architecture

- [System Context](#system-context)
- [Repository Architecture](#repository-architecture)
- [Execution Flow](#execution-flow)
- [Trust Boundaries](#trust-boundaries)
- [Change Impact and Sources of Truth](#change-impact-and-sources-of-truth)

## System Context

MODEL exposes the same language through a command line, a Python API and an editor service.  The
Python package lives in [modellang_core](modellang_core).  The [specification](spec/SPEC.md) and
[compatibility policy](COMPATIBILITY.md) define observable behavior.

## Repository Architecture

| Boundary | Responsibility | Start reading |
| --- | --- | --- |
| Input | Parse text, track locations and report errors | [syntax](modellang_core/syntax.py), [diagnostics](modellang_core/diagnostics.py) |
| Linking | Resolve names, imports, types and project dependencies | [modules](modellang_core/modules.py), [packages](modellang_core/packages.py) |
| Reasoning | Derive consequences and evaluate obligations | [logic](modellang_core/logic.py), [prover](modellang_core/prover.py), [strategies](modellang_core/strategies.py) |
| Evidence | Encode certificates and independently check supported proofs | [certificates](modellang_core/certificates.py), [kernel](modellang_core/kernel.py) |
| Public interfaces | Dispatch commands and expose versioned results | [CLI](modellang_core/cli.py), [Python v1](modellang_core/v1.py), [Node SDK](sdk/node/README.md) |
| Editing | Track open documents and answer language service requests | [server](modellang_core/server.py), [editor](modellang_core/editor.py), [extension](editors/vscode/README.md) |

## Execution Flow

For a concrete trace, run `model prove examples/standard.model`.  Follow the command from the CLI to
the imported standard ontologies and compare the five proved claims with
[the release tests](tests/test_release.py).  For changes spanning interfaces, use the
[architecture guide](docs/architecture/README.md).

## Trust Boundaries

The [standalone kernel](modellang_core/kernel.py) checks supported proof certificates independently
of the installed package.  See [design decisions](DESIGN.md) for how MODEL handles uncertainty and
[security](SECURITY.md) for the risks of processing files and invoking external adapters.

## Change Impact and Sources of Truth

Use the [change-impact map](docs/architecture/change-impact-map.md) to select tests for each
component.  The [source inventory](docs/source-inventory.md) links public contracts to their
implementations and verification commands.
