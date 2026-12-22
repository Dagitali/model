<!--
DESIGN.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Design decisions behind MODEL language and implementation contracts.

Maintainer Notes
- Record compatibility effects when revising a decision.
-->

# Design

- [Keep Files Readable Across Releases](#keep-files-readable-across-releases)
- [Preserve Uncertainty](#preserve-uncertainty)
- [Keep Verification Independent](#keep-verification-independent)
- [Separate Package and Interface Versions](#separate-package-and-interface-versions)

## Keep Files Readable Across Releases

The implementation version and the language header evolve independently.  An older header selects
its existing dialect.  Preserve that behavior when introducing syntax and explain any required
migration in [compatibility].  Check parsing, serialization and diagnostics together so a round trip
preserves meaning and errors point to the right source.

## Preserve Uncertainty

Failure to derive a claim can mean insufficient evidence.  Keep PROVED, REFUTED and UNKNOWN distinct
through the CLI, editor and SDK.  Test a positive example, an explicit contradiction and an
underdetermined input.  See [semantics] and [proofs].

## Keep Verification Independent

A producer may use a solver or a search strategy.  For supported certificates, the
[standalone kernel] lets a reader inspect evidence separately.  Exercise it with
`python3 -IS modellang_core/kernel.py examples/proofs/squares.modelproof`.

## Separate Package and Interface Versions

The wheel and source archive share the project version.  SDK compatibility is governed by
[the versioned contract].  Check both the repository and installed distributions so a missing
bundled ontology cannot be hidden by the checkout.

[compatibility]: COMPATIBILITY.md
[proofs]: PROOFS.md
[the versioned contract]: SDK.md
[semantics]: SEMANTICS.md
[standalone kernel]: modellang_core/kernel.py
