<!--
CONTRIBUTING.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Contributor setup, validation, packaging, and review workflow.

Maintainer Notes
- Keep commands synchronized with Make and avoid private or local-only references.
- Keep local links and documented behavior consistent with repository sources.
-->

# Contributing Guidelines

MODEL welcomes contributions to the language, tests, documentation, and repository automation.  The
project uses the [MIT License].  Use the [issue forms] for reproducible bugs and proposed changes.
For security concerns, follow the [private reporting process].

- [Ways to Contribute](#ways-to-contribute)
- [Development Workflow](#development-workflow)
  - [Development Setup](#development-setup)
- [Protected Branches and PR Routing](#protected-branches-and-pr-routing)
  - [Configurable PR Routing](#configurable-pr-routing)
  - [Release Record Gate](#release-record-gate)
  - [Required Checks](#required-checks)
- [Public API and Type Checking](#public-api-and-type-checking)
- [Local Quality Gates](#local-quality-gates)
  - [GitHub Automation](#github-automation)
- [Testing](#testing)
  - [Distribution Validation](#distribution-validation)
  - [Release Preparation](#release-preparation)
  - [Release Policy](#release-policy)
  - [Recovery Notes](#recovery-notes)
- [Documentation](#documentation)
  - [Documentation Synchronization](#documentation-synchronization)
- [Community Standards](#community-standards)

## Ways to Contribute

For a language defect, include a minimal ontology with its original source header, the command you
ran, and the expected verdict or diagnostic.  For a documentation fix, identify the affected guide
and check the example against the documented version.  The [playbooks] cover language changes and
dependency updates.

## Development Workflow

Start from an up-to-date `develop` branch.  Use `git flow feature start NAME` or
`git switch -c feature/NAME develop`.  Push only the feature branch.  Open a draft PR into `develop`
using the [template].  Document tests, compatibility, and rollback before marking it ready.  Leave
integration to reviewed pull requests.  Do not finish locally into a protected branch.

### Development Setup

Use Python 3.13 or 3.14 for the locked quality tools.  Run `make setup` at the repository root.  For
direct Python commands, activate the environment as described in [repository tools].  See
[development setup] for the editor and optional Lean checks.

See [Developer onboarding] for a first local session and [Python and repository tooling lessons] for
common setup issues.

Use the [quickstart] to check your installation.  The [architecture map] shows where each component
lives, and the [design guidance] explains the compatibility constraints.  When working with a coding
agent, review the [agent instructions].

## Protected Branches and PR Routing

Use `bugfix/NAME` for ordinary corrections.  Create `release/X.Y.Z` from `develop` for release
preparation and `hotfix/X.Y.Z` from `main` for urgent stable fixes.  Omit the leading `v` in branch
names.  Submit release or hotfix PRs to `main` and bring their changes back into `develop` through
review.  Use annotated `vX.Y.Z` tags only for approved stable releases.

Read [development setup], the [workflow map], and [compatibility policy].  Update tests for each
behavioral change.  Keep pending [changelog] entries under [Unreleased].  Review the
[PyPI publication guide] before merging delivery changes.

Choose the starting branch on the left.  Follow the PR arrows to the review target.  The two develop
nodes represent the same branch at different points in time, as do the two main nodes.  Bring stable
fixes back to develop through a separate review.

```mermaid
flowchart LR
    D["develop"] --> F["feature/* or bugfix/*"]
    D --> R["release/*"]
    M["main"] --> H["hotfix/*"]
    F -->|PR| Next["develop after review"]
    R -->|PR| Stable["main after review"]
    H -->|PR| Stable
    Stable -->|Review integration PR| Next
```

### Configurable PR Routing

The [PR workflow] always requires a same-repository `release/` or `hotfix/` branch for a PR into
`main`.  The optional GitHub variable `PR_TARGET_RULES` can add restrictions.  Leaving it unset or
setting it to `{}` preserves the built-in rule.

Each key names an exact target branch.  The required `head_pattern` is a Python regular expression
matched against the entire source branch name.  The optional Boolean `same_repository` defaults to
`false`.  For example, this rule would restrict PRs into `develop` to the same repository while
accepting any nonempty source branch name.

```json
{"develop": {"head_pattern": ".+", "same_repository": true}}
```

The guard rejects malformed JSON, invalid patterns, and unknown rule fields.  Merge groups validate
the configuration and inherit the routing decisions for the queued PRs.

### Release Record Gate

Run `make records` to check the project version, changelog, roadmap, and release notes.  To check
the dated entry for the version reported by this checkout, run these commands in a POSIX shell.

```sh
release=$(python -m modellang_core --version)
make release-changelog RELEASE_VERSION="${release#MODEL }"
```

The [PR workflow] also passes the source branch to the checker.  For a release or hotfix, the branch
version must match a stable project version.  To reproduce that check on the source branch, run

```sh
python tools/release_policy.py records --branch "$(git branch --show-current)"
```

### Required Checks

Compare the [workflow map] with the checks reported for the proposed merge.  When a result is
missing, check the event and target branch before requesting a rule change.  Use the
[required-check runbook] to investigate merge queue results and renamed jobs.  Review the
[Branch protection] guidance and [required-check procedure] before changing required results.

## Public API and Type Checking

Treat package exports, SDK results, CLI exit codes, and diagnostic locations as compatibility
surfaces.  Give new public callables precise [type hints], [NumPy docstrings], and regression cases.
Follow the [Python guide] and keep examples on supported [public interfaces].

## Local Quality Gates

Use a short imperative commit subject and keep mechanical reformatting separate from behavior
changes when possible.

Run `make setup` and `make check`.  Use `make format` for import order and Python formatting.
Maintain Python 3.13 compatibility and add type annotations to new release tooling.  For workflow
edits run `make workflows` with actionlint installed.  The [impact map] lists focused tests and
documentation by component.  Include results, skips, and migration risks in the PR.

### GitHub Automation

[Dependabot] targets `develop` for scheduled version updates to GitHub Actions, uv, pre-commit, and
the npm editor client.  Security updates target the default branch, `main`.  Follow the
[branch routing rules](#protected-branches-and-pr-routing) when integrating a security fix.  Review
the manifest and lockfile together for dependency changes.  The [dependency playbook] covers runtime
requirements and the [client checks] cover changes under `tools/client/`.

Keep remote pre-commit hooks pinned to full commit hashes.  Run `make check-hook-pins` before
running hooks from a changed configuration.  This offline check verifies the configuration and
revision format.  The `# frozen:` comment records the reviewed tag for maintainers.

To verify an existing pin without upgrading, substitute the repository URL and tag from the
configuration in the following example.

```sh
git ls-remote --exit-code https://github.com/commitizen-tools/commitizen \
  'refs/tags/v4.21.1' 'refs/tags/v4.21.1^{}'
```

For an annotated tag, compare the commit on the `^{}` line to `rev`.  For a lightweight tag, compare
the single returned hash.  Investigate any mismatch before changing a pin.  Reserve
`pre-commit autoupdate --freeze` for intentional upgrades.

For workflow changes, compare triggers, job permissions, and check names with the [workflow map].
Keep external actions pinned to full commit SHAs.  Run `make test-meta` to check routing,
installation matrices, and publisher permissions locally.  For pull requests and merge groups, use
read-only jobs, disable persisted checkout credentials, and keep secrets and deployment environments
out of the workflow.  Maintainers can run `make audit-github-settings` separately to compare the
live repository with the declared protections.

## Testing

Run `make typecheck test-meta` before review.  Keep isolated tests in `tests/unit`, interface tests
in `tests/integration`, policy tests in `tests/meta`, and installed-client fixtures in `tests/e2e`.
Use pytest fixtures and assertions.  Keep test packages importable on Python 3.13.  Reserve
dependency installations for the explicit release checks.  See the [test layout] for discovery
rules, shared fixtures, and focused commands.

When moving a domain module, mirror its directory under `tests/unit` and move any dedicated
integration suite under `tests/integration`.  Update the qualified `:mod:` names in the module
docstrings and the directory in each moved Markdown header.  Run the [domain suites] for the
affected package, then `make docs test-meta` to check navigation and package boundaries.

For changes spanning parsing, reasoning, and command dispatch, inspect the import paths and run the
focused suites from the repository root.

```bash
python -m tools.core_boundaries
python -m pytest tests/meta/repository/test_m_architecture.py
python -m pytest tests/unit/language tests/unit/reasoning tests/unit/cli
python -m pytest tests/integration/interactive tests/unit/interactive
python -m pytest tests/integration/language tests/integration/reasoning tests/integration/cli tests/integration/test_i_release.py
make docs test-meta
make check
make coverage
make check-release
```

Check the reported module and suite paths together.  Register new implementations in `DOMAINS` and
record shared integration workflows in `SHARED_INTEGRATION` in the architecture suite.  Verify both
distributions when changing the command registry or a public entry point.

When breaking an existing cycle, remove the retired edges reported by the architecture check from
`tests/meta/repository/runtime_cycles.json`.  Resolve new cycles in the implementation.

### Distribution Validation

Run `make check-release` for packaging or typing changes.  This builds the artifacts and tests the
typed client against the installed wheel and source archive.  Use the [release contracts] to review
the evidence for each artifact before considering publication.  The [Python package releases] guide
covers candidate scope and artifact validation.

### Release Preparation

Follow the [release checklist] to write one dated note and generate the release indexes.  Use the
[Python package release notes] template for prompts and keep MODEL’s section titles and order.
Record the version, commit, artifact hashes, and validation results.  Check [hosted settings]
separately before relying on environment approvals or publisher registrations.

### Release Policy

A merge into `develop` can publish a development build to TestPyPI.  Stable publication requires an
approved annotated tag and a successful GitHub release before the PyPI upload.  Review the
[delivery routes] before merging.  For [manual validation], leave `publish` unchecked.

### Recovery Notes

If delivery stops, identify the last successful job and check which files reached the registry.  Use
the [retry instructions] for the original run.  Preserve the tag and validated artifacts while
investigating a partial upload.  For failures spanning multiple jobs, see the
[incident response guide].

## Documentation

Describe what users can do, what inputs they need, and how to interpret the result.  Put commands,
filenames, and identifiers in backticks.  Follow the [file policies] for the Markdown header,
including the filename and directory when moving a guide.

Use Title Case for section headings, GitHub release categories, and issue form labels.  Preserve the
official spelling of products and tools.  Copy each heading’s visible text into the contents list.
When renaming a section, update its contents entry and check incoming links.

Use descriptive, repository-relative links for local guides.  Link to primary sources for external
technical references.  Keep private notes, machine-specific paths, and generated build output out of
public links.  Keep contents links inline and use reference links for shared destinations.  Group
definitions at the end of the file.  Sort by destination exactly as written, then by label for ties.
Both comparisons are case-sensitive.

### Documentation Synchronization

Check each claim against the source for the revision you are documenting.  Use the
[change-impact map][impact map] to select focused tests and find related guides.

| Claim | Source of truth | Documentation to review |
| --- | --- | --- |
| Installation and supported Python versions | `pyproject.toml`, `requirements.txt`, `.python-version` | [README], [development setup] |
| Contributor commands and test selection | `Makefile`, `tests/` | [Repository tools], [test layout], [agent instructions] |
| CLI options, diagnostics, and exit codes | `modellang_core/cli/`, `tests/integration/cli/`, `tests/integration/test_i_release.py` | [Command reference], [manual] |
| Ontology syntax and semantics | `spec/model.ebnf`, `spec/conformance.json`, `modellang_core/language/syntax.py` | [Language specification], [compatibility policy], [examples] |
| SDK v1 requests and results | `spec/sdk-v1.json`, `spec/sdk-v1-cases.json`, `modellang_core/v1.py` | [SDK guide], [API guide][public interfaces] |
| Markdown headers and generated headings | `pyproject.toml`, `tests/meta/repository/test_m_documentation.py` | [File policies], [guardrails guide] |
| Workflow triggers, checks, and permissions | `.github/workflows/`, `.github/actions/` | [Workflow map], [hosted settings] |
| Release versions and delivery | `pyproject.toml`, `tools/release_policy.py`, `.github/workflows/cd.yml` | [Changelog], [release archive], [PyPI publication guide] |

Search for other uses of the changed command or setting.  Link to the maintained explanation where
several guides need the same detail.  Run examples with their documented headers and preserve
the syntax needed by each example.  For public changes, update the [manual] or
[API guide][public interfaces] and record the change in [Unreleased].  Follow the
[release checklist] to generate the [release archive] entry from the dated note.

Run `make setup` and `make docs` from the repository root.  The documentation workflow runs these
commands on every pull request.  Check external links separately.

For each behavior change, run the affected tutorial steps in order, including setup.  Compare the
documented output, exit codes, and diagnostics with the results.  Summarize the checks and any skips
in the pull request.  When a new kind of mismatch surfaces, add a regression check that fails on the
original discrepancy.  Use the documentation meta-tests for structural rules and the relevant
integration suite for behavior.  Prefer a shared check that covers all affected guides over a check
tied to a single sentence.

## Community Standards

Follow the [Code of Conduct] in project spaces.  Use the [support guide] to prepare a reproducible
report for the [issue forms].  Remove credentials, private paths, and confidential inputs.  Use the
[private reporting process] for suspected vulnerabilities.

[template]: .github/PULL_REQUEST_TEMPLATE.md
[Dependabot]: .github/dependabot.yml
[PR workflow]: .github/workflows/pr.yml
[agent instructions]: AGENTS.md
[architecture map]: ARCHITECTURE.md
[changelog]: CHANGELOG.md
[Unreleased]: CHANGELOG.md#unreleased
[workflow map]: CI-CD-WORKFLOWS.md
[Code of Conduct]: CODE_OF_CONDUCT.md
[compatibility policy]: COMPATIBILITY.md
[design guidance]: DESIGN.md
[development setup]: DEVELOPMENT.md
[client checks]: DEVELOPMENT.md#language-server-and-client
[MIT License]: LICENSE
[manual]: MANUAL.md
[README]: README.md
[Command reference]: README.md#command-reference
[quickstart]: README.md#quickstart
[SDK guide]: SDK.md
[private reporting process]: SECURITY.md
[support guide]: SUPPORT.md#what-to-include
[repository tools]: docs/REPOSITORY_TOOLS.md
[public interfaces]: docs/api/README.md
[impact map]: docs/architecture/change-impact-map.md
[file policies]: docs/file-policies.md#markdown-headers-and-titles
[guardrails guide]: docs/guardrails.md
[hosted settings]: docs/hosted-audit.md
[playbooks]: docs/playbooks/README.md
[dependency playbook]: docs/playbooks/README.md#update-a-runtime-dependency
[PyPI publication guide]: docs/publishing.md
[delivery routes]: docs/publishing.md#delivery-alignment
[manual validation]: docs/publishing.md#manual-validation
[retry instructions]: docs/publishing.md#retrying-a-delivery-job
[Python guide]: docs/python-style.md
[NumPy docstrings]: docs/python-style.md#numpy-docstrings
[type hints]: docs/python-style.md#type-hints-and-signatures
[release contracts]: docs/release-contracts.md
[release archive]: docs/releases/README.md
[release checklist]: docs/releases/README.md#release-checklist
[required-check runbook]: docs/runbooks/README.md#a-required-check-is-missing
[examples]: examples/README.md
[Developer onboarding]: https://github.com/Dagitali/engineering/blob/main/development/onboarding.md
[Branch protection]: https://github.com/Dagitali/engineering/blob/main/governance/branch-protection.md
[Python and repository tooling lessons]: https://github.com/Dagitali/engineering/blob/main/learnings/python-and-repository-tooling.md
[Python package releases]: https://github.com/Dagitali/engineering/blob/main/releases/python-packages.md
[Incident response guide]: https://github.com/Dagitali/engineering/blob/main/runbooks/repository-ci-incident.md
[required-check procedure]: https://github.com/Dagitali/engineering/blob/main/runbooks/update-required-checks.md
[Python package release notes]: https://github.com/Dagitali/engineering/blob/main/templates/releases/python-package.md
[issue forms]: https://github.com/Dagitali/model/issues/new/choose
[Language specification]: spec/SPEC.md
[test layout]: tests/README.md
[domain suites]: tests/README.md#domain-suites
