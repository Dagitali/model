<!--
ROADMAP.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Delivered milestones and planned releases.

Maintainer Notes
- Keep current capabilities separate from planned work and publication evidence.
- Preserve milestone ordering and distinguish implementation versions from dialects.
-->

# Roadmap

These are implementation versions.  Native files continue to use their own language headers.
Planned versions are sequencing targets and may change.  The science series keeps its proposed
order, with a separate milestone for each remaining reasoning and interoperability feature.

When recording a delivered milestone, follow the [release record checklist].  Run `make records` to
compare the roadmap with the project version and changelog.

- [Current Foundations](#current-foundations)
- [Delivered Milestones](#delivered-milestones)
- [Planned Releases](#planned-releases)
- [Before Broader Publication](#before-broader-publication)

## Current Foundations

The [science previews] are runnable examples.  The standard library now includes `std.si`,
`std.physics`, `std.chemistry`, `std.biology`, `std.geology`, `std.meteorology`, `std.astronomy`,
`std.computer_science` and `std.category`.  The versioned SDK supports validation, ground questions,
projected queries and unified reasoning.  Lean and RDF exchange remain available.  The graph
explorer originally targeted 0.24.0 and shipped in 0.28.0.

## Delivered Milestones

| Version | Capability | Reference |
|---|---|---|
| 0.20.0 | Modal logic and possible worlds | [Modal logic] |
| 0.21.0 | Probabilistic reasoning and uncertainty | [Probability] |
| 0.22.0 | Automated conjecture generation and theorem discovery | [Discovery] |
| 0.23.0 | Recurrences and structural induction | [Induction] |
| 0.24.0 | Automatic proof search | [Search] |
| 0.25.0 | Lean import, export and verification | [Lean] |
| 0.26.0 | Document extraction and provenance | [Documents] |
| 0.27.0 | Ontology mappings and theorem transfer | [Analogy] |
| 0.28.0 | Interactive knowledge graph visualization | [Explorer] |
| 0.29.0 | Guided proof construction | [Construction] |
| 0.30.0–0.32.0 | REPL, controlled English and conversational context | [REPL] |
| 0.33.0 | Reviewed learning and CLI help conventions | [Learning] |
| 0.34.0 | Truth maintenance and belief revision | [Revision] |
| 0.35.0 | Explicit negation and three entailment outcomes | [Semantics] |
| 0.36.0 | SI units and dimensional analysis | [SI] |
| 0.37.0 | Classical mechanics, vector and dimension checks, and revised measurement commands | [Physics] and [SI] |
| 0.38.0 | Chemical formulas, molar quantities, equation balancing and stoichiometry | [Chemistry] |
| 0.39.0 | Biological classification, taxonomic ranks and anatomical part relationships | [Biology] |
| 0.40.0 | Rock and mineral composition, geological time, stratigraphy and dating with uncertainty | [Geology] |
| 0.41.0 | Weather observations, SI conversions and comparison by place, time and duration with source attribution | [Meteorology] |
| 0.42.0 | Celestial bodies, orbital systems, astronomical distances and light travel time | [Astronomy] |
| 0.43.0 | Computer science, binary and linear search traces, preconditions, outcomes and probe bounds | [Computer science] |
| 0.44.0 | Finite categories, composition, identity and associativity checks, and isomorphisms | [Category theory] |
| 0.45.0 | Public Python SDK v1, JSON Lines protocol and Node.js client with shared conformance tests | [SDK] |
| 0.46.0 | Causal inference on binary graphs, conditioning, interventions and parent adjustment | [Causal inference] |
| 0.47.0 | Epistemic and doxastic logic, nested knowledge and belief, and agent-specific alternatives | [Knowledge and belief] |
| 0.48.0 | Fuzzy sets, graded membership, logical connectives and inclusive alpha cuts | [Fuzzy logic] |
| 0.49.0 | Shannon entropy, joint and conditional entropy, mutual information and expected information gain | [Information theory] |
| 0.50.0 | Unified reasoning architecture with typed requests, engine selection, shared evidence and diagnostics across CLI, REPL and SDKs | [Unified reasoning] |
| 1.0.0-rc.1 | Release candidate with a normative dialect contract, compatibility checks, conformance suite, user manual and performance baseline | [Candidate report] |

## Planned Releases

| Target | Primary focus | Acceptance example |
|---|---|---|
| 1.0.0 | Stable language specification and reference implementation | Verify the candidate across the supported platform matrix, resolve blocking regressions and ratify the language and SDK contracts. |

## Before Broader Publication

Use the [candidate report] to identify the revisions already tested.  Repeat the [release checks] on
the proposed stable revision and review the [hosted settings] before relying on branch protections
or publisher approvals.  The planned milestone above records acceptance criteria.  See the
[release record checklist] for recording the outcome.

[Knowledge and belief]: AGENTS_LOGIC.md
[Analogy]: ANALOGY.md
[Astronomy]: ASTRONOMY.md
[Biology]: BIOLOGY.md
[Category theory]: CATEGORY.md
[Causal inference]: CAUSAL.md
[Chemistry]: CHEMISTRY.md
[Computer science]: COMPUTER_SCIENCE.md
[Construction]: CONSTRUCTION.md
[Discovery]: DISCOVERY.md
[Documents]: DOCUMENTS.md
[Explorer]: EXPLORER.md
[Fuzzy logic]: FUZZY.md
[Geology]: GEOLOGY.md
[Induction]: INDUCTION.md
[Information theory]: INFORMATION.md
[Lean]: LEAN.md
[Learning]: LEARNING.md
[Meteorology]: METEOROLOGY.md
[Modal logic]: MODAL.md
[Physics]: PHYSICS.md
[Probability]: PROBABILITY.md
[Unified reasoning]: REASONING.md
[Candidate report]: RELEASE.md
[REPL]: REPL.md
[Revision]: REPL.md#revising-assumptions
[science previews]: SCIENCES.md
[SDK]: SDK.md
[Search]: SEARCH.md
[SI]: SI.md
[hosted settings]: docs/hosted-audit.md
[release checks]: docs/release-contracts.md
[release record checklist]: docs/releases/README.md
[Semantics]: spec/SPEC.md#explicit-negation-and-three-outcomes
