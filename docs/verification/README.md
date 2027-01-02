<!--
README.md
model/docs/verification

Copyright © 2026 Dagitali LLC.  All rights reserved.

Replay proof certificates with and without the original source.

Maintainer Notes
- Keep both certificate formats and the standalone commands in sync with the kernel.
-->

# Certificate Verification

Run these commands from the repository root.  The standalone [kernel] needs only Python and the
certificate.  It checks one Horn claim in the [squares example] and four formula claims in the
[deduction example].

```sh
python -IS modellang_core/kernel.py examples/proofs/squares.modelproof
python -IS modellang_core/kernel.py examples/proofs/deductions.modelproof
```

A successful replay establishes the claims under the premises embedded in the file.  The kernel
checks the payload checksum and each inference.  Recomputing the checksum after changing a step
cannot make an invalid inference valid.

To check that the premises and proof match a specific source, use the installed CLI.

```sh
model verify examples/proofs/squares.modelproof --against examples/proofs/squares.model
model verify examples/proofs/deductions.modelproof --against examples/proofs/deductions.model
```

The CLI validates the source, regenerates the certificate, and compares the complete payload,
including the source manifest digest.  Even a comment change can invalidate this comparison while
the original certificate still replays independently.

To replay a Horn proof without writing a certificate file, pipe the trace directly to the verifier.

```sh
model trace examples/proofs/squares.model | model verify - --against examples/proofs/squares.model --json
```

The JSON report gives `status` as `VERIFIED`, `claims` as 1, and `against_source` as `true`.  For
propositional arguments, `model trace` returns explanation steps and verdicts.  Use
`model prove FILE --certificate` for supported formula deductions.

See [Proofs] for the supported rules and
[Proof construction] for interactive sessions.

[deduction example]: ../../examples/proofs/deductions.model
[squares example]: ../../examples/proofs/squares.model
[kernel]: ../../modellang_core/kernel.py
[Proof construction]: ../interactive/construction.md
[Proofs]: ../logic/proofs.md
