<!--
README.md
model/docs/cli

Copyright © 2026 Dagitali LLC.  All rights reserved.

Command entry points, adapter loading, and terminal behavior.

Maintainer Notes
- Keep the examples aligned with the installed command checks.
-->

# Command Dispatch

The installed `model` command and `python -m modellang_core` both call `modellang_core.cli:main`.
With no arguments, either starts the interactive shell.  Use `model --help` for the command list or
`model db --help` for a specific command.

Run these equivalent requests from the repository root with MODEL installed.

```sh
model infer prove - Q --json < examples/logic/propositions.model
python -m modellang_core infer prove - Q --json < examples/logic/propositions.model
```

Both read the ontology from standard input and return a JSON result with status `PROVED` on standard
output.  For `infer prove`, exit code 0 means proved and 1 means another verdict, including
uncertainty.  An invalid request exits with 2 and writes its diagnostic to standard error.  See
[unified reasoning] for the result fields.

The [dispatcher] checks overview and topic help before parsing file options.  The [registry] loads
handlers on demand.  The adapters for `guide` and `schema`, the discovery commands, `understand`,
and `equivalent` receive the original verb.  Other registered commands receive only the remaining
arguments.  The CLI and shell share the inference parser and reporter in `interactive.inference`.
The CLI reads a file or standard input, while `:infer` uses the shell’s current ontology.

When embedding the CLI in Python, check the return value of `main`.  Help returns 0 and usage errors
return 2.  Both leave the Python process running.

```python
from modellang_core.cli import main

assert main(["--help"]) == 0
assert main(["sdk", "--invalid"]) == 2
```

Run `make check-release` to test both entry points from wheel and source installations outside the
checkout.

[dispatcher]: ../../modellang_core/cli/main.py
[registry]: ../../modellang_core/cli/registry.py
[unified reasoning]: ../reasoning/README.md
