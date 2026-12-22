<!--
adopt-popo.md
model/docs/playbooks

Copyright © 2026 Dagitali LLC.  All rights reserved.

Adoption and upgrade checks for MODEL's shared Popo guardrails.

Maintainer Notes
- Preserve MODEL-specific checks until equivalent behavior is demonstrated.
- Keep the selected profile aligned with Make, Git hooks and CI.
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
| Replace a local check | Identify which inputs, failure cases and callers depend on its current behavior. |

## Prepare the Consumer

Follow the [development setup] from the MODEL root with Python 3.13 or 3.14.  Run `make setup`.
Activate the environment using the [repository tools guide].  Popo belongs to the quality group.
Keep the runtime dependency list and Python 3.10 support independent of the checker.

## Capture the Existing Baseline

Run these checks before editing the configuration.  Record the commit, Popo version, exit statuses
and any existing failures.

```sh
git rev-parse HEAD
popo --version
make docs
make guardrails
```

For Markdown changes, repeat the [first-check tutorial] with both versions.  The valid example must
pass and the broken link must identify the correct source line and missing anchor.

## Integrate and Validate

For an upgrade, change the full Git revision in `tool.uv.sources`, run `uv lock` and review the
[lockfile] diff.  For a policy change, review the [check selection] and the corresponding settings.
Run `make setup` again, then repeat the baseline checks and run `make check`.

If a caller changes, compare the [Make target], [pre-commit hook] and [CI step].  Check the
[PR workflow] as well.  A passing local command only covers the profile and files it inspected.

## Retain Migration Safeguards

Keep the [documentation tests] for header paths, contents labels and GitHub-generated headings.  The
[release policy] also checks candidate versions, dated entries, release notes and the roadmap.
Verify these cases before removing any local check.  If an upgrade fails, restore the previous pin
and lockfile together, reinstall with `make setup` and repeat the baseline.

## Feed Evidence Back

In the review, include a minimal example, the expected and observed results, and any intentional
differences.  Remove private paths, credentials and project data.  Follow the [security policy] for
sensitive findings.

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
[first-check tutorial]: ../tutorials/check-first-repository.md
