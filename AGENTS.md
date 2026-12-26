<!--
AGENTS.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Repository boundaries, development conventions, and agent validation duties.

Maintainer Notes
- Keep verification commands aligned with Make and the change impact map.
- Keep local links and documented behavior consistent with repository sources.
- Preserve authorization boundaries for Git operations and publication.
-->

# Agent Instructions

These instructions apply to automated coding agents working in this repository.  User and
system-level instructions take precedence.

- [Repository Boundaries](#repository-boundaries)
- [Agent Operating Model](#agent-operating-model)
- [Repository Map](#repository-map)
- [Development Policy](#development-policy)
  - [Python Contracts](#python-contracts)
- [Documentation Obligations](#documentation-obligations)
- [Validation Commands](#validation-commands)
- [Git and Automation](#git-and-automation)
- [Release Readiness](#release-readiness)
- [Validation and Completion](#validation-and-completion)
- [Completion Report](#completion-report)

## Repository Boundaries

- Preserve language headers, proof outcomes, diagnostic locations, and runtime validation.  Keep SDK
  v1 output compatible, including error fields.
- Keep the standalone proof kernel independent of the installed package.  Treat solver uncertainty
  as uncertainty.  Add a counterexample or an inconclusive case for reasoning changes.
- Keep the distribution name `modellang-core`, import `modellang_core`, and CLI `model` distinct.

## Agent Operating Model

Read [CONTRIBUTING.md] and inspect `git status --short` before editing.  Preserve unrelated work.
Do not stage, commit, push, tag, or publish without authorization.

## Repository Map

Use the [architecture map] to trace a command from the CLI through the parser, reasoning engines,
and proof verifier.  The [source inventory] links public contracts to their implementations.  Follow
[the change impact map] to select tests across affected components.  The [test layout] maps each
suite to its Make target.

Shared references include the [agent workflow] and [task templates] for planning, the
[Python testing guide] for selecting cases, and [Python and repository tooling lessons] for
troubleshooting.  The [release playbook] covers release planning.  MODEL’s validation commands and
authorization boundaries apply throughout.

## Development Policy

- Edit runtime ranges in `pyproject.toml`, mirror them in `requirements.txt`, and refresh `uv.lock`.
- Keep generated bundles, archives, and locks in sync with their sources.  Edit
  `editors/vscode/client.js` before regenerating the extension bundle.
- Include a minimal regression test and a matching example for behavior changes.

### Python Contracts

Preserve Python 3.13 support.  Use the locked Ruff configuration for import order and formatting.
Follow [Python source conventions] for NumPy-style docstrings, 79-column documentation, precise
boundary types, and one parameter per line.  Preserve the distinction between raised errors and
returned diagnostics.  Keep declaration dependencies intact when grouping functions.  Keep the
public contract tests and [API guide] synchronized with exports.

## Documentation Obligations

Follow the [file policies] for Markdown headers.  Use Title Case for headings, GitHub release
categories, and issue form labels.  Match the wording and capitalization of each contents entry to
its heading.  Group reference definitions at the end of the file, sorted by destination and then by
label.

Follow the [documentation synchronization guide] to update examples, public documentation, and the
[unreleased changelog] when behavior changes.

## Validation Commands

| Change | Focused checks |
| --- | --- |
| Markdown and GitHub-generated headings | `make docs` |
| Public API | `make typecheck test-meta` |
| Dated release entry | `make release-changelog RELEASE_VERSION=vMAJOR.MINOR.PATCH` |
| Workflows | `make workflows` with actionlint installed |
| Editor or Lean integration | See [development] for client and optional Lean checks |

## Git and Automation

Use the [branch routing guide] for pull requests.  Read the [delivery rules] before changing
automation.  Keep CI actions pinned to full SHAs and publication credentials confined to CD upload
jobs.  Never put credentials, private inputs, or unredacted logs in examples or reports.

## Release Readiness

For packaging changes, run `make build` and `.venv/bin/python tools/test_dist.py dist` with a fresh
output directory.  Run `make check-release` for distribution or typing changes.  See the
[release contracts] for the checks on installed artifacts.

## Validation and Completion

Run `make setup` and `make check` from the repository root.

## Completion Report

Summarize the change, checks run, skipped checks, and remaining compatibility risks.  Distinguish
local results from hosted workflow and publication results.

[architecture map]: ARCHITECTURE.md
[unreleased changelog]: CHANGELOG.md#unreleased
[delivery rules]: CI-CD-WORKFLOWS.md
[CONTRIBUTING.md]: CONTRIBUTING.md
[documentation synchronization guide]: CONTRIBUTING.md#documentation-synchronization
[branch routing guide]: CONTRIBUTING.md#protected-branches-and-pr-routing
[development]: DEVELOPMENT.md
[API guide]: docs/api/README.md
[the change impact map]: docs/architecture/change-impact-map.md
[file policies]: docs/file-policies.md
[Python source conventions]: docs/python-style.md
[release contracts]: docs/release-contracts.md
[source inventory]: docs/source-inventory.md
[agent workflow]: https://github.com/Dagitali/engineering/blob/main/development/agent-assisted-workflow.md
[Python and repository tooling lessons]: https://github.com/Dagitali/engineering/blob/main/learnings/python-and-repository-tooling.md
[Release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[task templates]: https://github.com/Dagitali/engineering/blob/main/templates/development-task.md
[Python testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
[test layout]: tests/README.md
