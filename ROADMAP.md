<!--
ROADMAP.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Delivered milestones, planned releases, and evidence for future changes.

Maintainer Notes
- Keep current capabilities separate from planned work and publication evidence.
- Preserve milestone ordering and distinguish package versions from file headers.
- Link to detailed guidance rather than maintaining competing copies.
-->

# Roadmap

Release numbers identify the implementation.  Native files use their own language headers.  Upcoming
work is listed by scope until a release number is assigned.

When recording a delivered milestone, follow the [release record checklist].  Run `make records` to
compare the roadmap with the project version and changelog.

- [Current Foundations](#current-foundations)
- [Delivered Milestones](#delivered-milestones)
  - [Capability Guide](#capability-guide)
- [Planned Releases](#planned-releases)
- [Near-Term Review](#near-term-review)
- [Before Broader Publication](#before-broader-publication)
- [Future Opportunities](#future-opportunities)

## Current Foundations

The [science previews] are runnable examples.  The standard library now includes `std.si`,
`std.physics`, `std.chemistry`, `std.biology`, `std.geology`, `std.meteorology`, `std.astronomy`,
`std.computer_science`, and `std.category`.  The versioned SDK supports validation, ground
questions, propositional and closed first-order formulas, projected queries, and unified reasoning.
Lean and RDF exchange remain available.  The graph explorer displays relationships interactively.

## Delivered Milestones

These milestones track implementation.  See the [release record checklist] for publication checks.

| Version | Capability | Reference |
| --- | --- | --- |
| 0.0.0 | Initial release of the language tools, standard library, SDKs, and editor | [Initial release] |
| 0.1.0 | Typed Python package, Windows portability fixes, and expanded delivery checks | [First minor release] |
| 0.1.1 | Pytest migration, broader regression coverage, and installed package checks | [First patch release] |
| 0.1.2 | Shared request validation, isolated reasoning engines, and corrections to document and editor handling | [Second patch release] |
| 0.1.3 | Domain subpackages, mirrored test suites, updated documentation, and installed distribution checks. | [MODEL v0.1.3] |
| 0.1.4 | Consistent runtime versions, automated release preparation, and checks for drift across documentation and packages. | [MODEL v0.1.4] |
| 0.2.0 | Named propositions, deterministic truth tables, and explanations with inference steps or counterexamples. | [MODEL v0.2.0] |
| 0.2.1 | Updated GitHub Actions for Node.js setup, Python setup, and Python package publishing. | [MODEL v0.2.1] |
| 0.2.2 | Updated Commitizen, Ruff, and mypy pre-commit hooks and synchronized package versions. | [MODEL v0.2.2] |
| 0.2.3 | Rebuilt the editor extension with the updated language client and raised the minimum supported VS Code version to 1.91. | [MODEL v0.2.3] |
| 0.3.0 | Added typed predicate signatures, restricted quantifiers, unique existence, and countermodels.  Controlled English now recognizes adjectives, irregular plurals, and directed verbs. | [MODEL v0.3.0] |
| 0.3.1 | Grouped controlled-language translation and interactive tools into separate Python subpackages.  Public imports, CLI commands, and saved proofs remain compatible. | [MODEL v0.3.1] |
| 0.4.0 | Added ontology dictionaries with stable term IDs, multilingual labels, and conflict diagnostics.  Search standard terms and open their original declarations from the CLI or shell. | [MODEL v0.4.0] |
| 0.4.1 | Reorganized ontology, package management, and editor services into separate Python subpackages.  Public Python exports, CLI commands, and package locks remain compatible. | [MODEL v0.4.1] |
| 0.4.2 | Organized 28 guides by Python subpackage and added a single index for finding them.  Release checks now verify each guide’s location and contents in the source archive. | [MODEL v0.4.2] |
| 0.5.0 | Added distributed ontology dictionaries, publisher verification, and offline proof replay across independent sources.  Conflict reports distinguish empty classes from inconsistent premises. | [MODEL v0.5.0] |
| 0.5.1 | Reorganized storage, interoperability, document processing, and analogy while preserving public Python imports and CLI commands.  Analogy transfer now requires a target-only proof for every selected theorem. | [MODEL v0.5.1] |
| 0.5.2 | Moved eleven guides into topic folders and retired five forwarding pages.  The guide index and source archive checks now cover all 16 root Markdown files and 45 guides. | [MODEL v0.5.2] |
| 0.6.0 | Extended independent proof replay to selected natural deduction, resolution, equality, and finite set rules.  Defined reasoning profiles and documented four experimental logic fragments. | [MODEL v0.6.0] |
| 0.6.1 | Reorganized language and domain services, discovery, and proof verification while preserving public Python exports, CLI commands, and both certificate formats. | [MODEL v0.6.1] |
| 0.6.2 | Separated parsing, reasoning, and command dispatch while preserving SDK v1 responses, CLI exit codes, and proof evidence. | [MODEL v0.6.2] |
| 0.7.0 | Extended RDF vocabulary mappings and added typed imports for CSV, JSON, SQL, and SPARQL results with row and column citations. | [MODEL v0.7.0] |
| 0.7.1 | Separated program execution from evidence formatting and shared exact calculations between probability and information theory. | [MODEL v0.7.1] |
| 0.7.2 | Fixed SDK comparisons in automated distribution checks and exposed errors from failed SDK processes. | [MODEL v0.7.2] |
| 0.7.3 | Patched minimatch in the VS Code extension, required dependency audits for pull requests and merge queues, and added a verified editor inventory to release assets. | [MODEL v0.7.3] |
| 0.7.4 | Fixed embedded CLI exits on help and usage errors, separated shell commands from CLI startup, and isolated SDK requests and JSON Lines transport. | [MODEL v0.7.4] |
| 0.8.0 | Added interactive proof trees, ontology comparisons that explain lost support, and offline dictionary navigation in VS Code. | [MODEL v0.8.0] |
| 0.9.0 | Added bounded REST and MCP reasoning, review of AI-generated claims, and matching Python and Node.js examples for business rules. | [MODEL v0.9.0] |
| 0.9.1 | Hardened dependency and container checks, pinned external hooks, and stabilized unique existence reasoning. | [MODEL v0.9.1] |
| 0.10.0 | Added offline discovery, checked ontology descriptions, proof traces, and bounded propositional counterexamples. | [MODEL v0.10.0] |
| 0.11.0 | Added executable language guides, ten semantic introspection commands, and offline benchmarks for human developers and AI agents. | [MODEL v0.11.0] |
| 0.12.0 | Added actionable diagnostics, revision-checked repairs, and editor quick fixes. | [MODEL v0.12.0] |

### Capability Guide

| Capability | Reference |
| --- | --- |
| Executable language guides, symbol lookup, and grammar export | [Offline inspection] |
| Propositional arguments and truth tables | [Propositional logic] |
| Typed predicates, restricted quantifiers, unique existence, and countermodels | [First-order logic] |
| Modal logic and possible worlds | [Modal logic] |
| Probabilistic reasoning and uncertainty | [Probability] |
| Automated conjecture generation and theorem discovery | [Discovery] |
| Recurrences and structural induction | [Induction] |
| Independent replay of Horn proofs and selected formula deductions | [Proof certificates] |
| Automatic proof search | [Search] |
| Lean import, export, and verification | [Lean] |
| Document extraction and provenance | [Documents] |
| Ontology mappings and theorem transfer | [Analogy] |
| Interactive proof trees, dictionary dependencies, and ontology version comparisons | [Explorer] |
| Guided proof construction | [Construction] |
| REPL, controlled English, and conversational context | [REPL] |
| Reviewed learning and CLI help conventions | [Learning] |
| Truth maintenance and belief revision | [Revision] |
| Explicit negation and three entailment outcomes | [Semantics] |
| SI units and dimensional analysis | [SI] |
| Classical mechanics, vector and dimension checks, and revised measurement commands | [Physics] and [SI] |
| Chemical formulas, molar quantities, equation balancing, and stoichiometry | [Chemistry] |
| Biological classification, taxonomic ranks, and anatomical part relationships | [Biology] |
| Rock and mineral composition, geological time, stratigraphy, and dating with uncertainty | [Geology] |
| Weather observations, SI conversions, and comparison by place, time, and duration with source attribution | [Meteorology] |
| Celestial bodies, orbital systems, astronomical distances, and light travel time | [Astronomy] |
| Computer science, binary and linear search traces, preconditions, outcomes, and probe bounds | [Computer science] |
| Finite categories, composition, identity, and associativity checks, and isomorphisms | [Category theory] |
| Python SDK v1, Node.js client, JSON Lines, and bounded REST and MCP services | [SDK] |
| Causal inference on binary graphs, conditioning, interventions, and parent adjustment | [Causal inference] |
| Epistemic and doxastic logic, nested knowledge and belief, and agent-specific alternatives | [Knowledge and belief] |
| Fuzzy sets, graded membership, logical connectives, and inclusive alpha cuts | [Fuzzy logic] |
| Shannon entropy, joint and conditional entropy, mutual information, and expected information gain | [Information theory] |
| Unified reasoning architecture with typed requests, engine selection, shared evidence, and diagnostics across CLI, REPL, and SDKs | [Unified reasoning] |

## Planned Releases

| Target | Primary focus | Acceptance example |
| --- | --- | --- |
| Unscheduled | Stable language specification and reference implementation | Verify the implementation across the supported platform matrix, resolve blocking regressions, and ratify the language and SDK contracts. |

## Near-Term Review

Check the [release status].  Compare the proposed stable revision with the [compatibility contract].
Run `make conformance` and review any differences in proof outcomes, diagnostics, and SDK results.
Use the [release report] to reproduce checks recorded in the dated release notes.

## Before Broader Publication

Repeat the [release checks] on the proposed stable revision and review the [hosted settings] before
relying on branch protections or publisher approvals.  Compare the results with the acceptance
criteria in [Planned Releases](#planned-releases).  Follow the [release record checklist] to record
the outcome.  Follow the [release policy] before tagging or publishing.

## Future Opportunities

The [design proposals] describe how human developers and AI agents could inspect the same evidence,
review proposed corrections, and measure whether a change preserves meaning.  These proposals remain
open for review.

For a proposed language or SDK extension, provide a small example, the expected result, and a case
that should fail or remain inconclusive.  Use the [change impact map] to identify affected clients
and tests before assigning a target version.  Review the [design guidance] and [interface checklist]
for compatibility constraints.  For changes to shared repository checks, follow the
[adoption playbook] for Popo.

[compatibility contract]: COMPATIBILITY.md#compatibility-contract
[release policy]: CONTRIBUTING.md#release-policy
[design guidance]: DESIGN.md
[design proposals]: DESIGN.md#design-for-human-developers-and-ai-agents
[Offline inspection]: MANUAL.md#inspect-reasoning-offline
[release status]: README.md#release-status
[Release report]: RELEASE.md
[SDK]: SDK.md
[Analogy]: docs/analogy/README.md
[change impact map]: docs/architecture/change-impact-map.md
[Discovery]: docs/discovery/README.md
[Learning]: docs/discovery/learning.md
[Documents]: docs/documents/README.md
[hosted settings]: docs/hosted-audit.md
[Construction]: docs/interactive/construction.md
[Explorer]: docs/interactive/explorer.md
[REPL]: docs/interactive/repl.md
[Revision]: docs/interactive/repl.md#revising-assumptions
[Lean]: docs/interop/lean.md
[First-order logic]: docs/logic/README.md#fixed-arity-predicates
[Propositional logic]: docs/logic/README.md#named-propositions
[Knowledge and belief]: docs/logic/agents.md
[Fuzzy logic]: docs/logic/fuzzy.md
[Modal logic]: docs/logic/modal.md
[Proof certificates]: docs/logic/proofs.md
[Search]: docs/logic/search.md
[Category theory]: docs/math/category.md
[Causal inference]: docs/math/causal.md
[Induction]: docs/math/induction.md
[Information theory]: docs/math/information.md
[Probability]: docs/math/probability.md
[adoption playbook]: docs/playbooks/adopt-popo.md
[Unified reasoning]: docs/reasoning/README.md
[release checks]: docs/release-contracts.md
[release record checklist]: docs/releases/README.md
[Initial release]: docs/releases/v0.0.0.md
[First minor release]: docs/releases/v0.1.0.md
[First patch release]: docs/releases/v0.1.1.md
[Second patch release]: docs/releases/v0.1.2.md
[MODEL v0.1.3]: docs/releases/v0.1.3.md
[MODEL v0.1.4]: docs/releases/v0.1.4.md
[MODEL v0.10.0]: docs/releases/v0.10.0.md
[MODEL v0.11.0]: docs/releases/v0.11.0.md
[MODEL v0.12.0]: docs/releases/v0.12.0.md
[MODEL v0.2.0]: docs/releases/v0.2.0.md
[MODEL v0.2.1]: docs/releases/v0.2.1.md
[MODEL v0.2.2]: docs/releases/v0.2.2.md
[MODEL v0.2.3]: docs/releases/v0.2.3.md
[MODEL v0.3.0]: docs/releases/v0.3.0.md
[MODEL v0.3.1]: docs/releases/v0.3.1.md
[MODEL v0.4.0]: docs/releases/v0.4.0.md
[MODEL v0.4.1]: docs/releases/v0.4.1.md
[MODEL v0.4.2]: docs/releases/v0.4.2.md
[MODEL v0.5.0]: docs/releases/v0.5.0.md
[MODEL v0.5.1]: docs/releases/v0.5.1.md
[MODEL v0.5.2]: docs/releases/v0.5.2.md
[MODEL v0.6.0]: docs/releases/v0.6.0.md
[MODEL v0.6.1]: docs/releases/v0.6.1.md
[MODEL v0.6.2]: docs/releases/v0.6.2.md
[MODEL v0.7.0]: docs/releases/v0.7.0.md
[MODEL v0.7.1]: docs/releases/v0.7.1.md
[MODEL v0.7.2]: docs/releases/v0.7.2.md
[MODEL v0.7.3]: docs/releases/v0.7.3.md
[MODEL v0.7.4]: docs/releases/v0.7.4.md
[MODEL v0.8.0]: docs/releases/v0.8.0.md
[MODEL v0.9.0]: docs/releases/v0.9.0.md
[MODEL v0.9.1]: docs/releases/v0.9.1.md
[science previews]: docs/science/README.md
[Astronomy]: docs/science/astronomy.md
[Biology]: docs/science/biology.md
[Chemistry]: docs/science/chemistry.md
[Geology]: docs/science/geology.md
[Meteorology]: docs/science/meteorology.md
[Physics]: docs/science/physics.md
[SI]: docs/science/si.md
[Computer science]: docs/tech/computer-science.md
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
[Semantics]: spec/SPEC.md#explicit-negation-and-three-outcomes
