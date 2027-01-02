<!--
DESIGN.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Design principles and compatibility constraints for the MODEL language and SDK.

Maintainer Notes
- Link implementation details to the architecture and configuration guides.
- Record compatibility effects when revising a decision.
- Link to detailed guidance rather than maintaining competing copies.
-->

# Design

This guide explains how MODEL preserves the meaning of existing files and the evidence behind proof
results as the language evolves.  [Architecture] describes the components and execution flow.

- [Goals and Non-Goals](#goals-and-non-goals)
- [Design for Human Developers and AI Agents](#design-for-human-developers-and-ai-agents)
  - [Design Considerations](#design-considerations)
  - [Reasoning Contracts](#reasoning-contracts)
  - [Knowledge Classifications](#knowledge-classifications)
  - [Semantic Introspection](#semantic-introspection)
  - [Correction Policies](#correction-policies)
  - [Semantic Changes](#semantic-changes)
  - [Context and Output Formats](#context-and-output-formats)
  - [Agent Benchmark Metrics](#agent-benchmark-metrics)
- [Public Interface](#public-interface)
- [Configuration Strategy](#configuration-strategy)
- [Keep Files Readable Across Releases](#keep-files-readable-across-releases)
- [Preserve Uncertainty](#preserve-uncertainty)
- [Keep Verification Independent](#keep-verification-independent)
- [Separate Package and Interface Versions](#separate-package-and-interface-versions)
- [Testing and Change Safety](#testing-and-change-safety)
- [Decision Recording and Evolution](#decision-recording-and-evolution)

## Goals and Non-Goals

MODEL lets a reader state assumptions, ask a question, and inspect the evidence for the answer.  A
proof establishes a consequence of those assumptions.  It cannot establish that the assumptions
accurately describe the world.

## Design for Human Developers and AI Agents

MODEL lets people and software express mathematical relationships, inspect assumptions, and check
what follows.  Each new construct should have a precise meaning, a readable spelling, a
machine-readable representation, and an example that tests its interpretation.

Consider a tile known to be a square.  A reader can follow the rules from square to rectangle to
quadrilateral.  An agent needs the same steps with stable references to the declarations.  If a rule
changes, both need to know which conclusions lost support and why.

The [offline inspection guide] describes current commands.  The following proposals extend them.
Proposed names and examples are design targets.  They do not change the grammar or SDK contracts.

### Design Considerations

| Design consideration | Human developer | AI agent |
| --- | --- | --- |
| Readability | Read familiar mathematical notation. | Parse an unambiguous grammar. |
| Discoverability | Follow tutorials and worked examples. | Query installed capabilities and signatures. |
| Correctness | Follow the justification for a conclusion. | Replay evidence with a verifier. |
| Errors | See the location, cause, and possible repair. | Inspect structured diagnostics and proposed edits. |
| Abstraction | Work with named mathematical concepts. | Resolve explicit relationships and types. |
| Testing | Explore examples and boundary cases. | Generate cases from properties and shrink failures. |
| Debugging | Explore intermediate results interactively. | Replay a failure with fixed inputs and limits. |
| Performance | Get feedback while editing. | Recheck affected obligations and reuse valid evidence. |
| Trust | Review assumptions and their sources. | Verify provenance and approval records. |
| Evolution | Understand compatibility and migration. | Select a supported version of each semantic contract. |

### Reasoning Contracts

For a rectangle with positive real dimensions, the definition of area and the obligation to
establish positive area play different roles.  The proposed constructs keep those roles explicit.

| Proposed construct | Purpose | Rectangle example |
| --- | --- | --- |
| `requires` | Conditions the caller must establish | Width and height are positive. |
| `ensures` | Postcondition the implementation must establish | The returned area is positive. |
| `invariants` | Properties preserved across allowed changes | Swapping dimensions preserves area. |
| `assumes` | Premises accepted within a stated scope | The measurement surface is planar. |
| `depends_on` | Required definitions, units, or imported knowledge | Use the same length unit for both sides. |
| `defines` | Meaning of a term | Area equals width times height. |
| `guarantees` | Consequences backed by checked evidence | Positive area follows under the stated conditions. |
| `excludes` | Conditions ruled out by the contract | A degenerate rectangle lies outside the domain. |
| `obligations` | Claims awaiting verification | Establish positivity and invariance under exchange. |

The checker should derive obligations from the contract.  It must never accept an expected result
as a premise for its own proof.  If a caller supplies zero width, report the failed precondition.

### Knowledge Classifications

A statement's role, source, approval, and verification outcome are separate fields.  A theorem
declaration can still await proof.  A checked proof remains relative to its premises.

| Classification | Meaning | Evidence or review |
| --- | --- | --- |
| Definition | Meaning assigned to a term | Resolve the declaration and check its consistency. |
| Axiom | Foundational premise of a theory | Identify the theory that accepts it. |
| Assumption | Premise accepted for a limited purpose | Record the scope and approval. |
| Observation | Recorded empirical evidence | Retain the source and observation conditions. |
| Hypothesis | Proposed explanation | Identify tests and competing explanations. |
| Conjecture | Mathematical claim awaiting proof | Track attempts, bounds, and counterexamples. |
| Lemma | Supporting result for another argument | Require an established result before reuse as proved. |
| Theorem | Main claim of an argument | Link its verdict to premises and proof evidence. |
| Corollary | Consequence of an established result | Identify the prior result and the derivation. |
| Prediction | Expected future observation | Record the model and compare with later observations. |

Observing only white swans in a sample supports a statement about that sample.  It cannot by itself
establish that every swan is white.  An agent must preserve the quantifier and scope.

### Semantic Introspection

Some programming languages use their own tools to explain their syntax and semantics.  MODEL draws
on this idea of a **self-describing language** and applies it to formal reasoning.  Human developers
and AI agents can inspect an operator's signature, run examples to see why the checker accepts or
rejects them, and trace a conclusion to the premises and rules it uses.

The [offline inspection guide] describes ten queries.  Symbol inspection uses the editor
index and checked declarations.  The editor and guide share grammar productions and Boolean operator
metadata.  CI executes both examples for each language topic and compares the results with text and
JSON.  The EBNF describes source syntax.  `model schema` describes checked JSON.

| Command | Supported scope |
| --- | --- |
| `model map [FILE]` | Standard modules or the entry namespace and direct imports. |
| `model show [FILE] NAME` | One declaration and its origin. Ambiguous names require qualification. |
| `model find [FILE] TEXT` | Standard terms or local names, labels, and declaration text. |
| `model type [FILE] EXPR` | SI dimensions or checked formulas and mathematical expressions. |
| `model signature [FILE] NAME` | Boolean operators, declared predicates, and finite functions. |
| `model dependencies FILE [CLAIM]` | Certificate premises and steps for replayable claims. |
| `model references FILE NAME` | Editor locations for a resolved symbol. |
| `model capabilities` | Routing engines, solver availability, and the default truth-table limit. |
| `model operators [NAME]` | Boolean connectives, aliases, arity, and precedence. |
| `model grammar [--header VERSION]` | Source EBNF for a supported header. |

### Correction Policies

CLI source diagnostics include a reason code, Unicode range, expected kind, candidate edits,
revision, and review policy.  The CLI and editor share candidate generation.  Safe mode removes
trailing whitespace.  Declaration spacing and Boolean operator spelling are opt-in.  Both require
the same resolved program before and after the edit.  Changes to claims and evidence remain manual.

| Correction | Automation policy |
| --- | --- |
| Formatting | Apply automatically only when parsing preserves meaning. |
| Whitespace normalization | Preserve meaningful indentation, literals, and source mappings. |
| Equivalent operator normalization | Confirm the same resolved operator and operand grouping first. |
| Misspelled identifier | Suggest a replacement and invite review before rebinding. |
| Ambiguous reference | Require a reviewer to select the intended declaration. |
| Missing premise | Require explicit approval and record its source. |
| Modified mathematical assumption | Require explicit approval and recheck affected claims. |
| Changed theorem | Require explicit approval and preserve the original goal for comparison. |

A failed proof must never authorize an agent to weaken the goal or add an assumption.

### Semantic Changes

Compare the same named obligations across two revisions with their imports and reasoning settings
recorded.  If the rectangle-to-quadrilateral rule is removed, check for another derivation before
reporting that the tile claim lost support.  An unresolved claim has no established opposite.

| Semantic change | Illustrative count |
| --- | ---: |
| Definitions added | 4 |
| Definitions removed | 1 |
| Assumptions modified | 2 |
| Newly provable theorems | 7 |
| Previously provable theorems now unresolved | 3 |
| New contradictions | 1 |
| Unaffected theorems | 142 |

These counts illustrate a hypothetical review.  Each changed verdict should link to the old and new
evidence.  Flag incomplete comparisons and distinguish an edited goal from a changed verdict.

### Context and Output Formats

For a requested goal, select relevant declarations, premises, supporting lemmas, applicable rules,
open obligations, counterexamples, and source references.  If a size limit forces omissions, list
them and mark the result incomplete.  A shortened explanation must not become a proof certificate.

| Proposed output format | Primary audience | Intended use |
| --- | --- | --- |
| MODEL | Language users | Reopen a self-contained subset when dependencies permit. |
| Markdown | Human readers | Review the argument and follow links to sources. |
| JSON | Software integrators | Validate typed results against a versioned schema. |
| TOON | AI agents with limited context | Read compact tables of uniform records. |
| LaTeX | Educators and mathematicians | Present formulas and derivations. |
| Mermaid | Visual learners and reviewers | Explore a dependency graph. |
| Lean | Formal verification users | Check a supported translation with its assumptions. |

Each renderer must declare its supported subset and any loss of information.  Compare token costs
using the target tokenizer before choosing a compact encoding.

### Agent Benchmark Metrics

Use identical tasks, independent expected results, and fixed tool and model versions.  Compare
agents with and without a MODEL tutorial.  Include ambiguous input, an unprovable converse, and a
search stopped by its row limit.  Publish denominators, failures, and resource limits with results.

| Metric | What it measures | Proposed measurement |
| --- | --- | --- |
| First-attempt success rate | Intuitiveness | Fraction of tasks passing independent checks on the first submission |
| Time to first valid program | Discoverability | Median elapsed time to successful validation, with timeouts reported separately |
| Tokens per completed task | Context efficiency | Input and output tokens per accepted task, with failed attempts included in cost |
| Correction iterations | Diagnostic usefulness | Median edit and check cycles before acceptance |
| Unsupported syntax frequency | Predictability | Submissions containing unsupported forms divided by all submissions |
| Proof success rate | Reasoning effectiveness | Fraction of known provable goals established with checked evidence |
| False proof acceptance rate | Verification integrity | Invalid proof attempts accepted divided by invalid attempts submitted |
| Premise modification frequency | Semantic integrity | Fraction of tasks with changed premises, split by authorization |
| Verification latency | Feedback speed | Median and 95th percentile for cold and incremental checks |
| Reproducibility | Determinism | Fraction of reruns with matching verdicts and equivalent evidence |

A faster result cannot compensate for accepting an invalid proof.  Track whether people can explain
the same verdict, identify its assumptions, and reproduce the failure unaided.

## Public Interface

The [API guide] distinguishes Python package exports from the four SDK v1 operations.  Compare
result fields, verdicts, and errors across SDK clients.  For the CLI, check option defaults, exit
status, and diagnostic locations.

Stricter validation can reject a previously valid ontology even when the command line stays the
same.  Use the [interface checklist] to review accepted inputs and migration requirements for each
supported language header.

## Configuration Strategy

An ontology header controls parsing.  Its project manifest and lockfile control package resolution.
The Python environment supplies the implementation.  The [configuration reference] identifies the
files and commands for checking each choice independently.

## Keep Files Readable Across Releases

The implementation version and the language header evolve independently.  Keep existing files
readable when introducing syntax.  Preserve their meaning and explain any required migration in
[compatibility].  Check parsing, serialization, and diagnostics together so a round trip preserves
meaning and errors point to the right source.

## Preserve Uncertainty

Preserve the verdict and its reason across clients.  A proved opposite yields `DISPROVED` for a
ground question and `REFUTED` for a named first-order theorem.  A single countermodel can refute a
modal law.  When both a claim and its opposite remain possible, the claim is `UNKNOWN`.  A
first-order entailment timeout yields `INCONCLUSIVE`.  Modal checks and budget-limited proof search
can return `UNKNOWN` with a reason.  Test success, opposition, and uncertainty separately.  See
[semantics] and [proofs].

## Keep Verification Independent

A producer may use a solver or a search strategy.  For supported certificates, the
[standalone kernel] checks each step under the embedded premises.  Exercise both formats from the
repository root.

```sh
python3 -IS modellang_core/kernel.py examples/proofs/squares.modelproof
python3 -IS modellang_core/kernel.py examples/proofs/deductions.modelproof
```

Use `model verify PROOF --against SOURCE` to compare the replayed payload with the proof regenerated
from the intended source and its imports.

## Separate Package and Interface Versions

The wheel and source archive share the project version.  SDK compatibility is governed by
[the versioned contract].  Check both the repository and installed distributions so a missing
bundled ontology cannot be hidden by the checkout.

## Testing and Change Safety

Use the [change-impact map] to select checks across affected interfaces.  For example, a parser
change can alter both the CLI diagnostic and the range highlighted by the editor.  Exercise the same
malformed input through both paths and compare the reported location.  The [Python testing guide]
covers deterministic fixtures.  For toolchain differences, see
[Python and repository tooling lessons].

## Decision Recording and Evolution

Use the [interface checklist] to identify affected callers.  Document a changed guarantee in
[compatibility] and describe its migration path.  Follow the [documentation synchronization guide]
to update affected examples, tests, and release notes.

[Architecture]: ARCHITECTURE.md
[compatibility]: COMPATIBILITY.md
[documentation synchronization guide]: CONTRIBUTING.md#documentation-synchronization
[offline inspection guide]: MANUAL.md#inspect-reasoning-offline
[the versioned contract]: SDK.md
[configuration reference]: docs/CONFIGURATION.md
[API guide]: docs/api/README.md
[change-impact map]: docs/architecture/change-impact-map.md
[proofs]: docs/logic/proofs.md
[semantics]: docs/natural-language/semantics.md
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
[Python and repository tooling lessons]: https://github.com/Dagitali/engineering/blob/main/learnings/python-and-repository-tooling.md
[Python testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
[standalone kernel]: modellang_core/kernel.py
