<!--
reasoning.md
model/docs/logic

Copyright © 2026 Dagitali LLC.  All rights reserved.

Reasoning commands and interpretation of their results.

Maintainer Notes
- Preserve inconclusive outcomes when documenting solver behavior.
-->

# Unified Reasoning

Use `infer` for a single question about an ontology.  The CLI, REPL, Python SDK, and Node.js client
share the same operations, engine selection, and evidence.  Existing commands remain available.  In
particular, `model reason FILE` explains class membership and `model prove FILE` checks the file's
declared proof obligations.

- [Ask a Question](#ask-a-question)
- [Select an Engine](#select-an-engine)
- [Reasoning Profiles](#reasoning-profiles)
- [Call an SDK](#call-an-sdk)
- [Interpret a Result](#interpret-a-result)

## Ask a Question

Run these commands from the repository root or the root of the extracted source archive.

```sh
model infer --help
model infer prove examples/reasoning.model Sunny --world Clear
model infer evaluate examples/reasoning.model 'degree(Warm, 24)' --engine fuzzy
model infer select examples/negation.model '?x where ?x is_a Square' --json
model infer prove examples/reasoning.model 'entropy(Sunny) = 2 * probability(Sunny)' --json
```

In the [forecast], Sunny holds in Clear and fails in Overcast.  Both worlds have weight 1/2.  Asking
about Clear returns PROVED with a supporting fact.  The event probability across worlds is 1/2 and
its entropy is one bit.  The last request compares the numerical bit count with twice the
probability.  This equality depends on the example's weights.  It is not a general identity.
Inspect the evidence for the four joint masses, the matching world, and the exact comparison.

For a self-contained ontology, use `-` in place of the filename to read standard input.  This
example returns PROVED for `Q`.  Supply a file path when the ontology imports other files.

```sh
model infer prove - Q --json < examples/logic/propositions.model
```

Start `model` and use `:help infer`, or run the [sample session] from the repository root.

```sh
model repl examples/reasoning.model < examples/repl/reasoning.repl
```

After `:load examples/reasoning.model`, enter `:infer prove Sunny --world Overcast` to see the
countermodel.  Omit the shell quotes in the REPL.  Read the evidence in the inference result.
Starting an inference request clears the earlier question used by `:why` and `:learn`.

## Select an Engine

By default `auto` chooses the engine from the operation and expression.  Specify `--engine NAME` to
require one engine.  A mismatch produces an error.  MODEL never changes engines in response to a
negative or unknown verdict.

The same question can take different routes depending on its scope.  Asking whether Sunny holds in
Clear uses one world.  Asking for its probability or entropy uses the distribution across worlds.
Each interface uses the same routing rules.

```mermaid
flowchart TD
    CLI["CLI or REPL"] --> Q["Operation, expression and options"]
    SDK["Python or Node.js SDK"] --> Q
    Q --> A{"Which question?"}
    A -->|Sunny in Clear| M["modal"]
    A -->|probability of Sunny| P["probability"]
    A -->|entropy of Sunny| I["information"]
    M --> V["PROVED"]
    P --> W["1/2"]
    I --> B["1 bit"]
```

| Engine | Operation | Example expression |
| --- | --- | --- |
| `logic` | prove a ground claim, quantified formula, predicate call, or propositional formula, or select rows | `Tile is_a Square`, `P and Q`, or `?x where ?x is_a Square` |
| `modal` | prove at a world, including agent knowledge and belief | `Bob knows Raining` |
| `probability` | prove or evaluate probabilities and distribution statistics | `probability(Sunny)` |
| `information` | prove or evaluate information measures | `entropy(Sunny)` |
| `causal` | prove or evaluate interventions and effects | `effect(Shop, Promotion on Sale)` |
| `fuzzy` | prove or evaluate membership grades | `degree(Warm, 24)` |

A bare ground claim defaults to logic.  Use `--world NAME` or `--engine modal` for a bare modal
fact.  The latter uses the actual world.  Modal operators and agent formulas also select the modal
engine automatically.  Projected queries use logic.  Domain facts exposed as logical predicates,
including standard library facts, are available through that route.

Auto mode combines the numeric functions of the probability, causal, and information engines using
their existing arithmetic.  Each must have the premises it needs.  The engine names appear once in
expression order.  Fuzzy membership remains separate.  This interface does not convert grades into
probabilities, derive new bridge rules between domains, or run arbitrary domain-specific commands.
Use the dedicated tools for conversions, exploration, and certificate export.

## Reasoning Profiles

A profile determines what a proof establishes.  The expression, engine, and world select the profile
for each request.  Sharing a name across profiles does not transfer evidence.

| Profile | Meaning of a successful proof |
| --- | --- |
| Classical | The claim follows from the logical premises.  A projection selects matching rows. |
| Modal | The formula holds at the selected world under the frame's valuation and accessibility rules. |
| Probabilistic | A numeric comparison or independence assertion holds under the probability model.  Information and causal calculations also stay numeric. |
| Fuzzy | A comparison holds for the specified membership grades.  Grade one means full membership at that input. |

In the [profiles example], Clear has all the probability mass.  Overcast has zero weight but is
reachable from Clear.  The classical proposition has no premise, and the fuzzy set peaks at 20.  Run
each command separately from the repository root.

```sh
model infer prove examples/logic/profiles.model 'probability(Sunny) = 1'
model infer prove examples/logic/profiles.model 'degree(Sunny, 20) = 1'
model infer prove examples/logic/profiles.model Sunny --world Clear
model infer prove examples/logic/profiles.model Sunny
model infer prove examples/logic/profiles.model 'necessarily Sunny'
```

The first three requests return PROVED and exit with 0.  The last two exit with 1.  The fourth
returns UNKNOWN because neither Sunny nor its negation follows from the classical premises.  The
last returns REFUTED because Sunny is false in Overcast.  Probability one alone never establishes
logical certainty.

Keep Boolean combinations inside events, as in `probability(Sunny or Rain)`.  A modal formula such
as `possibly Sunny` cannot serve as a probability event.  Nesting numeric calls, projecting numeric
comparisons, or using `probability(Sunny) = 1 → Sunny` produces a diagnostic.  Ask each question
separately and inspect its evidence.

## Call an SDK

```python
from modellang_core import v1

result = v1.infer("prove", "Sunny", file="examples/reasoning.model", world="Clear")
assert result["status"] == "PROVED"
print(result["evidence"])
```

```js
import { Client } from "@dagitali/model/v1";
const client = new Client();
const result = client.infer("prove", "Sunny", {
  file: "examples/reasoning.model", world: "Clear"
});
console.log(result.status, result.evidence);
```

Supply exactly one of `source` and `file`.  Expressions occupy a single line without comments.  To
use [SDK v1] over JSON Lines, send a request like this to `model sdk`.

```json
{"version":1,"id":"forecast","method":"infer","params":{"file":"examples/reasoning.model","operation":"evaluate","expression":"degree(Warm, 24)","engine":"fuzzy"}}
```

The corresponding result inside the SDK envelope is also the CLI output with `--json`.

```json
{"ontology":"Forecast","operation":"evaluate","expression":"degree(Warm, 24)","engines":["fuzzy"],"status":"EVALUATED","method":"exact fuzzy membership","evidence":[{"set":"Warm","argument":"24","value":"3/5"}],"value":"3/5"}
```

## Interpret a Result

Every result identifies the ontology, operation, expression, engines, method, status, and ordered
evidence.  Evidence preserves native details such as explanations, countermodels, probability
masses, and comparison operands.  These traces are explanations.  Independently checkable
certificates use the existing certificate workflow.

| Operation | Status and extra fields |
| --- | --- |
| `prove` | PROVED for success. DISPROVED records a logical opposite. REFUTED records a negative result under the selected engine's semantics. UNKNOWN and INCONCLUSIVE preserve uncertainty. |
| `evaluate` | EVALUATED with a string `value` for an exact number, symbolic expression, or standalone independence test (`True` or `False`) |
| `select` | ANSWERED with `columns` and sorted `rows`. Zero matches give an empty array. |

`model infer` exit codes are 0 for success, 1 for any proof verdict other than PROVED, and 2 for an invalid
request or model.  With `--json`, a diagnostic goes to standard error under `error`.  SDK clients
raise `SDKError`.  Check `code` before handling `message`.  For example, ENGINE_MISMATCH indicates
incompatible engine selection and MISSING_CONTEXT indicates missing model data.  See the
[wire schema].

[SDK v1]: ../../SDK.md
[profiles example]: ../../examples/logic/profiles.model
[forecast]: ../../examples/reasoning.model
[sample session]: ../../examples/repl/reasoning.repl
[wire schema]: ../../spec/sdk-v1.json
