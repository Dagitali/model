<!--
repository-safety.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Repository safety checks and their scope.

Maintainer Notes
- Describe only the safeguards enforced by the configured checks.
- Identify hosted controls that require review outside the checkout.
- Do not describe static checks as a sandbox or complete dependency audit.
-->

# Repository Safety

- [Configuration](#configuration)
- [Workflow Trust Boundaries](#workflow-trust-boundaries)
- [npm Consistency](#npm-consistency)

## Configuration

Run `popo check-repository-safety --root .` from the repository root to check workflow triggers and
the editor client lockfile.  Run `make guardrails` to include remote action pins and the other
checks in the [guardrails guide].  See [automation contracts] for workflow syntax checks.

The `tool.popo.safety` table in [pyproject.toml] selects `.github/workflows/*.yml` and pairs the
[client manifest] with its [lockfile].  Each workflow pattern must match at least one file.  If a
workflow uses the `.yaml` extension, add a matching pattern to include it.

## Workflow Trust Boundaries

Popo rejects `pull_request_target` and `workflow_run` by default.  MODEL declares no exceptions.
When reviewing a trigger change, check which revision the job checks out, who controls its artifacts
and which secrets the job can access.

Review every permission change and the code behind a new action revision.  Keep publisher
credentials out of PR jobs.  Compare changes to the [delivery workflow] with the
[publisher environments].

Use disposable directories for installation tests and keep user projects separate from test data.
SDK file requests can read local files.  Give adapters only inputs approved for that provider.
Follow [private reporting] for sensitive findings and the [hosted settings review] for checks
outside this checkout.

## npm Consistency

Popo compares dependency declarations in the [client manifest] with the root package
(`packages[""]`) in the [lockfile].  MODEL uses caret ranges for `esbuild` and
`vscode-languageclient`.  The range text must agree in both files.  For an exact pin, Popo also
checks the locked top-level package version.

If Popo reports `root dependencies differs`, compare the two `dependencies` objects to find the
changed package.  The diagnostic names the file pair and dependency group.

Popo does not resolve ranges or install dependencies.  Follow the [client checks] to run
`npm ci --ignore-scripts`, rebuild the bundle and exercise it against the language server.

[delivery workflow]: ../.github/workflows/cd.yml
[client checks]: ../DEVELOPMENT.md#language-server-and-client
[automation contracts]: ../README.md#automation-contracts
[private reporting]: ../SECURITY.md
[pyproject.toml]: ../pyproject.toml
[lockfile]: ../tools/client/package-lock.json
[client manifest]: ../tools/client/package.json
[guardrails guide]: guardrails.md
[hosted settings review]: hosted-audit.md
[publisher environments]: publishing.md#configure-github
