<!--
CONFIGURATION.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Configuration sources and commands for verifying effective settings.

Maintainer Notes
- Keep the policy names aligned with the Popo tables in pyproject.toml.
- Keep development and ontology lockfiles distinct.
-->

# Configuration Reference

- [Configuration Sources](#configuration-sources)
- [Dependency Settings](#dependency-settings)
- [Check Selection](#check-selection)
- [Guardrail Parity](#guardrail-parity)

## Configuration Sources

| Decision | Source | Verification |
| --- | --- | --- |
| Supported Python versions and distribution dependencies | [pyproject.toml] | `make guardrails` |
| Default development interpreter | [.python-version] | `uv run python --version` |
| Resolved development environment | [uv.lock] and the quality group | `make setup` |
| Ontology package and dependency requirements | [model.toml] | `model tree projects/lesson` |
| Resolved ontology dependencies | [model.lock] | `model sync projects/lesson --frozen --offline` |
| VS Code command path | `model.serverPath` in the [extension settings] | Check the editor output and `model --version` |
| Source policies and quality gates | [Makefile] and [guardrails] | `make check` |

## Dependency Settings

The ontology's version header selects its language dialect.  The project manifest describes an
ontology package release.  The Python distribution has its own implementation version.  Changing the
Python environment leaves the ontology's language header in place.

Use [the package guide] for dependency constraints and lock updates.  Run `make setup` again after a
runtime-only sync to restore developer tools.

## Check Selection

The `tool.popo.profiles.guardrails` table in [pyproject.toml] selects the checks for
`make guardrails`.  Use these settings to trace a finding to its source.

| Table under `tool.popo` | What it controls |
| --- | --- |
| `docs-style` | Title Case, preserved names and reference footers |
| `files` | Required repository paths |
| `python-policy` | Supported Python versions and tool targets |
| `python-source` | Modules checked for annotations and documentation conventions |
| `safety` | Workflow files and the npm manifest and lockfile pair |

## Guardrail Parity

The local hook and CI both invoke the [Makefile] target.  When changing the profile, check the
[guardrails] for the corresponding workflow and hook references.  Run `make docs` separately to
check Markdown headers, contents labels and GitHub-generated headings.

[.python-version]: ../.python-version
[Makefile]: ../Makefile
[the package guide]: ../PACKAGES.md
[extension settings]: ../editors/vscode/package.json
[model.lock]: ../projects/lesson/model.lock
[model.toml]: ../projects/lesson/model.toml
[pyproject.toml]: ../pyproject.toml
[uv.lock]: ../uv.lock
[guardrails]: guardrails.md
