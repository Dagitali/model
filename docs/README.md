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
- [Domain and Subsystem Guides](#domain-and-subsystem-guides)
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
| Inspect syntax and run built-in examples offline | [Offline inspection], [semantic queries] |
| Compare scripted and participant trials | [Audience benchmark] |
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

## Domain and Subsystem Guides

Run checkout commands from the repository root.  Start with these guides for topics that span
multiple Python subpackages.

| Topic | Guides |
| --- | --- |
| API | [Public API], [SDK and audience benchmarks] |

The following guides mirror the Python subpackages.  For controlled English and Spanish, see
`natural_language`.  The `language` package handles native MODEL source files.

| Python subpackage | Guides |
| --- | --- |
| `analogy` | [Analogy] |
| `cli` | [Command dispatch] |
| `discovery` | [Discovery], [Learning] |
| `distribution` | [Packages] |
| `documents` | [Documents] |
| `editor` | [Editor] |
| `interactive` | [REPL], [Proof construction], [Explorer] |
| `interop` | [Interoperability], [Lean interchange] |
| `language` | [Language], [modules], [Period-terminated statements] |
| `logic` | [Logic], [Advanced logic prototypes], [Knowledge and belief], [Fuzzy logic], [Modal logic], [Proofs], [Reasoning profiles], [search], [Time and context] |
| `math` | [Mathematics], [Algebra], [Category theory], [Induction], [Information theory], [Probability], [Causal inference] |
| `natural_language` | [Controlled language], [Advanced English], [Semantics] |
| `ontology` | [Classes and properties] |
| `presentation` | [Presenting evidence] |
| `reasoning` | [reasoning] |
| `runtime` | [Program execution] |
| `science` | [Sciences], [Astronomy], [Biology], [Chemistry], [Geology], [Meteorology], [Physics], [SI units] |
| `sdk` | [SDK request handling] |
| `storage` | [Database] |
| `tech` | [Computer science] |
| `verification` | [Certificate verification] |

## Validate Documentation

From the repository root, run the following commands with Python 3.13 or 3.14.

```sh
make setup
make docs
```

`make docs-markdown` runs Popo's Markdown checks, including local links and anchors.  `make docs`
also checks file headers, Title Case, contents labels, release indexes, and the inventories of root
documents, guides, and Python modules.  It runs complete MODEL examples and checks Python, JSON, and
TOML syntax.  Use `make check-release` to compare the source archive with the checkout.  Verify
external links, shell commands, and expected output separately.  See [file policies] for conventions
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
| [Architecture] | Component ownership, [core package boundaries], the [execution baseline], and a path for tracing editor issues |
| [Tests Overview] | Suite selection, shared fixtures, and installed-client checks |
| [Development documentation] | Shared Dagitali development practices and onboarding |
| [Playbooks] | Steps for changing language features, runtime dependencies, and Popo guardrails |
| [Runbooks] | Recovery procedures for failed checks and interrupted publication |
| [Releases] | Versioned notes and the release checklist |

## Related Repository Documents

- [Architecture overview], [Design decisions], and [Change-impact map]
- [Changelog], [roadmap], and [release report]
- [Agent instructions] and [Code of Conduct]
- [MIT License]

[Agent instructions]: ../AGENTS.md
[Architecture overview]: ../ARCHITECTURE.md
[Changelog]: ../CHANGELOG.md
[Workflows]: ../CI-CD-WORKFLOWS.md
[Code of Conduct]: ../CODE_OF_CONDUCT.md
[compatibility policy]: ../COMPATIBILITY.md
[Contributing]: ../CONTRIBUTING.md
[Design decisions]: ../DESIGN.md
[semantic queries]: ../DESIGN.md#semantic-introspection
[development]: ../DEVELOPMENT.md
[MIT License]: ../LICENSE
[manual]: ../MANUAL.md
[Offline inspection]: ../MANUAL.md#inspect-reasoning-offline
[Quickstart]: ../README.md#quickstart
[release report]: ../RELEASE.md
[roadmap]: ../ROADMAP.md
[SDK]: ../SDK.md
[security]: ../SECURITY.md
[Support]: ../SUPPORT.md
[Examples]: ../examples/README.md
[language specification]: ../spec/SPEC.md
[Tests Overview]: ../tests/README.md
[Configuration reference]: CONFIGURATION.md
[tools]: REPOSITORY_TOOLS.md
[Analogy]: analogy/README.md
[Public API]: api/README.md
[SDK and audience benchmarks]: api/benchmarks.md
[Audience benchmark]: api/benchmarks.md#audience-benchmark
[Architecture]: architecture/README.md
[Change-impact map]: architecture/change-impact-map.md
[core package boundaries]: architecture/core-boundaries.md
[execution baseline]: architecture/execution-dependencies.md
[Command dispatch]: cli/README.md
[coverage]: coverage-summaries.md
[Discovery]: discovery/README.md
[Learning]: discovery/learning.md
[packages]: distribution/README.md
[documents]: documents/README.md
[editor]: editor/README.md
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
[Proof construction]: interactive/construction.md
[Explorer]: interactive/explorer.md
[REPL]: interactive/repl.md
[interoperability]: interop/README.md
[Lean interchange]: interop/lean.md
[Prolog, SQL, Lean, and MODEL]: language-comparison.md
[Language]: language/README.md
[Period-terminated statements]: language/legacy.md
[modules]: language/modules.md
[Logic]: logic/README.md
[Advanced logic prototypes]: logic/advanced.md
[Knowledge and belief]: logic/agents.md
[Fuzzy logic]: logic/fuzzy.md
[Modal logic]: logic/modal.md
[proofs]: logic/proofs.md
[Reasoning profiles]: logic/reasoning.md
[search]: logic/search.md
[Time and context]: logic/temporal.md
[Mathematics]: math/README.md
[Algebra]: math/algebra.md
[Category theory]: math/category.md
[Causal inference]: math/causal.md
[Induction]: math/induction.md
[Information theory]: math/information.md
[Probability]: math/probability.md
[Controlled language]: natural-language/README.md
[Ontology dictionaries]: natural-language/README.md#ontology-dictionaries
[standard dictionary lookup]: natural-language/README.md#search-the-standard-library
[Advanced English]: natural-language/advanced.md
[Semantics]: natural-language/semantics.md
[Classes and properties]: ontology/concepts.md
[playbooks]: playbooks/README.md
[Adoption playbook]: playbooks/adopt-popo.md
[Presenting evidence]: presentation/README.md
[PyPI publication guide]: publishing.md
[Retry instructions]: publishing.md#retrying-a-delivery-job
[Python style]: python-style.md
[reasoning]: reasoning/README.md
[Release contracts]: release-contracts.md
[releases]: releases/README.md
[Release checklist]: releases/README.md#release-checklist
[repository safety]: repository-safety.md
[runbooks]: runbooks/README.md
[Publication runbook]: runbooks/README.md#a-publication-fails
[Required-check runbook]: runbooks/README.md#a-required-check-is-missing
[Program execution]: runtime/README.md
[sciences]: science/README.md
[Astronomy]: science/astronomy.md
[Biology]: science/biology.md
[Chemistry]: science/chemistry.md
[Geology]: science/geology.md
[Meteorology]: science/meteorology.md
[Physics]: science/physics.md
[SI units]: science/si.md
[SDK request handling]: sdk/README.md
[source inventory]: source-inventory.md
[Inventory commands]: source-inventory.md#invocation
[database]: storage/README.md
[Computer science]: tech/computer-science.md
[Tutorials]: tutorials/README.md
[first repository tutorial]: tutorials/check-first-repository.md
[Certificate verification]: verification/README.md
[worked examples]: worked-examples.md
