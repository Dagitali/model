<!--
change-impact-map.md
model/docs/architecture

Copyright © 2026 Dagitali LLC.  All rights reserved.

Tests and documentation affected by changes to each component.

Maintainer Notes
- Verify focused checks against the available Make targets.
-->

# Change-Impact Map

Run `make check` for the shared baseline.  Use these additional checks to investigate failures or
validate work outside the Python suite.  Run commands after activating the development environment.

| Change | Focused check | Review alongside the code |
| --- | --- | --- |
| Parsing and diagnostics | `python -m unittest tests.test_release tests.test_native` | [Specification](../../spec/SPEC.md) and grammar fixtures |
| Proofs and verdicts | `model prove examples/standard.model` and the standalone kernel command in [design](../../DESIGN.md) | [Proofs](../../PROOFS.md) and regression cases |
| Import and package resolution | `python -m unittest tests.test_packages` and `model sync projects/lesson --frozen --offline` | [Packages](../../PACKAGES.md) and lesson locks |
| SDK v1 | `python tools/conformance.py` and `node sdk/node/test.mjs` | [SDK](../../SDK.md) and compatibility cases |
| Editor and language server | `python -m unittest tests.test_editor` and the [client checks](../../DEVELOPMENT.md#language-server-and-client) | [Editor](../../EDITOR.md) and generated bundle |
| Packaging and versioning | `make check-release` including the isolated typed client | [Release records](../releases/README.md) and [publishing](../publishing.md) |
| Markdown guides and examples | `make docs` and the affected example commands | [File policies](../file-policies.md) and [documentation index](../README.md) |
| GitHub automation | `make workflows` and `make test-meta` | [Workflow guide](../../CI-CD-WORKFLOWS.md) and job permissions |
