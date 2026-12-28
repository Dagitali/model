<!--
README.md
model/docs/runbooks

Copyright © 2026 Dagitali LLC.  All rights reserved.

Navigation for CI and delivery diagnosis and recovery.

Maintainer Notes
- Distinguish verification from externally authorized recovery actions.
- Never include credentials or confidential incident evidence.
- Verify recovery steps against workflow gates before retrying a publication.
-->

# Runbooks

For a CI or delivery failure, record the revision, workflow run, and attempt before retrying a job.
Keep credentials and private logs out of shared reports.  Use the [incident response guide] for
failures that span multiple jobs or repositories.

- [A Repository Check Fails](#a-repository-check-fails)
- [A Required Check Is Missing](#a-required-check-is-missing)
- [A Publication Fails](#a-publication-fails)

## A Repository Check Fails

Run `make setup` at the failing revision and reproduce the failure with the corresponding [target].
Use the [guardrails guide] to isolate the failing check.  If the failure began after a Popo upgrade,
compare the profile and diagnostics with the [recorded baseline].

| Symptom | What to compare |
| --- | --- |
| Missing Markdown anchor | The fragment at the reported line and the heading in the destination file, outside code fences |
| Guardrail parity failure | The Make recipe, hook ID, CI job, and step ID |
| Python policy failure | The workflow matrix, interpreter file, and tool targets |
| Release record mismatch | The project version, changelog, roadmap, and [release records] |

If `make docs` passes but the commit hook fails, compare the working tree with the proposed commit.
Pre-commit temporarily hides unstaged changes to tracked files.  Run these commands in the activated
environment with the Markdown changes staged.

```sh
git status --short
git diff --cached --stat
git diff -- pyproject.toml uv.lock sdk/node/package.json editors/vscode/package.json
pre-commit run make-docs
```

If the release check names an older version, compare `git show :pyproject.toml` with the newest
dated note.  Stage the release files together as described in the [release checklist].  If the
failure concerns reference order, sort by destination first, then by label, both case-sensitive.
Stage the corrected definitions before repeating the hook.

Rerun the focused check, then `make check`.  Confirm the affected job passes on the corrected
revision before closing the incident.

## A Required Check Is Missing

Check [PR routing] for the target branch.  Compare the event, base branch, and commit with the
[workflow map].  For a queued change, look for the merge group run as well as the pull request run.
If the job ran under a different name, compare its reported name with the required check in the
[hosted settings audit].  Follow the [required-check procedure] before changing any branch rule.

## A Publication Fails

Record the run ID, commit, tag, destination, artifact names, and checksums.  Check the
[publishing route] and whether the destination already has that version.  Stop if artifacts or
digests disagree.  Preserve evidence without credentials and escalate to a maintainer before
retrying.  Never move a release tag or replace a published artifact to repair an inconsistent
release.  Prepare a reviewed corrective version when necessary.

Use the [retry instructions] to distinguish a failed upload from a failed verification step.  Check
the [release records] for the version and revision under review.  Use the [release checklist] to
verify the records before resuming release preparation.  The [release playbook] covers the remaining
validation and closeout steps.

[workflow map]: ../../CI-CD-WORKFLOWS.md#required-checks-and-local-validation
[PR routing]: ../../CONTRIBUTING.md#protected-branches-and-pr-routing
[target]: ../REPOSITORY_TOOLS.md
[guardrails guide]: ../guardrails.md#inspection-and-results
[hosted settings audit]: ../hosted-audit.md
[recorded baseline]: ../playbooks/adopt-popo.md#capture-the-existing-baseline
[publishing route]: ../publishing.md
[retry instructions]: ../publishing.md#retrying-a-delivery-job
[release records]: ../releases/README.md
[release checklist]: ../releases/README.md#release-checklist
[Release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[incident response guide]: https://github.com/Dagitali/engineering/blob/main/runbooks/repository-ci-incident.md
[required-check procedure]: https://github.com/Dagitali/engineering/blob/main/runbooks/update-required-checks.md
