<!--
REPOSITORY_TOOLS.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Repository tooling, prerequisites, and local verification commands.

Maintainer Notes
- Check tool requirements against the Makefile and dependency groups.
-->

# Repository Tools

Install Git, uv and GNU Make.  Building all artifacts also requires Node.js 22+ and npm.  Run
`make setup` from the repository root.  On POSIX shells activate with `. .venv/bin/activate` for
direct CLI commands.  On Windows use `.venv\Scripts\Activate.ps1` in PowerShell after
`uv sync --locked --group quality` and run the underlying commands from the [Makefile](../Makefile).

| Command | Result |
| --- | --- |
| `make check` | Run repository, Python, release, conformance and unit checks |
| `make lint` / `make format` | Check style or rewrite imports and formatting |
| `make help` | List common validation targets |
| `make types` / `make typecheck` | Check selected files or include the SDK consumer as well |
| `make type-audit` | Report outstanding typing problems across the full implementation |
| `make check-python-source` | Verify selected signatures and NumPy docstrings |
| `make check-file-headers` / `make check-required-files` | Validate overviews or mandatory paths |
| `make test-unit` / `make test-integration` | Run focused suites, including selected legacy tests |
| `make test-meta` | Check repository structure, automation and API contracts |
| `make coverage` | Measure the complete suite with [branch coverage](coverage-summaries.md) |
| `make test-e2e` / `make check-release` | Build and test installed clients, optionally with release records |
| `make check-all` | Include workflows and release checks alongside the offline suite |
| `make docs` | Check local Markdown links |
| `make workflows` | Check GitHub Actions with an installed actionlint |
| `make build` | Build Python archives, the Node SDK and VSIX, then verify their contents |
| `make hooks` | Install the optional local pre-commit and pre-push hooks |

Run `python tools/test_dist.py dist` to install both Python artifacts in disposable environments.
Use a fresh output directory for release testing.  The [development guide](../DEVELOPMENT.md) covers
the Node client, VSIX and desktop tests.  The [guardrails guide](guardrails.md) describes
enforcement and how to update the tools.
