<!--
repository-safety.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Read-only workflow and npm checks for the MODEL repository.

Maintainer Notes
- Keep workflow patterns and npm paths aligned with pyproject.toml.
- Describe only the safeguards enforced by the configured checks.
- Identify hosted controls that require review outside the checkout.
- Do not describe static checks as a sandbox or complete dependency audit.
-->

# Repository Safety

- [Configuration](#configuration)
- [Workflow Trust Boundaries](#workflow-trust-boundaries)
- [Public History Checklist](#public-history-checklist)
- [npm Consistency](#npm-consistency)

## Configuration

The [guardrails profile] includes `check-repository-safety`.  To run just this check, activate the
[quality environment] and run the following command from the repository root.

```sh
popo check-repository-safety --root .
```

Popo reads local files without running workflows, installing packages, or changing settings.  Run
`make guardrails` to include remote action pins and the other checks in the [guardrails guide].  See
[automation contracts] for workflow syntax checks.

The safety settings in [pyproject.toml] select the workflows and pair the editor [client manifest]
with its [lockfile].

```toml
[tool.popo.safety]
workflow-globs = [".github/workflows/*.yml"]
npm-pairs = [{manifest = "tools/client/package.json", lockfile = "tools/client/package-lock.json"}]
```

Each workflow pattern must match at least one file.  If you add a workflow with the `.yaml`
extension, add a matching pattern.  Paths must stay inside the repository even after resolving
symlinks.

## Workflow Trust Boundaries

Popo rejects `pull_request_target` and `workflow_run` by default.  MODEL declares no exceptions.
When reviewing a trigger change, check which revision the job checks out, who controls its
artifacts, and which secrets the job can access.

Review every permission change and the code behind a new action revision.  Keep publisher
credentials out of PR jobs.  Compare changes to the [delivery workflow] with the
[publisher environments].

Use disposable directories for installation tests and keep user projects separate from test data.
SDK file requests can read local files.  Give adapters only inputs approved for that provider.
Follow [private reporting] for sensitive findings and the [hosted settings review] for checks
outside this checkout.

## Public History Checklist

Review the [visibility guidance] and work from a private, up-to-date clone with all branches and
tags available.  A clean checkout covers only one revision.

1. Inventory local and remote-tracking branches and tags with `git branch -a` and `git tag --list`.
   Review commit messages, author metadata, historical files, and release snapshots for private
   information and obsolete release labels.  Check binary fixtures and packaged examples separately.
2. With Gitleaks 8.30.1 on PATH, run `make audit-secrets` in a trusted checkout.  It scans the
   staged diff first, then Git history across local refs, including merge diffs.  Both commands
   redact matches.  Review unstaged and untracked files separately.  Keep reports private and revoke
   or rotate exposed credentials before coordinating cleanup.  Ignore rules only affect untracked
   files.  A later deletion leaves earlier revisions intact.
3. Review issues, pull requests, attachments, Actions logs, artifacts, and release assets
   separately.  Confirm what can become visible outside the repository.  Obtain maintainer approval
   before changing history, deleting records, or switching visibility.
4. Complete the [hosted settings review] and record any controls that require another check
   immediately after the visibility change.

## npm Consistency

Popo accepts npm lockfile versions 2 and 3.  MODEL uses version 3.  Compare the [client manifest]
with the root entry (`packages[""]`) in the [lockfile].  Popo checks `name`, `version`,
`dependencies`, `devDependencies`, and `optionalDependencies`.

MODEL uses caret ranges for `esbuild` and `vscode-languageclient`.  The range text must agree in
both files.  For an exact pin, Popo also checks the version in the top-level `node_modules` entry.

If Popo reports `root dependencies differs`, compare the two `dependencies` objects to find the
changed package.  The diagnostic names the file pair and dependency group.

Popo does not resolve ranges or install dependencies.  Follow the [client checks] to run
`npm ci --ignore-scripts`, rebuild the bundle, and exercise it against the language server.

[delivery workflow]: ../.github/workflows/cd.yml
[client checks]: ../DEVELOPMENT.md#language-server-and-client
[automation contracts]: ../README.md#automation-contracts
[private reporting]: ../SECURITY.md
[pyproject.toml]: ../pyproject.toml
[lockfile]: ../tools/client/package-lock.json
[client manifest]: ../tools/client/package.json
[guardrails profile]: CONFIGURATION.md#check-selection
[quality environment]: REPOSITORY_TOOLS.md
[guardrails guide]: guardrails.md
[hosted settings review]: hosted-audit.md
[visibility guidance]: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/setting-repository-visibility
[publisher environments]: publishing.md#configure-github
