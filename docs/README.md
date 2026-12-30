<!--
README.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Navigation for maintained user, contributor, and release documentation.

Maintainer Notes
- Link to canonical guidance rather than maintaining duplicate policies.
- Update topic indexes and links when maintained guides move or new entry points appear.
-->

# Documentation

Use this directory for maintained guides and reference material.  The [manual] and
[language specification] cover the language itself.  Repository governance stays at the root or
under `.github/` so contributors and GitHub can find it in the usual locations.

- [Document Scope](#document-scope)
- [Start Here](#start-here)
- [Validate Documentation](#validate-documentation)
- [Guides](#guides)
- [Topic Indexes](#topic-indexes)
- [Related Repository Documents](#related-repository-documents)

## Document Scope

The [language specification] defines MODEL syntax and semantics.  Keep the source headers shown in
examples.  Check the [compatibility policy] before changing an ontology header.

## Start Here

| Goal | Guides |
| --- | --- |
| Run the first example | [Quickstart], [manual], [REPL] |
| Compare languages | [Prolog, SQL, Lean, and MODEL] |
| Learn by doing | [Tutorials], [worked examples], [Examples] |
| Configure an ontology project or editor | [Configuration reference] |
| Write an ontology | [Language], [specification][language specification], [modules], [packages] |
| Check an argument, generate a truth table, or prove a quantified claim | [Logic], [worked examples] |
| Define terms or find a standard declaration | [Ontology dictionaries], [standard dictionary lookup], [REPL] |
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

`make docs-markdown` runs Popo's Markdown checks, including local links and anchors.  `make docs`
also checks file headers, Title Case, contents labels, release indexes, and the module inventories.
Review external links and verify examples separately.  See [file policies] for header conventions
and [guardrails] for the checks MODEL adds to Popo.  The [first repository tutorial] shows how to
reproduce and fix a broken anchor in a temporary guide.

## Guides

The [engineering guidance] index pairs shared Dagitali procedures with MODEL’s local policies.

| Goal | Guides |
| --- | --- |
| Change the implementation | [Architecture], [development], [tools], [guardrails] |
| Upgrade Popo | [Adoption playbook], [Configuration reference] |
| Set up a checkout | [Developer onboarding], [development], [tools] |
| Work with a coding agent | [Agent instructions], [agent workflow], [task templates] |
| Prepare a change | [Contributing], [Change management], [playbooks] |
| Change a public interface | [Interface evolution], [compatibility policy], [Public API] |
| Choose tests for a change | [Testing guide], [Change-impact map], [Tests Overview] |
| Generate a source inventory for a commit | [Inventory commands] |
| Document a technical claim | [Evidence inventory template], [source inventory] |
| Review code | [Python style], [file policies], [coverage] |
| Check release readiness | [Release contracts], [repository safety], [hosted settings] |
| Investigate a missing CI check | [Workflows], [Required-check runbook] |
| Change required checks | [Update required checks], [hosted settings] |
| Prepare a release | [Release playbook], [Releases], [Release checklist], [PyPI publication guide] |
| Investigate a CI failure | [Incident response], [Runbooks] |
| Recover from a failed publication | [Publication runbook], [Retry instructions] |

## Topic Indexes

| Index | What You Can Find |
| --- | --- |
| [Tutorials] | A first proof, package imports, interactive proof construction, and Markdown checks |
| [Examples] | Runnable files, expected verdicts, and an example that returns `UNKNOWN` |
| [Public API] | SDK operations, typed clients, and lower-level Python interfaces |
| [Architecture] | Component ownership and a path for tracing editor issues |
| [Tests Overview] | Suite selection, shared fixtures, and installed-client checks |
| [Development documentation] | Shared Dagitali development practices and onboarding |
| [Playbooks] | Steps for changing language features, runtime dependencies, and Popo guardrails |
| [Runbooks] | Recovery procedures for failed checks and interrupted publication |
| [Releases] | Versioned notes and the release checklist |

## Related Repository Documents

- [Design decisions] and [Change-impact map]
- [Changelog], [roadmap], and [release report]
- [Agent instructions] and [Code of Conduct]
- [MIT License]

[Agent instructions]: ../AGENTS.md
[Changelog]: ../CHANGELOG.md
[Workflows]: ../CI-CD-WORKFLOWS.md
[Code of Conduct]: ../CODE_OF_CONDUCT.md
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
[Logic]: ../LOGIC.md
[manual]: ../MANUAL.md
[Mathematics]: ../MATHEMATICS.md
[modules]: ../MODULES.md
[Ontology dictionaries]: ../NATURAL_LANGUAGE.md#ontology-dictionaries
[standard dictionary lookup]: ../NATURAL_LANGUAGE.md#search-the-standard-library
[packages]: ../PACKAGES.md
[proofs]: ../PROOFS.md
[Quickstart]: ../README.md#quickstart
[reasoning]: ../REASONING.md
[release report]: ../RELEASE.md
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
[Configuration reference]: CONFIGURATION.md
[tools]: REPOSITORY_TOOLS.md
[Public API]: api/README.md
[Architecture]: architecture/README.md
[Change-impact map]: architecture/change-impact-map.md
[coverage]: coverage-summaries.md
[engineering guidance]: engineering.md
[file policies]: file-policies.md
[guardrails]: guardrails.md
[hosted settings]: hosted-audit.md
[Development documentation]: https://github.com/Dagitali/engineering/blob/main/development/README.md
[agent workflow]: https://github.com/Dagitali/engineering/blob/main/development/agent-assisted-workflow.md
[Developer onboarding]: https://github.com/Dagitali/engineering/blob/main/development/onboarding.md
[Interface evolution]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
[Change management]: https://github.com/Dagitali/engineering/blob/main/playbooks/change-management.md
[Release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[Incident response]: https://github.com/Dagitali/engineering/blob/main/runbooks/repository-ci-incident.md
[Update required checks]: https://github.com/Dagitali/engineering/blob/main/runbooks/update-required-checks.md
[task templates]: https://github.com/Dagitali/engineering/blob/main/templates/development-task.md
[Evidence inventory template]: https://github.com/Dagitali/engineering/blob/main/templates/evidence-inventory.md
[Testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
[Prolog, SQL, Lean, and MODEL]: language-comparison.md
[playbooks]: playbooks/README.md
[Adoption playbook]: playbooks/adopt-popo.md
[PyPI publication guide]: publishing.md
[Retry instructions]: publishing.md#retrying-a-delivery-job
[Python style]: python-style.md
[Release contracts]: release-contracts.md
[releases]: releases/README.md
[Release checklist]: releases/README.md#release-checklist
[repository safety]: repository-safety.md
[runbooks]: runbooks/README.md
[Publication runbook]: runbooks/README.md#a-publication-fails
[Required-check runbook]: runbooks/README.md#a-required-check-is-missing
[source inventory]: source-inventory.md
[Inventory commands]: source-inventory.md#invocation
[Tutorials]: tutorials/README.md
[first repository tutorial]: tutorials/check-first-repository.md
[worked examples]: worked-examples.md
