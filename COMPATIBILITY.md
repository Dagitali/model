<!--
COMPATIBILITY.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Compatibility guarantees, migration guidance, and upgrade checks.

Maintainer Notes
- Distinguish source headers from package and SDK versions.
-->

# Compatibility and Migration Policy

- [Compatibility Contract](#compatibility-contract)
- [Version Boundaries](#version-boundaries)
- [Migrate Direct Domain Imports](#migrate-direct-domain-imports)
- [Upgrade from 0.0.0](#upgrade-from-000)
- [Check an Upgrade](#check-an-upgrade)
- [Convert Period-Terminated Statements](#convert-period-terminated-statements)

## Compatibility Contract

The [language specification] governs syntax and semantics together with the [EBNF].  The
[SDK v1 schema] and [reasoning contract] govern structured requests, evidence, and results.  The
[conformance cases] and [SDK cases] exercise the contract.  Preserve prior expected results when
adding cases.  Document a corrected expectation with the defect, rationale, and affected constructs.

The CLI remains `model`.  The Python distribution is `modellang-core` with the `modellang_core`
import.  Standard help uses `model --help`, `model COMMAND --help`, or `:help` in the REPL.  Running
`model` opens the REPL.  Installation and repository names do not determine how source files are
parsed.

## Version Boundaries

| Surface | Version Source | Compatibility Policy |
| --- | --- | --- |
| Executable | `model --version` | Minor releases add features. Patches correct defects. Document any change to proof outcomes. |
| Python distribution | `python -m pip show modellang-core` | Keep the `model` and `model-lsp` entry points. |
| MODEL language | `version: 1` in the source header | Preserve source headers, statement syntax, and proof semantics. Convert files only on request. |
| Python and Node.js SDK | v1 | Preserve documented methods, required fields, verdicts, and diagnostic codes. Version incompatible protocol changes separately. |
| VS Code extension | VS Code Extensions view | Install the matching VSIX from CI or a local build. |

MODEL is in active development.  Once an interface is declared stable, removing a feature
requires a documented replacement, a deprecation notice in a prior minor version, and a major
release.  Soundness fixes may change previously incorrect results.  Such fixes require a regression
case and release note.  Private helpers, exact diagnostic prose, timing, proof step ordering, and
experimental workflows are outside the stable interface.  Use the documented SDK fields and status
codes for automation.

## Migrate Direct Domain Imports

If you used the former top-level domain modules, update your direct Python imports.  The old paths
have no aliases.  The [move inventory] covers domain modules and their tests.  The
[v0.2.0 migration table] also covers proof helpers and token patterns.

| Previous import | Replacement |
| --- | --- |
| `from modellang_core.logic import Rule` | `from modellang_core.logic.horn import Rule` |
| `from modellang_core.search import search_proofs` | `from modellang_core import search_proofs` |
| `from modellang_core.prover import check_claim` | `from modellang_core.logic.proofs.solver import check_claim` |
| `from modellang_core.mathematics import Expression` | `from modellang_core.math.expressions import Expression` |
| `from modellang_core.physics import Quantity` | `from modellang_core.science.physics import Quantity` |
| `from modellang_core.computer_science import search` | `from modellang_core.tech.computer_science import search` |

Keep package root imports, SDK v1 calls, and ontology imports such as `std.physics` unchanged.

## Upgrade from 0.0.0

MODEL now requires Python 3.13 or later.  If you use Python 3.10 through 3.12, create a fresh
environment with Python 3.13 or 3.14 and reinstall MODEL before running the upgrade checks.
Changing the interpreter does not require changing ontology version headers.

The Python distribution moved from `dagitali-model` to `modellang-core` in v0.1.0.  Change
`from model_lang import v1` to `from modellang_core import v1` and update any qualified imports.
There is no old-name import shim because another distribution uses that namespace.  Use a fresh
virtual environment, or remove the old distribution before installing the new one.  Both
distributions install the same `model` and `model-lsp` executable names.  Run `model self-test`
afterwards.  Existing ontology files, the SDK protocol, and the Node.js package name are unchanged.

For VS Code, install the matching VSIX and point `model.serverPath` at the new environment's `model`
executable.

## Check an Upgrade

1. Keep your existing environment and a backup of source files, lockfiles, databases, and proof
   certificates.  Record important proof outcomes and query rows with your current installation.
2. Install MODEL into a separate environment as shown in the [manual].  Run `model --version`
   and `model self-test`.
3. Keep current headers, import roots, and lockfiles.  Run `model check FILE`, `model prove FILE` on
   files with obligations, and `model run FILE` for evaluations and queries.  Compare negative and
   unknown outcomes as carefully as successful ones.
4. Replay saved certificates with `model verify FILE.modelproof`.  Use a verifier that recognizes
   the file's `format` field.  Older Horn-only verifiers cannot read `MODEL-Deduction/1`.  Add
   `--against FILE.model` to check the regenerated payload, including the derivation.  See the
   [proof formats] for the limits of each check.
5. When upgrading the database format, follow the [database migration guide] and use a new
   destination.  See the [release archive] for rollback steps specific to the installed version.

New files use `version: 1`.  Add `declarations: implicit` for basic blocks and tables.  Readers
still accept earlier headers and headerless basic files.  Preserve original source when verifying
existing proofs.  When comparing certificates across platforms, expect v0.1.0 and later to write LF
line endings on Windows as well as on macOS and Linux.

Use `si.Meter` for the SI length unit when importing `std.si` as `si`.  Update references to
the previous spelling and regenerate proofs that depend on the changed sources.

## Convert Period-Terminated Statements

From a fresh extraction, write the conversion to a different path.  Shell redirection truncates the
destination before starting the command.

```sh
model prove examples/legacy/geometry.model
model format examples/legacy/geometry.model > geometry-native.model
model check geometry-native.model
model prove geometry-native.model
```

The converted file uses indented blocks.  Both files prove the same two claims.  Formatting can
discard comments or alter layout.  Review the result before adopting it.  When moving to a typed
module, declare classes, instances, signatures, and imports explicitly.  See [typed modules].

[manual]: MANUAL.md
[move inventory]: docs/architecture/domain-subpackages.md#move-inventory
[typed modules]: docs/language/modules.md
[proof formats]: docs/logic/proofs.md#trust-boundary
[reasoning contract]: docs/reasoning/README.md
[release archive]: docs/releases/README.md
[v0.2.0 migration table]: docs/releases/v0.2.0.md#breaking-changes
[database migration guide]: docs/storage/README.md
[language specification]: spec/SPEC.md
[conformance cases]: spec/conformance.json
[EBNF]: spec/model.ebnf
[SDK cases]: spec/sdk-v1-cases.json
[SDK v1 schema]: spec/sdk-v1.json
