<!--
CONFIGURATION.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Configuration sources, defaults, and commands for verifying effective settings.

Maintainer Notes
- Keep policy names and the guardrails check order aligned with pyproject.toml.
- Keep development and ontology lockfiles distinct.
-->

# Configuration Reference

For language and editor settings, start with the [configuration overview].  For repository checks,
MODEL keeps Popo policy under `[tool.popo]` in [pyproject.toml].  A standalone `popo.toml` at the
repository root takes precedence.  Popo reads one policy source and reports malformed standalone
settings without falling back to `pyproject.toml`.

- [Configuration Sources](#configuration-sources)
- [Check Selection](#check-selection)
- [Guardrail Parity](#guardrail-parity)
- [Output and Explanation](#output-and-explanation)
- [Dependency Settings](#dependency-settings)
- [Python-Policy Settings](#python-policy-settings)
- [Automation Settings](#automation-settings)
- [File Policy Settings](#file-policy-settings)
- [Repository Safety Settings](#repository-safety-settings)
- [Hosted Audit Settings](#hosted-audit-settings)
- [Command Boundaries](#command-boundaries)
- [Validation Rules](#validation-rules)

## Configuration Sources

If a profile disappears or a setting has no effect, check for an unexpected local `popo.toml`.
In that file, `[profiles.guardrails]` corresponds to `[tool.popo.profiles.guardrails]` in
`pyproject.toml`.  Python package metadata still comes from `pyproject.toml`.

| Decision | Source | Verification |
| --- | --- | --- |
| Supported Python versions and distribution dependencies | [pyproject.toml] | `make guardrails` |
| Default development interpreter | [.python-version] | `uv run python --version` |
| Resolved development environment | [uv.lock] and the quality group | `make setup` |
| Ontology package and dependency requirements | [model.toml] | `model sync projects/lesson --frozen --offline` |
| Resolved ontology dependencies | [model.lock] | After synchronization, run `model tree projects/lesson`. |
| Dictionary publisher approvals | `MODEL_TRUST_FILE` points to a consumer-controlled [trust policy]. | After syncing the tutorial, run `model verify-dictionaries projects/jerry --trust projects/jerry/trust.toml`. |
| Local REST access | Set `MODEL_SERVICE_TOKEN` to a random secret of 32–256 visible ASCII characters. | Follow the [local REST example] to send an authenticated request over loopback. |
| VS Code command path | `model.serverPath` in the [extension settings] | Check the editor output and `model --version` |
| Source policies and quality gates | [Makefile] and [guardrail guide] | `make check` |

## Check Selection

When you run `make guardrails`, the [Makefile] selects the following profile from [pyproject.toml].
Popo runs the checks in the order listed.

```toml
[tool.popo.profiles.guardrails]
checks = [
    "check-dependency-boundaries", "check-automation-contracts", "check-python-source",
    "check-docs", "check-required-files", "check-github-actions-pins",
    "check-repository-safety", "check-guardrail-parity", "check-python-policy",
]
```

Use these settings to trace a finding to its source.

| Table under `tool.popo` | What it controls |
| --- | --- |
| `docs-style` | Title Case, preserved names, and reference footers |
| `files` | Required repository paths |
| `guardrails` | Make, pre-commit, and CI entry points checked for parity |
| `profiles.guardrails` | Ordered list of checks run by `make guardrails` |
| `python-policy` | Supported Python versions and tool targets |
| `python-source` | Modules checked for annotations and documentation conventions |
| `safety` | Workflow files and the npm manifest and lockfile pair |

## Guardrail Parity

MODEL leaves `tool.popo.guardrails` empty to use Popo's defaults.  The parity check follows these
settings from the local hook and CI step to the profile selected by Make.

| Settings | Defaults | What to verify |
| --- | --- | --- |
| `hooks`, `hook` | [`.pre-commit-config.yaml`][hook configuration], `popo` | The hook runs `make guardrails`. |
| `workflow`, `job`, `step` | [`.github/workflows/ci.yml`][CI workflow], `guardrails`, `popo` | The step in that job runs the same target. |
| `makefile`, `target`, `profile` | [Makefile], `guardrails`, `guardrails` | The recipe runs `popo check-all --profile guardrails`. |

Run `popo check-guardrail-parity` after renaming an entry point.  See the [guardrail guide] for the
limits of this static check.  Run `make docs` separately to check Markdown headers, contents labels,
and GitHub-generated headings.

## Output and Explanation

From the repository root, use the [quality environment] to inspect the active policy and then run
the selected checks.

```sh
popo explain --profile guardrails
popo check-all --profile guardrails --format json
```

`explain` prints the configuration path, selection reason, and ordered check names without running
the checks.  Add `--format json` to see the resolved root and `configuration_exists` flag as well.
If a check is missing, verify the path and review [Check Selection](#check-selection).

In the `check-all` JSON report, the top-level `passed` flag covers the whole run.  For each failed
entry in `checks`, read its `check` name and the `message` in each diagnostic.  An unknown profile
appears as a failed `configuration` entry.  Popo exits with status 1 for that failure.

## Dependency Settings

The ontology's version header controls parsing and validation.  The project manifest describes an
ontology package release.  The Python distribution has its own implementation version.  Changing the
Python environment leaves the ontology's language header in place.

Use [the package guide] for dependency constraints and lock updates.  A frozen ontology sync
requires `model.lock`.  To work offline with HTTPS Git dependencies, first populate the snapshots
under `.model/packages/` using `model sync --frozen` with network access.

Run `make setup` again after a runtime-only Python environment sync to restore developer tools.

## Python-Policy Settings

The runtime supports Python 3.13 and later.  The [interpreter file][.python-version] selects 3.13
for development.  The quality group runs on 3.13 and 3.14.  Keep Ruff's `py313` and mypy's `3.13`
targets aligned with the runtime minimum when changing the development interpreter.

The `tool.popo.python-source.include` and `tool.mypy.files` lists cover the same modules.  Follow
the [Python guide] when adding a module to strict checks.

## Automation Settings

The [Python setup action] accepts three inputs.  Its defaults apply when the calling workflow omits
an input.

| Input | Default | Effect |
| --- | --- | --- |
| `python-version` | `'3.13'` | Select the Python interpreter for the job. |
| `install` | `'true'` | Install the project after setting up Python and uv. |
| `editable` | `'true'` | Use an editable installation when `install` is enabled. |

Pass `'true'` or `'false'` as strings for the two switches.  For example, the `guardrails` job in
the [CI workflow] sets `install: 'false'` and runs `make setup` separately to install the locked
quality tools.  To check the workflow's input names without running the action, use
`popo check-automation-contracts` in the [quality environment].

The [PR workflow] reads `PR_TARGET_RULES` from GitHub.  See [configurable PR routing] for the
accepted fields and the built-in restriction on `main`.

## File Policy Settings

The `docs-style` table enables Title Case and sorted reference definitions at the end of each
document.  Its `brands` list preserves `rc`, `v1`, `npm`, and the generated project name `lesson`.
The `files.required` list names exact repository paths.  See [file policies] for Markdown header
requirements and the exceptions for generated files, fixtures, and templates.

## Repository Safety Settings

The `safety.workflow-globs` setting selects `.github/workflows/*.yml`.  The `npm-pairs` entry links
the manifest and lockfile in `tools/client/`.  See [repository safety] for what the static checks
cover and when to run the client tests.

## Hosted Audit Settings

The `tool.popo.hosted` table declares expectations for `Dagitali/model`.  Run
`make audit-github-settings` with an authenticated GitHub CLI to compare them with the live
repository.  The [Hosted Settings Audit] explains missing and inaccessible findings and the separate
checks for environments, tag rules, and publisher registrations.  Ordinary local checks do not
contact GitHub to verify hosted settings.

## Command Boundaries

See the [source inventory] for commands that list source files and the [release contracts] for
checks on built artifacts.

| Command | Scope |
| --- | --- |
| `make guardrails` | The configured Popo profile used by the hook and CI |
| `make docs` | Popo Markdown checks plus MODEL's documentation tests |
| `make check-file-headers` | Python module overviews and maintained Markdown headers |
| `make check-required-files` | Paths declared in `tool.popo.files.required` |
| `make workflows` | Workflow syntax with actionlint installed |

## Validation Rules

Use TOML booleans for `title-case`, `reference-order`, and `reference-footer` under
`tool.popo.docs-style`.  For example, `true` enables a check and the string `"true"` fails
validation.  The `brands` setting takes an array of strings.  Popo rejects unknown keys in this
table.

Run `popo check-docs` to validate these settings and the Markdown files they cover.  The command
returns 0 on success and 1 for a configuration or document failure.  Correct the reported setting or
document and rerun the command.  See [Markdown discovery] for the different file sets used by the
link and style checks.

[Python setup action]: ../.github/actions/setup-python-project/action.yml
[CI workflow]: ../.github/workflows/ci.yml
[PR workflow]: ../.github/workflows/pr.yml
[hook configuration]: ../.pre-commit-config.yaml
[.python-version]: ../.python-version
[configurable PR routing]: ../CONTRIBUTING.md#configurable-pr-routing
[Makefile]: ../Makefile
[configuration overview]: ../README.md#configuration
[local REST example]: ../SDK.md#local-rest
[extension settings]: ../editors/vscode/package.json
[model.lock]: ../projects/lesson/model.lock
[model.toml]: ../projects/lesson/model.toml
[pyproject.toml]: ../pyproject.toml
[uv.lock]: ../uv.lock
[quality environment]: REPOSITORY_TOOLS.md
[the package guide]: distribution/README.md
[trust policy]: distribution/README.md#verify-dictionary-provenance
[file policies]: file-policies.md
[Markdown discovery]: file-policies.md#markdown-discovery
[guardrail guide]: guardrails.md
[Hosted Settings Audit]: hosted-audit.md
[Python guide]: python-style.md
[release contracts]: release-contracts.md#artifact-contracts
[repository safety]: repository-safety.md
[source inventory]: source-inventory.md#invocation
