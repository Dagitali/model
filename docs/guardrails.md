<!--
guardrails.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Shared local and CI checks and their configuration sources.

Maintainer Notes
- Distinguish the checks Popo runs from the additional MODEL checks.
- Keep profile names and commands synchronized with Make, hooks, and workflows.
- Separate static invocation evidence from execution and hosted enforcement.
-->

# Shared Local and CI Guardrails

Run `make setup` then `make check` from a checkout.  The quality group in [pyproject.toml] requires
Python 3.13 or 3.14.  The runtime requires Python 3.13 or later.  The lock selects Popo v0.25.1 by
Git commit and keeps quality tools out of the default runtime and its inventory.  The security
workflow audits the locked quality group separately from the runtime and editor dependencies.

- [Consumer Policy](#consumer-policy)
- [Make Target](#make-target)
- [Pre-Commit Hook](#pre-commit-hook)
- [CI Step](#ci-step)
- [Inspection and Results](#inspection-and-results)
- [Boundaries](#boundaries)
- [Additional Checks](#additional-checks)
  - [Python Style](#python-style)
  - [Documentation and Workflows](#documentation-and-workflows)
- [Updating Popo](#updating-popo)

## Consumer Policy

The `tool.popo.profiles.guardrails` table in [pyproject.toml] selects the checks MODEL runs.  The
local hook and CI use the same Make target to run that profile.  The [configuration reference] lists
the settings behind each check.

- Check local Markdown references, required files, and immutable remote action pins.
- Use Title Case for Markdown headings and inline code for case-sensitive identifiers.  The
  `docs-style` settings preserve release and SDK identifiers, the generated lesson name, and the
  lowercase spelling of npm.
- Keep link reference definitions together at the end of the document, sorted by destination and
  then by label.  Inline links remain supported.
- Check workflow contracts, privileged triggers, and the editor client's npm lock pairing.
- Compare runtime requirements with package metadata.  Verify the default interpreter, supported
  versions, Ruff target, and mypy target.
- Check annotations, parameter layout, documentation width, and NumPy-style contracts for the SDK,
  proof kernel, logic, diagnostics, inference, protocol, and selected release tools.  Strict mypy
  covers the same files.  Expand both lists together following the [Python guide].

## Make Target

Run `make guardrails` from the repository root to reproduce a failure without running the full
suite.  The [Makefile] puts `.venv/bin` first on `PATH`.  Keep the leading tab on the recipe line.

```makefile
guardrails:
	popo check-all --profile guardrails
```

## Pre-Commit Hook

The optional [pre-commit hook] runs on every commit.  This entry under `repo: local` passes no
filenames to Make, so a broken link in another document can block the commit.

```yaml
- id: popo
  name: Repository guardrails
  entry: make guardrails
  language: system
  pass_filenames: false
  always_run: true
```

After activating the [quality environment], run `pre-commit run popo --all-files` to exercise only
this hook.  If Make reports an error, look above it for Popo's diagnostic and the file or check that
failed.

## CI Step

The `guardrails` job in [CI] runs this step after setup.  The [PR checks] also run `make guardrails`
on both quality interpreters.

```yaml
- name: Run repository guardrails
  id: popo
  run: make guardrails
```

## Inspection and Results

To isolate a failure, run the relevant command in the [quality environment].

| Command | What to check |
| --- | --- |
| `popo explain --profile guardrails` | Confirm the configuration path and selected checks without running them. |
| `popo check-guardrail-parity` | Compare the Make recipe, hook, and CI step with the [configured entry points]. |
| `popo check-all --profile guardrails --format json` | Find the failed check and its diagnostics in the [JSON report]. |

For a Markdown anchor failure, compare the reported fragment with the target heading.  Check whether
the apparent heading is inside a fenced example.  A comment in a code block does not create a
section.  For moved example files, update the [example index] and any guides that link to them.  Try
the [first-check tutorial] to reproduce the failure in a temporary directory.  After updating the
link, run `make docs` and then `make guardrails`.

## Boundaries

The parity check reads the Makefile, hook configuration, and CI workflow without executing them.
Matching commands can still run in different environments, and a workflow condition can skip a job
entirely.  Run the [pre-commit hook] locally and check the job result for the proposed merge on
GitHub.  If a required result is missing, follow the [runbooks].

## Additional Checks

### Python Style

`make lint` applies Ruff's B, E, F, I, UP, and W rules.  Formatting targets 88 columns and single
quotes.  E501 is excluded because embedded MODEL programs and diagnostics can exceed the formatter
width.  Review changes to solver behavior separately from style fixes.

### Documentation and Workflows

Run `make docs` for Popo's Markdown checks and MODEL's tests for [file headers], contents labels,
and GitHub-generated titles.  Each local link in the opening contents list must match the visible
text and capitalization of its target heading.  For repeated headings, use the numbered anchor for
the intended occurrence and keep the number out of the label.  Links in later sections can use
descriptive text.

After `make setup`, run `make test-meta` to check GitFlow triggers, installation platforms, and
publisher permissions.  The tests read workflow YAML without running any steps.  They also apply
Popo's Title Case rules to release categories, issue form labels, and Markdown inside issue forms.
Runtime-only environments skip checks that need quality tools.

`make workflows` requires actionlint on PATH.  CI installs 1.7.12 for this step.  `make records`
uses MODEL's release checker because release candidates use `X.Y.Z-rc.N` and require both roadmap
and versioned notes.  See [release records].  Hosted rules and publisher bindings require separate
review.

## Updating Popo

Follow the [adoption playbook] to capture the current results before changing the pin.  To update
Popo, review the upstream change and edit the full Git revision in `tool.uv.sources`.  Run
`uv lock`, review the dependency diff, then run `make setup check`.  Compare a deliberately broken
link and a clean fixture in a disposable checkout before replacing any existing check.  Restore the
previous configuration and lock together if the change is incompatible.

[CI]: ../.github/workflows/ci.yml
[PR checks]: ../.github/workflows/pr.yml
[pre-commit hook]: ../.pre-commit-config.yaml
[Makefile]: ../Makefile
[example index]: ../examples/README.md
[pyproject.toml]: ../pyproject.toml
[configuration reference]: CONFIGURATION.md#check-selection
[configured entry points]: CONFIGURATION.md#guardrail-parity
[JSON report]: CONFIGURATION.md#output-and-explanation
[quality environment]: REPOSITORY_TOOLS.md
[file headers]: file-policies.md#markdown-headers-and-titles
[adoption playbook]: playbooks/adopt-popo.md
[Python guide]: python-style.md
[release records]: releases/README.md
[runbooks]: runbooks/README.md
[first-check tutorial]: tutorials/check-first-repository.md
