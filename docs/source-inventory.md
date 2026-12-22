<!--
source-inventory.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Maintained sources, public contracts, and committed source inventories.

Maintainer Notes
- Keep source links and test commands aligned with component ownership.
- Distinguish tests against a checkout from tests against installed artifacts.
- Keep source-only evidence distinct from dependency SBOMs and release approval.
-->

# Source Inventory

Use the component map to choose tests for a change.  Use Popo to record the files and hashes for a
specific commit.

- [Maintained Sources](#maintained-sources)
- [Invocation](#invocation)
- [Revision and File Semantics](#revision-and-file-semantics)
- [Output Contracts](#output-contracts)
- [Errors and Limits](#errors-and-limits)
- [Consumer Adoption](#consumer-adoption)

## Maintained Sources

| Source | Maintained contract | Local evidence |
| --- | --- | --- |
| [Package exports] | Python helpers and session types | `make test-meta` |
| [SDK] and [wire protocol] | Four structured operations | `make test-integration` |
| [Language specification] | Syntax, semantics and compatibility | `make conformance` |
| [Proof kernel] | Standalone Horn replay | `python -IS modellang_core/kernel.py examples/proofs/squares.modelproof` |
| [Editor] and [Node client] | Editor integration and SDK transport | [Client checks] |
| [Release verification] | Packaged metadata and contents | `make check-release` |

Use the [change impact map] to select additional tests.

## Invocation

After [setting up the environment], run either command from the repository root.  Both print a JSON
document to standard output.  Inventory generation is separate from `make guardrails`.

```sh
popo source-inventory --revision HEAD --name MODEL
popo source-inventory --revision HEAD --name MODEL --format spdx
```

## Revision and File Semantics

Replace `HEAD` with a commit ID or tag to inspect a specific revision.  Popo reads committed Git
blobs, so even staged edits are absent until committed.  It records symlink targets as text and Git
LFS pointers as stored in Git.  It does not follow links or fetch LFS payloads.

## Output Contracts

| Format | Contents | Comparison |
| --- | --- | --- |
| Default JSON | Resolved commit ID and sorted paths with Git modes and SHA-256 hashes | Compare entire reports for the same name and commit. |
| SPDX 2.3 JSON | Source package, file relationships and checksums | Compare file entries.  The namespace and creation time vary between runs. |

## Errors and Limits

A missing revision, unavailable Git object or submodule entry prevents a complete inventory.  Check
the exit status before using redirected output.  The shell can create an empty file even when the
command fails.  Review paths and hashes before sharing a report.

## Consumer Adoption

For release review, use the commit that produced the artifacts.  A source inventory omits installed
dependencies and generated files outside that commit.  Follow the [release contracts] to verify the
built archives and test installed clients separately.

[Client checks]: ../DEVELOPMENT.md
[Editor]: ../editors/vscode/README.md
[Package exports]: ../modellang_core/__init__.py
[Proof kernel]: ../modellang_core/kernel.py
[wire protocol]: ../modellang_core/protocol.py
[SDK]: ../modellang_core/v1.py
[Node client]: ../sdk/node/README.md
[Language specification]: ../spec/SPEC.md
[Release verification]: ../tools/verify_release.py
[setting up the environment]: REPOSITORY_TOOLS.md
[change impact map]: architecture/change-impact-map.md
[release contracts]: release-contracts.md
