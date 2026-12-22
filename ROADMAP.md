<!--
ROADMAP.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Delivered milestones and planned releases.

Maintainer Notes
- Preserve milestone ordering and distinguish implementation versions from dialects.
-->

# Roadmap

These are implementation versions.  Native files continue to use their own language headers.
Planned versions are sequencing targets and may change.  The science series keeps its proposed
order, with a separate milestone for each remaining reasoning and interoperability feature.

When recording a delivered milestone, follow the
[release record checklist](docs/releases/README.md).  Run `make records` to compare the roadmap with
the project version and changelog.

- [Delivered Milestones](#delivered-milestones)
- [Planned Releases](#planned-releases)

## Delivered Milestones

| Version | Capability | Reference |
|---|---|---|
| 0.20.0 | Modal logic and possible worlds | [Modal logic](MODAL.md) |
| 0.21.0 | Probabilistic reasoning and uncertainty | [Probability](PROBABILITY.md) |
| 0.22.0 | Automated conjecture generation and theorem discovery | [Discovery](DISCOVERY.md) |
| 0.23.0 | Recurrences and structural induction | [Induction](INDUCTION.md) |
| 0.24.0 | Automatic proof search | [Search](SEARCH.md) |
| 0.25.0 | Lean import, export and verification | [Lean](LEAN.md) |
| 0.26.0 | Document extraction and provenance | [Documents](DOCUMENTS.md) |
| 0.27.0 | Ontology mappings and theorem transfer | [Analogy](ANALOGY.md) |
| 0.28.0 | Interactive knowledge graph visualization | [Explorer](EXPLORER.md) |
| 0.29.0 | Guided proof construction | [Construction](CONSTRUCTION.md) |
| 0.30.0–0.32.0 | REPL, controlled English and conversational context | [REPL](REPL.md) |
| 0.33.0 | Reviewed learning and CLI help conventions | [Learning](LEARNING.md) |
| 0.34.0 | Truth maintenance and belief revision | [Revision](REPL.md#revising-assumptions) |
| 0.35.0 | Explicit negation and three entailment outcomes | [Semantics](spec/SPEC.md#explicit-negation-and-three-outcomes) |
| 0.36.0 | SI units and dimensional analysis | [SI](SI.md) |
| 0.37.0 | Classical mechanics, vector and dimension checks, and revised measurement commands | [Physics](PHYSICS.md) and [SI](SI.md) |
| 0.38.0 | Chemical formulas, molar quantities, equation balancing and stoichiometry | [Chemistry](CHEMISTRY.md) |
| 0.39.0 | Biological classification, taxonomic ranks and anatomical part relationships | [Biology](BIOLOGY.md) |
| 0.40.0 | Rock and mineral composition, geological time, stratigraphy and dating with uncertainty | [Geology](GEOLOGY.md) |
| 0.41.0 | Weather observations, SI conversions and comparison by place, time and duration with source attribution | [Meteorology](METEOROLOGY.md) |
| 0.42.0 | Celestial bodies, orbital systems, astronomical distances and light travel time | [Astronomy](ASTRONOMY.md) |
| 0.43.0 | Computer science, binary and linear search traces, preconditions, outcomes and probe bounds | [Computer science](COMPUTER_SCIENCE.md) |
| 0.44.0 | Finite categories, composition, identity and associativity checks, and isomorphisms | [Category theory](CATEGORY.md) |
| 0.45.0 | Public Python SDK v1, JSON Lines protocol and Node.js client with shared conformance tests | [SDK](SDK.md) |
| 0.46.0 | Causal inference on binary graphs, conditioning, interventions and parent adjustment | [Causal inference](CAUSAL.md) |
| 0.47.0 | Epistemic and doxastic logic, nested knowledge and belief, and agent-specific alternatives | [Knowledge and belief](AGENTS_LOGIC.md) |
| 0.48.0 | Fuzzy sets, graded membership, logical connectives and inclusive alpha cuts | [Fuzzy logic](FUZZY.md) |
| 0.49.0 | Shannon entropy, joint and conditional entropy, mutual information and expected information gain | [Information theory](INFORMATION.md) |
| 0.50.0 | Unified reasoning architecture with typed requests, engine selection, shared evidence and diagnostics across CLI, REPL and SDKs | [Unified reasoning](REASONING.md) |
| 1.0.0-rc.1 | Release candidate with a normative dialect contract, compatibility checks, conformance suite, user manual and performance baseline | [Candidate report](RELEASE.md) |

## Planned Releases

| Target | Primary focus | Acceptance example |
|---|---|---|
| 1.0.0 | Stable language specification and reference implementation | Verify the candidate across the supported platform matrix, resolve blocking regressions and ratify the language and SDK contracts. |

The [science previews](SCIENCES.md) are runnable examples.  The standard library now includes
std.si, std.physics, std.chemistry, std.biology, std.geology, std.meteorology, std.astronomy,
std.computer_science and std.category.  The versioned SDK supports validation, ground questions,
projected queries and unified reasoning.  Lean and RDF exchange remain available.  The graph
explorer originally targeted 0.24.0 and shipped in 0.28.0.
