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

`check` validates the program and stops before running its commands.  `prove` checks the proofs and
skips queries.  `run` also prints the `noncircles` query with one row, `Tile`.  A failed proof sets
the exit status to 1 while later commands still run.  Success returns 0.

In Python, call `modellang_core.run(source, path)` with the source text and its path so relative
imports resolve.  The function prints results and returns a Boolean.  Pass `check_only=True` for
validation or `prove_only=True` for proofs.  Invalid input can raise `ValueError`.

The editor reuses the prepared program for proof diagnostics.  Temporary questions in the shell and
SDK use a separate source string so the original premises remain unchanged.
