<!--
reasoning.md
model/docs/logic

Copyright © 2026 Dagitali LLC.  All rights reserved.

Reasoning profiles and the limits of cross-engine conclusions.

Maintainer Notes
- Preserve the distinction between uncertainty and refutation.
-->

# Reasoning Profiles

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

See [unified reasoning] for engine selection, SDK requests, and result fields.

[profiles example]: ../../examples/logic/profiles.model
[unified reasoning]: ../reasoning/README.md
