<!--
README.md
model/docs/runtime

Copyright © 2027 Dagitali LLC.  All rights reserved.

Program execution and terminal results.

Maintainer Notes
- Keep the examples aligned with the runtime integration suite.
-->

# Program Execution

Run these commands from the repository root.

```sh
uv run model check examples/negation.model
uv run model prove examples/negation.model
uv run model run examples/negation.model
```

`check` prints a summary and `VALID` when validation succeeds.  A valid program can still have
unproved claims.  `prove` checks the obligations and skips `select` queries.  `run` also prints the
`noncircles` query with one row, `Tile`.

| Exit Status | Meaning for These Commands |
| --- | --- |
| 0 | Validation and all requested checks succeeded. |
| 1 | At least one obligation was not proved.  Later commands still run. |
| 2 | The request failed, for example because the source was invalid or `prove` found no obligations in the entry file. |

For example, `model run examples/legacy/unknown.model` prints two `UNKNOWN` results and exits with
status 1.  Neither result proves the opposite claim.

In Python, call `modellang_core.run(source, path)` with the source text and its path so relative
imports resolve.  The function prints results and returns `True` for success or `False` if an
obligation was not proved.  Pass `check_only=True` for validation or `prove_only=True` for proofs.
Invalid input can raise `ValueError`.

The editor reuses the prepared program for proof diagnostics.  Temporary questions in the shell and
SDK use a separate source string so the original premises remain unchanged.
