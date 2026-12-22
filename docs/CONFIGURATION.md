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
- [Python-Policy Settings](#python-policy-settings)
- [Automation Settings](#automation-settings)
- [Hosted Audit Settings](#hosted-audit-settings)
- [File Policy Settings](#file-policy-settings)
- [Repository Safety Settings](#repository-safety-settings)
- [Output and Explanation](#output-and-explanation)
- [Command Boundaries](#command-boundaries)

## Configuration Sources

MODEL keeps Popo settings under `tool.popo` in [pyproject.toml].  If a standalone `popo.toml`
appears at the repository root, Popo reads that policy instead of merging the two sources.  Check
for an unexpected local file if a profile disappears or a setting has no effect.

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

## Python-Policy Settings

The runtime supports Python 3.10 and later.  The [interpreter file][.python-version] selects 3.13
for development.  The quality group runs on 3.13 and 3.14.  Keep Ruff's `py310` and mypy's `3.10`
targets aligned with the runtime minimum when changing the development interpreter.

The `tool.popo.python-source.include` and `tool.mypy.files` lists cover the same modules.  Follow
the [Python guide] when adding a module to strict checks.

## Automation Settings

The [PR workflow] reads `PR_TARGET_RULES` from GitHub.  See [configurable PR routing] for the
accepted fields and the built-in restriction on `main`.

## Hosted Audit Settings

MODEL does not declare a `tool.popo.hosted` table.  The local guardrails profile reads repository
files and cannot confirm which checks GitHub requires or which publishers the registries trust.  Use
the [hosted settings audit] to compare workflow names, environment approvals and publisher
registrations with the live settings.  Record any setting you cannot inspect as unverified.

## File Policy Settings

The `docs-style` table enables Title Case and sorted reference definitions at the end of each
document.  Its `brands` list preserves `rc`, `v1`, `npm` and the generated project name `lesson`.
The `files.required` list names exact repository paths.  See [file policies] for Markdown header
requirements and the exceptions for generated files, fixtures and templates.

## Repository Safety Settings

The `safety.workflow-globs` setting selects `.github/workflows/*.yml`.  The `npm-pairs` entry links
the manifest and lockfile in `tools/client/`.  See [repository safety] for what the static checks
cover and when to run the client tests.

## Output and Explanation

From the repository root, use the [quality environment] to inspect the active policy and then run
the selected checks.

```sh
popo explain --profile guardrails
popo check-all --profile guardrails --format json
```

`explain` prints the configuration path, selection reason and ordered check names without running
the checks.  Add `--format json` to see the resolved root and `configuration_exists` flag as well.
If a check is missing, verify the path and review [Check Selection](#check-selection).

In the `check-all` JSON report, the top-level `passed` flag covers the whole run.  For each failed
entry in `checks`, read its `check` name and the `message` in each diagnostic.  An unknown profile
appears as a failed `configuration` entry.  Popo exits with status 1 for that failure.

## Command Boundaries

| Command | Scope |
| --- | --- |
| `make guardrails` | The configured Popo profile used by the hook and CI |
| `make docs` | Popo Markdown checks plus MODEL's documentation tests |
| `make check-file-headers` | Python module overviews and maintained Markdown headers |
| `make check-required-files` | Paths declared in `tool.popo.files.required` |
| `make workflows` | Workflow syntax with actionlint installed |

[PR workflow]: ../.github/workflows/pr.yml
[.python-version]: ../.python-version
[configurable PR routing]: ../CONTRIBUTING.md#configurable-pr-routing
[Makefile]: ../Makefile
[the package guide]: ../PACKAGES.md
[extension settings]: ../editors/vscode/package.json
[model.lock]: ../projects/lesson/model.lock
[model.toml]: ../projects/lesson/model.toml
[pyproject.toml]: ../pyproject.toml
[uv.lock]: ../uv.lock
[quality environment]: REPOSITORY_TOOLS.md
[file policies]: file-policies.md
[guardrails]: guardrails.md
[hosted settings audit]: hosted-audit.md
[Python guide]: python-style.md
[repository safety]: repository-safety.md
