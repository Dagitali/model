<!--
agents.md
model/docs/logic

Copyright © 2026 Dagitali LLC.  All rights reserved.

Knowledge and belief across possible worlds.

Maintainer Notes
- Preserve the distinction between an agent's beliefs and facts in each world.
-->

# Knowledge and Belief

Alice looks outside and sees rain.  Bob relies on an incorrect report that says it is dry.  Can
Alice know that Bob believes something false?

**Yes.** Alice knows what the weather is and what Bob believes.  These are different claims.  The
[complete example] checks both, including a claim about what Bob believes Alice knows.

- [A Two-World Example](#a-two-world-example)
- [Query the Model](#query-the-model)
- [Choose the Alternatives](#choose-the-alternatives)
- [Scope and Laws](#scope-and-laws)

## A Two-World Example

```model
ontology: RainReport
version: 1
modal:
  actual: Actual
  valuation: complete
worlds:
  Actual:
    facts: [Raining, Cloudy]
  Dry:
    facts: [Cloudy]
agents:
  Alice:
    knowledge:
      - [Actual]
      - [Dry]
  Bob:
    knowledge:
      - [Actual, Dry]
    belief: [Dry]
prove:
  Actual:
    - Raining
    - Alice knows Raining
    - Bob knows Cloudy
    - not (Bob knows Raining)
    - not (Bob knows not Raining)
    - Bob believes not Raining
    - Alice knows (Bob believes not Raining)
```

Alice can distinguish the two worlds.  Bob cannot distinguish them using his knowledge.  He
considers only Dry when evaluating a belief.  Under `complete`, the omission of Raining in Dry makes
that proposition false there.

| Claim at Actual | Result | Reason |
| --- | --- | --- |
| `Raining` | PROVED | Rain is an explicit fact at Actual. |
| `Bob knows Cloudy` | PROVED | Both worlds are cloudy. |
| `Bob knows Raining` | REFUTED | Dry is a knowledge alternative for Bob. |
| `Bob knows not Raining` | REFUTED | Actual is also a knowledge alternative. |
| `Bob believes not Raining` | PROVED | Bob's only belief alternative is Dry. |
| `Alice knows (Bob believes not Raining)` | PROVED | From Actual, Alice checks Actual. There, Bob checks Dry. |

Change the valuation to `open`.  The omission of rain in Dry now leaves the weather undecided.  The
claim `Bob believes not Raining` becomes UNKNOWN.  To state explicitly that it is dry under open
valuation, give Dry a block list of facts with `- Cloudy` and `- not Raining` on separate indented
lines.

## Query the Model

Run these commands from the repository root.  Quotes keep the shell from interpreting parentheses.

```sh
model prove examples/modal/agents.model
model modal agents examples/modal/agents.model
model modal ask examples/modal/agents.model Actual 'Bob knows Raining'
model modal ask examples/modal/agents.model Actual 'Alice knows (Bob believes not Raining)'
model modal roundtrip 'Alice knows that Bob believes that it is not raining.'
```

The [recorded commands] use the agents and worlds in the complete example.  Load that file when
starting the session.

```sh
model repl examples/modal/agents.model < examples/repl/agents.repl
```

For an interactive session, start `model` and enter the following commands.

```text
:load examples/modal/agents.model
:modal agents
:modal ask Actual Bob believes not Raining
:modal ask Actual Bob believes (Alice knows not Raining)
```

An `alternatives` entry records the evaluation world, agent, operator, and worlds checked.  Each
nested expression starts at the outer operator's alternative.  For the last example, Bob moves from
Actual to Dry, then Alice checks Dry from Dry.  The `actually` operator returns to the designated
actual world.  For example, `Bob believes (actually Raining)` is true in this model.

In Python, the alternatives and countermodel returned by `modellang_core.logic.modal.query` are
snapshots.  Editing Bob’s reported alternatives leaves the frame unchanged.  For example, removing
Dry from the returned list still leaves `Bob knows Raining` REFUTED on the next query.

The JSON query result reports PROVED when every permitted valuation satisfies the claim, REFUTED
when every permitted valuation contradicts it, and UNKNOWN when the premises leave it undecided or a
solver check is inconclusive.  A countermodel includes the agent relations.  The command
`model modal ask` exits successfully for a well-formed query, including a refuted claim.  Use
`model prove` to require all declared goals and laws to pass.

## Choose the Alternatives

**Knowledge (S5).** Each nonempty list under `knowledge` groups indistinguishable worlds.
Every world must occur exactly once in that partition.  The relation is reflexive, symmetric, and
transitive.  Knowledge therefore implies truth at the world where it is evaluated.

**Belief (KD45).** If an agent has a belief relation, each world needs at least one alternative.  A
single list such as `belief: [Dry]` supplies the same alternatives everywhere.  To vary them, give a
row for every world.

```yaml
belief:
  Actual: [Actual]
  Dry: [Dry]
```

The relation must be serial, transitive, and Euclidean.  MODEL checks that a world and each of its
belief alternatives have the same set of belief alternatives.  A belief can be false at its origin.
Both systems support positive and negative introspection.  These are idealized reasoning
assumptions.

To see a violation, change `Dry: [Dry]` in Alice’s belief mapping in the [complete example] to
`Dry: [Actual, Dry]`.  From Dry, Alice now considers Actual possible.  From Actual, she considers
only Actual possible.  The two sets differ, so `model lint FILE --json` reports `E001` on the Dry
row.  An overlapping knowledge cell likewise points to the repeated declaration.  If a world is
missing entirely from a relation, the diagnostic points to the relation heading.

Each agent must declare `knowledge`, `belief`, or both.  Each field can appear once, in either
order.  The relations are independent.  MODEL does not require an agent to believe everything it
knows.  Querying a missing relation is an error.  Global `accessibility` and `modal.system` govern
ordinary necessity and possibility.

## Scope and Laws

- `not (Bob knows P)` denies knowledge of P. `Bob knows not P` asserts knowledge of its negation.
- `Alice knows P and Q` means `(Alice knows P) and Q`.  Use `Alice knows (P and Q)` to put both
  facts within her knowledge.
- A goal uses the world's premises.  A `laws` entry ignores those premises and checks every world
  under all permitted valuations on the declared frame.  The example verifies knowledge factivity,
  belief consistency, and introspection.  Adding `- Bob believes P implies P` under `laws` produces
  a countermodel at Actual.
- The checker handles finite frames with explicit alternatives.  It does not infer an agent's mental
  state from text or update beliefs after announcements.  The controlled-English translator accepts
  nested `knows that` and `believes that` clauses within its reversible fragment.

For background, see [Epistemic Logic in the Stanford Encyclopedia of Philosophy].

[Modal logic] · [REPL] · [Roadmap]

[Roadmap]: ../../ROADMAP.md
[complete example]: ../../examples/modal/agents.model
[recorded commands]: ../../examples/repl/agents.repl
[REPL]: ../interactive/repl.md
[Epistemic Logic in the Stanford Encyclopedia of Philosophy]: https://plato.stanford.edu/entries/logic-epistemic/
[Modal logic]: modal.md
