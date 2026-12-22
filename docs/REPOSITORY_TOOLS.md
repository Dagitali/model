<!--
REPOSITORY_TOOLS.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Repository checks, tool prerequisites, and explicit setup operations.

Maintainer Notes
- Distinguish local verification from targets that build or install artifacts.
- Check tool requirements against the Makefile and dependency groups.
- Keep the read-only commands aligned with the guardrails profile.
-->

# Repository Tools

Install Git, uv and GNU Make.  Building all artifacts also requires Node.js 22+ and npm.  Run
`make setup` from the repository root.  On POSIX shells activate with `. .venv/bin/activate` for
direct CLI commands.  On Windows use `.venv\Scripts\Activate.ps1` in PowerShell after
`uv sync --locked --group quality` and run the underlying commands from the [Makefile].

- [Read-Only Checks](#read-only-checks)
- [Consumer Configuration](#consumer-configuration)
- [Local Quality Gates](#local-quality-gates)
- [Explicit Operations](#explicit-operations)
- [Adoption and Evidence](#adoption-and-evidence)

## Read-Only Checks

Run `popo check-all --profile guardrails` in the activated environment to reproduce the checks
behind `make guardrails`.  To investigate one failure, run the corresponding command from the
repository root.

| Command | What it checks |
| --- | --- |
| `popo check-dependency-boundaries` | Runtime requirements against package metadata |
| `popo check-automation-contracts` | Workflow references and inputs to local actions |
| `popo check-python-source` | Annotations, parameter layout and docstrings in selected modules |
| `popo check-docs` | Local Markdown links, anchors, Title Case and reference definitions |
| `popo check-required-files` | Required paths relative to the repository root |
| `popo check-github-actions-pins` | Remote action references pinned to full commit SHAs |
| `popo check-repository-safety` | Workflow triggers and the editor client's npm manifest and lockfile |
| `popo check-guardrail-parity` | The commands in Make, the local hook and CI |
| `popo check-python-policy` | Supported Python versions, the default interpreter and tool targets |

For Markdown changes, follow up with `make docs`.  It also checks file headers, contents labels and
headings generated from GitHub templates.  Popo checks style on Git-tracked Markdown files.  The
[file policies] explain which checks also inspect new files and how to format headers.

## Consumer Configuration

MODEL selects checks in `tool.popo.profiles.guardrails` in [pyproject.toml].  Run
`popo explain --profile guardrails` to see the active configuration path and check order without
running the checks.  If the list differs from [check selection], look for a standalone `popo.toml`
at the repository root.  It takes precedence over the embedded settings.

## Local Quality Gates

| Command | Result |
| --- | --- |
| `make guardrails` | Run the shared Popo profile used by local hooks and CI |
| `make check` | Run guardrails, lint, type checks, release records, conformance and full unittest discovery |
| `make lint` | Check Python style, import order and formatting |
| `make help` | List common validation targets |
| `make types` / `make typecheck` | Check selected files or include the SDK consumer as well |
| `make type-audit` | Report outstanding typing problems across the full implementation |
| `make check-python-source` | Verify selected signatures and NumPy docstrings |
| `make check-file-headers` / `make check-required-files` | Check Python and Markdown headers or mandatory paths |
| `make records` | Compare the project version with the changelog, roadmap and release notes |
| `make conformance` | Check grammar and language conformance cases |
| `make test` | Run full unittest discovery without building distributions |
| `make test-unit` / `make test-integration` | Run focused suites, including selected legacy tests |
| `make test-meta` | Check repository structure, automation and API contracts |
| `make coverage` | Measure the complete suite with [branch coverage] |
| `make docs` | Check headers, links, contents labels and Title Case, including GitHub-generated headings |
| `make workflows` | Check GitHub Actions with an installed actionlint |

## Explicit Operations

`make check-all` runs `make check`, `make workflows` and `make check-release`.  It requires
actionlint and can download dependencies and build distributions.  Use `make guardrails` for the
read-only Popo profile alone.

| Command | Result |
| --- | --- |
| `make setup` | Sync the locked quality environment and check installed dependencies |
| `make format` | Rewrite Python imports and formatting |
| `make test-e2e` / `make check-release` | Build and test installed clients, optionally with release records |
| `make check-all` | Include workflows and release checks alongside the offline suite |
| `make build` | Build Python archives, the Node SDK and VSIX, then verify their contents |
| `make hooks` | Install the optional local pre-commit and pre-push hooks |

Hook installation is optional and separate from `make setup`.  Once installed, the [local hooks] run
`make guardrails` on every commit and report mixed line endings without rewriting files.  Markdown
changes trigger `make docs` to check links, headers and contents labels.  Python source and stub
changes trigger `make check-pre-commit` for lint, formatting and type checks.  The pre-push hook
runs `make check-pre-push`, which delegates to `make check`.

Run `python tools/test_dist.py dist` to install both Python artifacts in disposable environments.
Use a fresh output directory for release testing.  The [development guide] covers the Node client,
VSIX and desktop tests.  The [guardrails guide] describes enforcement and how to update the tools.

## Adoption and Evidence

Before changing the profile, record the current findings.  Repeat the same checks after the change
and review any findings that disappeared.  The [adoption playbook] explains how to compare results
and share redacted examples.

[local hooks]: ../.pre-commit-config.yaml
[development guide]: ../DEVELOPMENT.md
[Makefile]: ../Makefile
[pyproject.toml]: ../pyproject.toml
[check selection]: CONFIGURATION.md#check-selection
[branch coverage]: coverage-summaries.md
[file policies]: file-policies.md
[guardrails guide]: guardrails.md
[adoption playbook]: playbooks/adopt-popo.md
