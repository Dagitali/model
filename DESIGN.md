<!--
DESIGN.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Design principles and compatibility constraints for the MODEL language and SDK.

Maintainer Notes
- Link implementation details to the architecture and configuration guides.
- Record compatibility effects when revising a decision.
- Link to detailed guidance rather than maintaining competing copies.
-->

# Design

This guide explains how MODEL preserves the meaning of existing files and the evidence behind proof
results as the language evolves.  [Architecture] describes the components and execution flow.

- [Goals and Non-Goals](#goals-and-non-goals)
- [Public Interface](#public-interface)
- [Configuration Strategy](#configuration-strategy)
- [Keep Files Readable Across Releases](#keep-files-readable-across-releases)
- [Preserve Uncertainty](#preserve-uncertainty)
- [Keep Verification Independent](#keep-verification-independent)
- [Separate Package and Interface Versions](#separate-package-and-interface-versions)
- [Testing and Change Safety](#testing-and-change-safety)
- [Decision Recording and Evolution](#decision-recording-and-evolution)

## Goals and Non-Goals

MODEL lets a reader state assumptions, ask a question, and inspect the evidence for the answer.  A
proof establishes a consequence of those assumptions.  It cannot establish that the assumptions
accurately describe the world.

## Public Interface

The [API guide] distinguishes Python package exports from the four SDK v1 operations.  Compare
result fields, verdicts, and errors across SDK clients.  For the CLI, check option defaults, exit
status, and diagnostic locations.

Stricter validation can reject a previously valid ontology even when the command line stays the
same.  Use the [interface checklist] to review accepted inputs and migration requirements for each
supported language header.

## Configuration Strategy

An ontology header controls parsing.  Its project manifest and lockfile control package resolution.
The Python environment supplies the implementation.  The [configuration reference] identifies the
files and commands for checking each choice independently.

## Keep Files Readable Across Releases

The implementation version and the language header evolve independently.  Keep existing files
readable when introducing syntax.  Preserve their meaning and explain any required migration in
[compatibility].  Check parsing, serialization, and diagnostics together so a round trip preserves
meaning and errors point to the right source.

## Preserve Uncertainty

Preserve the verdict and its reason across clients.  A proved opposite yields `DISPROVED` for a
ground question and `REFUTED` for a named first-order theorem.  A single countermodel can refute a
modal law.  When both a claim and its opposite remain possible, the claim is `UNKNOWN`.  A
first-order entailment timeout yields `INCONCLUSIVE`.  Modal checks and budget-limited proof search
can return `UNKNOWN` with a reason.  Test success, opposition, and uncertainty separately.  See
[semantics] and [proofs].

## Keep Verification Independent

A producer may use a solver or a search strategy.  For supported certificates, the
[standalone kernel] checks each step under the embedded premises.  Exercise both formats from the
repository root.

```sh
python3 -IS modellang_core/kernel.py examples/proofs/squares.modelproof
python3 -IS modellang_core/kernel.py examples/proofs/deductions.modelproof
```

Use `model verify PROOF --against SOURCE` to compare the replayed payload with the proof regenerated
from the intended source and its imports.

## Separate Package and Interface Versions

The wheel and source archive share the project version.  SDK compatibility is governed by
[the versioned contract].  Check both the repository and installed distributions so a missing
bundled ontology cannot be hidden by the checkout.

## Testing and Change Safety

Use the [change-impact map] to select checks across affected interfaces.  For example, a parser
change can alter both the CLI diagnostic and the range highlighted by the editor.  Exercise the same
malformed input through both paths and compare the reported location.  The [Python testing guide]
covers deterministic fixtures.  For toolchain differences, see
[Python and repository tooling lessons].

## Decision Recording and Evolution

Use the [interface checklist] to identify affected callers.  Document a changed guarantee in
[compatibility] and describe its migration path.  Follow the [documentation synchronization guide]
to update affected examples, tests, and release notes.

[Architecture]: ARCHITECTURE.md
[compatibility]: COMPATIBILITY.md
[documentation synchronization guide]: CONTRIBUTING.md#documentation-synchronization
[the versioned contract]: SDK.md
[configuration reference]: docs/CONFIGURATION.md
[API guide]: docs/api/README.md
[change-impact map]: docs/architecture/change-impact-map.md
[proofs]: docs/logic/proofs.md
[semantics]: docs/natural-language/semantics.md
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
[Python and repository tooling lessons]: https://github.com/Dagitali/engineering/blob/main/learnings/python-and-repository-tooling.md
[Python testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
[standalone kernel]: modellang_core/kernel.py
