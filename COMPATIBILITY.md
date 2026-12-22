<!--
COMPATIBILITY.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Compatibility guarantees, migration guidance, and rollback procedures.

Maintainer Notes
- Distinguish ontology dialects from package and SDK versions.
-->

# Compatibility and Migration Policy

- [Adopted Contract for the 1.0 Line](#adopted-contract-for-the-10-line)
- [Version Boundaries](#version-boundaries)
- [Upgrade an Earlier Private Installation](#upgrade-an-earlier-private-installation)
- [Upgrade from 0.50.0](#upgrade-from-0500)
- [Convert an Older File](#convert-an-older-file)

## Adopted Contract for the 1.0 Line

The [language specification] governs syntax and semantics together with the [EBNF].  The
[SDK v1 schema] and [reasoning contract] govern structured requests, evidence and results.  The
[conformance cases] and [SDK cases] exercise the contract.  Preserve prior expected results when
adding cases.  Document a corrected expectation with the defect, rationale and affected dialects.

The CLI remains `model`.  The Python distribution is `modellang-core` with the `modellang_core`
import.  Standard help uses `model --help`, `model COMMAND --help` or `:help` in the REPL.  Running
`model` opens the REPL.  Installation and repository names do not select a file dialect.

## Version Boundaries

| Surface | Candidate | Policy for stable 1.x |
| --- | --- | --- |
| Executable | 1.0.0-rc.1 | Minor releases add features. Patches correct defects. Document any change to proof outcomes. |
| Python distribution | 1.0.0rc1 | Keep the `model` and `model-lsp` entry points. |
| Native files | 0.2 through 0.27 | Preserve the semantics of a declared dialect. Add incompatible syntax under a new opt-in dialect. |
| Legacy files | 0.1 | Preserve the period-terminated reader. Use explicit conversion for rewriting. |
| Python and Node.js SDK | v1 | Preserve documented methods, required fields, verdicts and diagnostic codes. Version incompatible protocol changes separately. |
| VS Code extension | 0.99.1 | Candidate-specific numeric extension version. Install from the bundled VSIX. |

RC1 is for validation.  These 1.x guarantees take effect when stable 1.0.0 ships.  A future removal
from a stable interface requires a documented replacement, a deprecation notice in a prior minor
version and a major release.  Soundness fixes may change previously incorrect results.  Such fixes
require a regression case and release note.  Private helpers, exact diagnostic prose, timing, proof
step ordering and experimental workflows are outside the stable interface.  Use the documented SDK
fields and status codes for automation.

## Upgrade an Earlier Private Installation

MODEL now requires Python 3.13 or later.  If you use Python 3.10 through 3.12, create a fresh
environment with Python 3.13 or 3.14 and reinstall MODEL before running the upgrade checks.
Changing the interpreter does not require changing ontology version headers.

The Python distribution moved from `dagitali-model` to `modellang-core` during the candidate phase.
Change `from model_lang import v1` to `from modellang_core import v1` and update any qualified
imports.  There is no old-name import shim because another distribution uses that namespace.  Use a
fresh virtual environment, or remove the old distribution before installing the new one.  Both
distributions install the same `model` and `model-lsp` executable names.  Run `model self-test`
afterwards.  Existing ontology files, the SDK protocol and the Node.js package name are unchanged.

## Upgrade from 0.50.0

1. Keep your existing environment and a backup of source files, lockfiles, databases and proof
   certificates.  Record important proof outcomes and query rows with your current installation.
2. Install RC1 into a separate environment as shown in the [manual].  Run `model --version` and
   `model self-test`.
3. Keep current headers, import roots and lockfiles.  Run `model check FILE`, `model prove FILE` on
   files with obligations, and `model run FILE` for evaluations and queries.  Compare negative and
   unknown outcomes as carefully as successful ones.
4. Verify saved certificates using `model verify FILE.modelproof`.  Follow the
   [database migration guide] if the database format requires upgrading.  Use a new destination.  To
   roll back, reactivate the old environment and restore the old files.

RC1 requires no bulk source rewrite.  The executable version `1.0.0` is not a valid native file
header.  A probability comparison continued after an equals sign now recognizes a probability call
on the second line.  Check files that previously failed at that location.

## Convert an Older File

From a fresh extraction, write the conversion to a different path.  Shell redirection truncates the
destination before starting the command.

```sh
model prove examples/legacy/geometry.model
model format examples/legacy/geometry.model > geometry-native.model
model check geometry-native.model
model prove geometry-native.model
```

The converted file uses 0.2.  Both versions prove the same two claims.  Formatting can discard
comments or alter layout.  Review the result before adopting it.  When moving to a typed module,
declare classes, instances, signatures and imports explicitly.  See [typed modules].

[database migration guide]: DATABASE.md
[manual]: MANUAL.md
[typed modules]: MODULES.md
[reasoning contract]: REASONING.md
[language specification]: spec/SPEC.md
[conformance cases]: spec/conformance.json
[EBNF]: spec/model.ebnf
[SDK cases]: spec/sdk-v1-cases.json
[SDK v1 schema]: spec/sdk-v1.json
