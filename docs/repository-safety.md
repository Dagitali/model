<!--
repository-safety.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Repository safety checks and their scope.

Maintainer Notes
- Describe only the safeguards enforced by the configured checks.
- Identify hosted controls that require review outside the checkout.
-->

# Repository Safety

- [Configuration](#configuration)
- [Workflow Trust Boundaries](#workflow-trust-boundaries)
- [`npm` Consistency](#npm-consistency)

## Configuration

Run `make guardrails` to check workflow triggers, remote action pins, dependency declarations and
the editor client lockfile.  The `tool.popo.safety` table in [pyproject.toml] selects the workflow
files and the client manifest and lockfile pair.  The [guardrails guide] describes the other checks
in the profile.

## Workflow Trust Boundaries

Review every permission change and the code behind a new action revision.  Keep publisher
credentials out of PR jobs.  Compare changes to the [delivery workflow] with the
[publisher environments].

Use disposable directories for installation tests and keep user projects separate from test data.
SDK file requests can read local files.  Give adapters only inputs approved for that provider.
Follow [private reporting] for sensitive findings and the [hosted settings review] for checks
outside this checkout.

## `npm` Consistency

Popo compares the [client manifest] with the root package in the [lockfile].  It also checks exact
dependency pins against the locked top-level versions.  To test installation and the bundled client,
follow the [client checks].

[delivery workflow]: ../.github/workflows/cd.yml
[client checks]: ../DEVELOPMENT.md#language-server-and-client
[private reporting]: ../SECURITY.md
[pyproject.toml]: ../pyproject.toml
[lockfile]: ../tools/client/package-lock.json
[client manifest]: ../tools/client/package.json
[guardrails guide]: guardrails.md
[hosted settings review]: hosted-audit.md
[publisher environments]: publishing.md#configure-github
