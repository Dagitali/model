<!--
repository-safety.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Repository safety checks and their scope.

Maintainer Notes
- Describe only the safeguards enforced by the configured checks.
-->

# Repository Safety

The shared [guardrails](guardrails.md) inspect workflow triggers, remote action pins, dependency
declarations and the editor client lockfile.  Review every permission change and the code behind a
new action revision.  Keep publisher credentials out of PR jobs.

Use disposable directories for installation tests and keep user projects separate from test data.
SDK file requests can read local files.  Give adapters only inputs approved for that provider.
Follow [private reporting](../SECURITY.md) for sensitive findings and the
[hosted settings review](hosted-audit.md) for checks outside this checkout.
