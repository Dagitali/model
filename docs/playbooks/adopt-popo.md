<!--
adopt-popo.md
model/docs/playbooks

Copyright © 2026 Dagitali LLC.  All rights reserved.

Adoption and upgrade checks for MODEL's shared Popo guardrails.

Maintainer Notes
- Preserve existing policy until behavioral differences are explicitly reviewed.
- Verify equivalent behavior before replacing MODEL-specific checks.
- Keep the selected profile aligned with Make, Git hooks, and CI.
- Verify the expected diagnostics against the first-check tutorial.
-->

# Adopt Popo in MODEL

Use this playbook when changing the pinned version of Popo or replacing a local check.  For a short
exercise in reading a diagnostic, try the [first-check tutorial].

- [Choose the Adoption Path](#choose-the-adoption-path)
- [Prepare the Consumer](#prepare-the-consumer)
- [Capture the Existing Baseline](#capture-the-existing-baseline)
- [Integrate and Validate](#integrate-and-validate)
- [Retain Migration Safeguards](#retain-migration-safeguards)
- [Feed Evidence Back](#feed-evidence-back)

## Choose the Adoption Path

| Change | Where to start |
| --- | --- |
| Upgrade Popo | Review the proposed Git revision and the checks currently selected in [pyproject.toml]. |
| Enable a check | Run it individually against MODEL and compare its findings with existing tests. |
| Replace a local check | Identify which inputs, failure cases, and callers depend on its current behavior. |

## Prepare the Consumer

Follow the [development setup] from the MODEL root with Python 3.13 or 3.14.  Run `make setup`.
Activate the environment using the [repository tools guide].  Popo belongs to the quality group.
Keep Popo in the quality group when updating the Python 3.13 runtime dependencies.

## Capture the Existing Baseline

Before editing the configuration, record the MODEL commit, interpreter, and Popo versions,
configuration source, selected checks, and exit statuses.  Note any local edits that affect the
inputs so you can repeat the comparison on the same files.

```sh
git rev-parse HEAD
python --version
popo --version
popo explain --profile guardrails
make docs
make guardrails
```

For each check being replaced, compare a valid input and a deliberately failing one.  For Markdown,
run the [first-check tutorial] with both versions of Popo.  Compare the following results.

| Tutorial step | Expected result |
| --- | --- |
| Check the original files | Exit status `0` |
| Rename both headings | Exit status `1` with two missing anchors in the report |
| Repair both links | Exit status `0` |

The failure should point to the links in `README.md` on lines 3 and 7, even though the second
heading is in `guide.md`.  If a finding disappears, check whether the selected files or settings
changed before treating it as a fix.

## Integrate and Validate

For an upgrade, change the full Git revision in `tool.uv.sources`, run `uv lock` and review the
[lockfile] diff.  For a policy change, review the [check selection] and the corresponding settings.
Run `make setup` again, then repeat the baseline checks, and run `make check`.

If a caller changes, compare the [Make target], [pre-commit hook], and [CI step].  Run
`popo check-guardrail-parity` to check their commands and `pre-commit run popo --all-files` to
exercise the hook.  Review the [PR workflow] separately.  If a required job changes names, follow
the [required-check runbook] to compare the reported result with GitHub’s branch rules.  See the
[required-check procedure] for coordinating a change to those rules.

## Retain Migration Safeguards

Keep the [documentation tests] for header paths, contents labels, and GitHub-generated headings.
The [release policy] also checks candidate versions, dated entries, release notes, and the roadmap.
Verify these cases before removing any local check.  If an upgrade fails, restore the previous pin
and lockfile together, reinstall with `make setup` and repeat the baseline.

## Feed Evidence Back

In the review, include a minimal example, the expected and observed results, and any intentional
differences.  Remove private paths, credentials, and project data.  Follow the [security policy] for
sensitive findings.

Use the [interface checklist] for proposed changes to Popo’s CLI or configuration.  Start with the
[repository runbook] for a failed check and the [incident response guide] for failures across
repositories.

[PR workflow]: ../../.github/workflows/pr.yml
[development setup]: ../../README.md#development
[security policy]: ../../SECURITY.md
[pyproject.toml]: ../../pyproject.toml
[documentation tests]: ../../tests/meta/repository/test_m_documentation.py
[release policy]: ../../tools/release_policy.py
[lockfile]: ../../uv.lock
[check selection]: ../CONFIGURATION.md#check-selection
[repository tools guide]: ../REPOSITORY_TOOLS.md
[CI step]: ../guardrails.md#ci-step
[Make target]: ../guardrails.md#make-target
[pre-commit hook]: ../guardrails.md#pre-commit-hook
[repository runbook]: ../runbooks/README.md#a-repository-check-fails
[required-check runbook]: ../runbooks/README.md#a-required-check-is-missing
[first-check tutorial]: ../tutorials/check-first-repository.md
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
[Incident response guide]: https://github.com/Dagitali/engineering/blob/main/runbooks/repository-ci-incident.md
[required-check procedure]: https://github.com/Dagitali/engineering/blob/main/runbooks/update-required-checks.md
