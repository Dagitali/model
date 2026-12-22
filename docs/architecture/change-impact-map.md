<!--
change-impact-map.md
model/docs/architecture

Copyright © 2026 Dagitali LLC.  All rights reserved.

Source, validation, and documentation ownership for scoped repository changes.

Maintainer Notes
- Review all affected interfaces when a change spans several components.
- Verify focused checks against the available Make targets.
- Keep source paths and commands synchronized with the checkout.
-->

# Change-Impact Map

Run `make check` for the shared baseline.  Use these additional checks to investigate failures or
validate work outside the Python suite.  Run commands after activating the development environment.

- [Changed Surfaces](#changed-surfaces)
- [Review Lenses](#review-lenses)
- [Boundary Rules](#boundary-rules)

## Changed Surfaces

| Change | Focused check | Review alongside the code |
| --- | --- | --- |
| Parsing and diagnostics | `python -m unittest tests.test_release tests.test_native` | [Specification] and grammar fixtures |
| Proofs and verdicts | `model prove examples/standard.model` and the standalone kernel command in [design] | [Proofs] and regression cases |
| Import and package resolution | `python -m unittest tests.test_packages` and `model sync projects/lesson --frozen --offline` | [Packages] and lesson locks |
| SDK v1 | `python tools/conformance.py` and `node sdk/node/test.mjs` | [SDK] and compatibility cases |
| Editor and language server | `python -m unittest tests.test_editor` and the [client checks] | [Editor] and generated bundle |
| Python exports and type hints | `make typecheck test-meta` and `make check-release` | [API guide] and [Python style] |
| Runtime dependencies | `make setup check` after refreshing the lock | [Dependency playbook] and [configuration reference] |
| Packaging and versioning | `make check-release` including the isolated typed client | [Release records] and [publishing] |
| Markdown guides and examples | `make docs` and the affected example commands | [File policies] and [documentation index] |
| GitHub automation | `make workflows` and `make test-meta` | [Workflow guide] and job permissions |

## Review Lenses

For parser changes, compare diagnostic locations as well as accepted syntax.  For reasoning changes,
exercise a proved claim, a counterexample and a case with insufficient evidence.  Compare SDK output
and CLI verdicts for the same input when a change affects both.

For delivery changes, check the triggering event, job permissions, selected version and artifact
hashes.  Verify hosted approvals separately using the [hosted settings audit].

## Boundary Rules

Keep the standalone proof kernel independent of the installed package.  Change editor sources before
rebuilding the bundle.  Preserve existing ontology headers during migration tests.  Follow the
[documentation synchronization guide] when updating public examples and release notes.

[Workflow guide]: ../../CI-CD-WORKFLOWS.md
[documentation synchronization guide]: ../../CONTRIBUTING.md#documentation-synchronization
[design]: ../../DESIGN.md
[client checks]: ../../DEVELOPMENT.md#language-server-and-client
[Editor]: ../../EDITOR.md
[Packages]: ../../PACKAGES.md
[Proofs]: ../../PROOFS.md
[SDK]: ../../SDK.md
[Specification]: ../../spec/SPEC.md
[configuration reference]: ../CONFIGURATION.md
[documentation index]: ../README.md
[API guide]: ../api/README.md
[File policies]: ../file-policies.md
[hosted settings audit]: ../hosted-audit.md
[Dependency playbook]: ../playbooks/README.md#update-a-runtime-dependency
[publishing]: ../publishing.md
[Python style]: ../python-style.md
[Release records]: ../releases/README.md
