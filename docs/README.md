<!--
README.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Navigation for users, contributors, and release maintainers.

Maintainer Notes
- Update links when guides move or new entry points become available.
-->

# Documentation

- [Document Scope](#document-scope)
- [Start Here](#start-here)
- [Validate Documentation](#validate-documentation)
- [Guides](#guides)
- [Related Repository Documents](#related-repository-documents)

## Document Scope

The [language specification](../spec/SPEC.md) defines the supported dialects.  Historical guides
retain the version in which an example appeared.  Check the
[compatibility policy](../COMPATIBILITY.md) before changing an ontology header.

## Start Here

| Goal | Guides |
| --- | --- |
| Run the first example | [Quickstart](../README.md#quickstart), [manual](../MANUAL.md), [REPL](../REPL.md) |
| Learn by doing | [Tutorials](tutorials/README.md), [configuration](CONFIGURATION.md) |
| Write an ontology | [Language](../LANGUAGE.md), [specification](../spec/SPEC.md), [modules](../MODULES.md), [packages](../PACKAGES.md) |
| Interpret a result | [Semantics](../SEMANTICS.md), [proofs](../PROOFS.md), [reasoning](../REASONING.md), [search](../SEARCH.md) |
| Explore a domain | [Mathematics](../MATHEMATICS.md), [sciences](../SCIENCES.md), [database](../DATABASE.md), [documents](../DOCUMENTS.md) |
| Integrate MODEL | [SDK](../SDK.md), [editor](../EDITOR.md), [interoperability](../INTEROPERABILITY.md) |
| Use the Python package | [Public API](api/README.md), [source inventory](source-inventory.md) |
| Get help | [Support](../SUPPORT.md), [security](../SECURITY.md) |

## Validate Documentation

From the repository root, run the following commands with Python 3.13 or 3.14.

```sh
make setup
make docs
```

See [file policies](file-policies.md) for header conventions and [guardrails](guardrails.md) for
Title Case, local anchors and contents labels.

## Guides

| Goal | Guides |
| --- | --- |
| Change the implementation | [Architecture](architecture/README.md), [development](../DEVELOPMENT.md), [tools](REPOSITORY_TOOLS.md), [guardrails](guardrails.md) |
| Prepare a change | [Contributing](../CONTRIBUTING.md), [engineering](engineering.md), [playbooks](playbooks/README.md) |
| Review code | [Python style](python-style.md), [file policies](file-policies.md), [coverage](coverage-summaries.md) |
| Check release readiness | [Release contracts](release-contracts.md), [repository safety](repository-safety.md), [hosted settings](hosted-audit.md) |
| Review delivery | [Workflows](../CI-CD-WORKFLOWS.md), [runbooks](runbooks/README.md), [releases](releases/README.md), [publishing](publishing.md) |

## Related Repository Documents

- [Design decisions](../DESIGN.md) and [change-impact map](architecture/change-impact-map.md)
- [Changelog](../CHANGELOG.md), [roadmap](../ROADMAP.md) and [candidate report](../RELEASE.md)
- [Agent instructions](../AGENTS.md) and [code of conduct](../CODE_OF_CONDUCT.md)
