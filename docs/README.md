<!--
README.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Navigation for users, contributors, and release maintainers.

Maintainer Notes
- Keep the topic indexes tied to maintained directories in this checkout.
- Update links when guides move or new entry points become available.
- Link to canonical guidance rather than maintaining duplicate policies.
-->

# Documentation

- [Document Scope](#document-scope)
- [Start Here](#start-here)
- [Validate Documentation](#validate-documentation)
- [Guides](#guides)
- [Topic Indexes](#topic-indexes)
- [Related Repository Documents](#related-repository-documents)

## Document Scope

The [language specification] defines the supported dialects.  Historical guides retain the version
in which an example appeared.  Check the [compatibility policy] before changing an ontology header.

## Start Here

| Goal | Guides |
| --- | --- |
| Run the first example | [Quickstart], [manual], [REPL] |
| Learn by doing | [Tutorials], [configuration] |
| Write an ontology | [Language], [specification][language specification], [modules], [packages] |
| Interpret a result | [Semantics], [proofs], [reasoning], [search] |
| Explore a domain | [Mathematics], [sciences], [database], [documents] |
| Integrate MODEL | [SDK], [editor], [interoperability] |
| Use the Python package | [Public API], [source inventory] |
| Get help | [Support], [security] |

## Validate Documentation

From the repository root, run the following commands with Python 3.13 or 3.14.

```sh
make setup
make docs
```

See [file policies] for header conventions and [guardrails] for Title Case, local anchors and
contents labels.  The [first repository tutorial] shows how to reproduce and fix a broken anchor in
a temporary guide.

## Guides

| Goal | Guides |
| --- | --- |
| Change the implementation | [Architecture], [development], [tools], [guardrails] |
| Upgrade Popo | [Adoption playbook], [configuration] |
| Prepare a change | [Contributing], [engineering], [playbooks] |
| Review code | [Python style], [file policies], [coverage] |
| Check release readiness | [Release contracts], [repository safety], [hosted settings] |
| Review delivery | [Workflows], [runbooks], [releases], [PyPI publication guide] |

## Topic Indexes

| Index | What You Can Find |
| --- | --- |
| [Tutorials] | A first proof, package imports, interactive proof construction and Markdown checks |
| [Examples] | Runnable files, expected verdicts and an example that returns `UNKNOWN` |
| [Public API] | SDK operations, typed clients and lower-level Python interfaces |
| [Architecture] | Component ownership and a path for tracing editor issues |
| [Tests Overview] | Suite selection, shared fixtures and installed-client checks |
| [Playbooks] | Steps for changing language features, runtime dependencies and Popo guardrails |
| [Runbooks] | Recovery procedures for failed checks and interrupted publication |
| [Releases] | Versioned notes and the release checklist |

## Related Repository Documents

- [Design decisions] and [change-impact map]
- [Changelog], [roadmap] and [candidate report]
- [Agent instructions] and [code of conduct]
- [MIT License]

[Agent instructions]: ../AGENTS.md
[Changelog]: ../CHANGELOG.md
[Workflows]: ../CI-CD-WORKFLOWS.md
[code of conduct]: ../CODE_OF_CONDUCT.md
[compatibility policy]: ../COMPATIBILITY.md
[Contributing]: ../CONTRIBUTING.md
[database]: ../DATABASE.md
[Design decisions]: ../DESIGN.md
[development]: ../DEVELOPMENT.md
[documents]: ../DOCUMENTS.md
[editor]: ../EDITOR.md
[interoperability]: ../INTEROPERABILITY.md
[Language]: ../LANGUAGE.md
[MIT License]: ../LICENSE
[manual]: ../MANUAL.md
[Mathematics]: ../MATHEMATICS.md
[modules]: ../MODULES.md
[packages]: ../PACKAGES.md
[proofs]: ../PROOFS.md
[Quickstart]: ../README.md#quickstart
[reasoning]: ../REASONING.md
[candidate report]: ../RELEASE.md
[REPL]: ../REPL.md
[roadmap]: ../ROADMAP.md
[sciences]: ../SCIENCES.md
[SDK]: ../SDK.md
[search]: ../SEARCH.md
[security]: ../SECURITY.md
[Semantics]: ../SEMANTICS.md
[Support]: ../SUPPORT.md
[Examples]: ../examples/README.md
[language specification]: ../spec/SPEC.md
[Tests Overview]: ../tests/README.md
[configuration]: CONFIGURATION.md
[tools]: REPOSITORY_TOOLS.md
[Public API]: api/README.md
[Architecture]: architecture/README.md
[change-impact map]: architecture/change-impact-map.md
[coverage]: coverage-summaries.md
[engineering]: engineering.md
[file policies]: file-policies.md
[guardrails]: guardrails.md
[hosted settings]: hosted-audit.md
[playbooks]: playbooks/README.md
[Adoption playbook]: playbooks/adopt-popo.md
[PyPI publication guide]: publishing.md
[Python style]: python-style.md
[Release contracts]: release-contracts.md
[releases]: releases/README.md
[repository safety]: repository-safety.md
[runbooks]: runbooks/README.md
[source inventory]: source-inventory.md
[Tutorials]: tutorials/README.md
[first repository tutorial]: tutorials/check-first-repository.md
