# Repository tools

Install Git, uv and GNU Make.  Building all artifacts also requires Node.js 22+ and npm.  Run
`make setup` from the repository root.  On POSIX shells activate with `. .venv/bin/activate` for
direct CLI commands.  On Windows use `.venv\Scripts\Activate.ps1` in PowerShell after
`uv sync --locked --group quality` and run the underlying commands from the [Makefile](../Makefile).

| Command | Result |
| --- | --- |
| `make check` | Run repository, Python, release, conformance and unit checks |
| `make lint` / `make format` | Check style or rewrite imports and formatting |
| `make types` | Strict mypy checks for the typed release tools |
| `make docs` | Check local Markdown links |
| `make workflows` | Check GitHub Actions with an installed actionlint |
| `make build` | Build Python archives, the Node SDK and VSIX, then verify their contents |
| `make hooks` | Install the optional local pre-commit and pre-push hooks |

Run `python tools/test_dist.py dist` to install both Python artifacts in disposable environments.
Use a fresh output directory for release testing.  The [development guide](../DEVELOPMENT.md) covers
the Node client, VSIX and desktop tests.  The [guardrails guide](guardrails.md) describes
enforcement and how to update the tools.
