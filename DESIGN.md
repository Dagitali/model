# MODEL design decisions

- [Keep files readable across releases](#keep-files-readable-across-releases)
- [Preserve uncertainty](#preserve-uncertainty)
- [Keep verification independent](#keep-verification-independent)
- [Separate package and interface versions](#separate-package-and-interface-versions)

## Keep files readable across releases

The implementation version and the language header evolve independently.  An older header selects
its existing dialect.  Preserve that behavior when introducing syntax and explain any required
migration in [compatibility](COMPATIBILITY.md).  Check parsing, serialization and diagnostics
together so a round trip preserves meaning and errors point to the right source.

## Preserve uncertainty

Failure to derive a claim can mean insufficient evidence.  Keep PROVED, REFUTED and UNKNOWN distinct
through the CLI, editor and SDK.  Test a positive example, an explicit contradiction and an
underdetermined input.  See [semantics](SEMANTICS.md) and [proofs](PROOFS.md).

## Keep verification independent

A producer may use a solver or a search strategy.  For supported certificates, the
[standalone kernel](modellang_core/kernel.py) lets a reader inspect evidence separately.  Exercise
it with `python3 -IS modellang_core/kernel.py examples/proofs/squares.modelproof`.

## Separate package and interface versions

The wheel and source archive share the project version.  SDK compatibility is governed by
[the versioned contract](SDK.md).  Check both the repository and installed distributions so a
missing bundled ontology cannot be hidden by the checkout.
