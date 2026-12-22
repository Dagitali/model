<!--
CONFIGURATION.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Configuration sources and commands for verifying effective settings.

Maintainer Notes
- Keep development and ontology lockfiles distinct.
-->

# Configuration Reference

| Decision | Source | Verification |
| --- | --- | --- |
| Supported Python versions and distribution dependencies | [pyproject.toml](../pyproject.toml) | `make guardrails` |
| Default development interpreter | [.python-version](../.python-version) | `uv run python --version` |
| Resolved development environment | [uv.lock](../uv.lock) and the quality group | `make setup` |
| Ontology package and dependency requirements | [model.toml](../projects/lesson/model.toml) | `model tree projects/lesson` |
| Resolved ontology dependencies | [model.lock](../projects/lesson/model.lock) | `model sync projects/lesson --frozen --offline` |
| VS Code command path | `model.serverPath` in the [extension settings](../editors/vscode/package.json) | Check the editor output and `model --version` |
| Source policies and quality gates | [Makefile](../Makefile) and [guardrails](guardrails.md) | `make check` |

The ontology's version header selects its language dialect.  The project manifest describes an
ontology package release.  The Python distribution has its own implementation version.  Changing the
Python environment leaves the ontology's language header in place.

Use [the package guide](../PACKAGES.md) for dependency constraints and lock updates.  Run
`make setup` again after a runtime-only sync to restore developer tools.
