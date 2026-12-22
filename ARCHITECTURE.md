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
Python package lives in [modellang_core].  The [specification] and [compatibility policy] define
observable behavior.

## Repository Architecture

| Boundary | Responsibility | Start reading |
| --- | --- | --- |
| Input | Parse text, track locations and report errors | [syntax], [diagnostics] |
| Linking | Resolve names, imports, types and project dependencies | [modules], [packages] |
| Reasoning | Derive consequences and evaluate obligations | [logic], [prover], [strategies] |
| Evidence | Encode certificates and independently check supported proofs | [certificates], [kernel] |
| Public interfaces | Dispatch commands and expose versioned results | [CLI], [Python v1], [Node SDK] |
| Editing | Track open documents and answer language service requests | [server], [editor], [extension] |

## Execution Flow

For a concrete trace, run `model prove examples/standard.model`.  Follow the command from the CLI to
the imported standard ontologies and compare the five proved claims with [the release tests].  For
changes spanning interfaces, use the [architecture guide].

## Trust Boundaries

The [standalone kernel][kernel] checks supported proof certificates independently of the installed
package.  See [design decisions] for how MODEL handles uncertainty and [security] for the risks of
processing files and invoking external adapters.

## Change Impact and Sources of Truth

Use the [change-impact map] to select tests for each component.  The [source inventory] links public
contracts to their implementations and verification commands.

[compatibility policy]: COMPATIBILITY.md
[design decisions]: DESIGN.md
[security]: SECURITY.md
[architecture guide]: docs/architecture/README.md
[change-impact map]: docs/architecture/change-impact-map.md
[source inventory]: docs/source-inventory.md
[extension]: editors/vscode/README.md
[modellang_core]: modellang_core
[certificates]: modellang_core/certificates.py
[CLI]: modellang_core/cli.py
[diagnostics]: modellang_core/diagnostics.py
[editor]: modellang_core/editor.py
[kernel]: modellang_core/kernel.py
[logic]: modellang_core/logic.py
[modules]: modellang_core/modules.py
[packages]: modellang_core/packages.py
[prover]: modellang_core/prover.py
[server]: modellang_core/server.py
[strategies]: modellang_core/strategies.py
[syntax]: modellang_core/syntax.py
[Python v1]: modellang_core/v1.py
[Node SDK]: sdk/node/README.md
[specification]: spec/SPEC.md
[the release tests]: tests/test_release.py
