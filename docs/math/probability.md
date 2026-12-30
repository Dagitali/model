<!--
probability.md
model/docs/math

Copyright © 2026 Dagitali LLC.  All rights reserved.

Probability and uncertainty in ontology queries.

Maintainer Notes
- Check numerical conclusions against the declared distributions.
-->

# Probability and Uncertainty

Run these commands in the extracted MODEL directory after `uv sync`.  The inputs in
[examples/probability] are illustrative.  No external data or random sampling is involved.

See [Causal inference] for binary causal graphs and the distinction between observing and
intervening.

See [Fuzzy logic] for the distinction between graded membership and event probability.

See [Information theory] to compute entropy and expected information gain from
distributions or weighted events.

- [Which Worlds Count?](#which-worlds-count)
- [Calculations and Proofs](#calculations-and-proofs)
- [Discrete Random Variables](#discrete-random-variables)
- [Updating a Hypothesis](#updating-a-hypothesis)
- [English and Historical Queries](#english-and-historical-queries)

## Which Worlds Count?

[Weather] gives sunny, cloudy, and rainy worlds weights 0.50, 0.30, and 0.20.  Both cloudy and rainy
worlds are overcast.  Conditioning on overcast leaves 0.50 of the original mass, of which 0.20
represents rain.  The conditional probability is therefore 2/5.

```sh
uv run model run examples/probability/weather.model
uv run model probability explain examples/probability/weather.model 'probability(Raining given Overcast)'
```

Weights define one distribution over all declared worlds, independent of which modal edges are
accessible.  Once any world has a weight, every world must have one.  Use integers, finite decimals,
or fractions in [0,1] summing exactly to one.  Zero-weight worlds still participate in modal
reasoning.  Probability one can therefore differ from necessity.

Use `model lint FILE --json` to locate weight errors.  An invalid number points to its `weight`
field.  A missing weight points to the world that needs one.  A bad total points to `worlds`.  For
example, changing Rainy’s weight from `0.20` to `0.21` in [Weather] gives a total of `101/100`.

An event can combine atoms and membership tests with parentheses, `not`, `and`, `or`, implication,
and equivalence.  For implication use `implies`, `->`, `=>`, or `⇒`.  Integer comparisons, class
inclusion, and modal operators cannot appear inside an event.  For example, `probability(Raining)`
measures rain across worlds, while `probability(possibly Raining)` is invalid.

Positive-weight worlds must determine the events being measured.  With open
valuations, supply explicit negative facts where needed.  Use `modal.valuation` set to `complete`
when omitted atoms are false by design.  If a solver check is inconclusive, MODEL reports the world
and the solver’s reason.

For `probability(A given B)`, MODEL measures `B` and `A and B`.  The mass of `B` must be positive.
Where `B` is false, `A` can remain unknown.  For example, consider two equally weighted worlds with
an open valuation.  Wet asserts both `Overcast` and `Raining`.  Clear asserts only `not Overcast`.
Then `probability(Raining given Overcast)` is 1, while `probability(Raining)` cannot be determined
because Clear leaves rain undecided.

## Calculations and Proofs

Use named expressions under `evaluate` and bullet assertions under `prove`.  Arithmetic supports
parentheses, addition, subtraction, and multiplication.  Use a fraction literal such as `1/3` for a
rational constant.  Comparisons include equality, inequality, and ordered comparisons.  The
standalone proposition `independent(A, B)` tests whether the joint mass equals the product of the
marginals.  For example, with `examples/reasoning.model`, evaluating `independent(Sunny, Sunny)`
returns the string `False`.  Proving the same claim returns `REFUTED` because the joint mass is
1/2 and the product is 1/4.  Independence is a Boolean test, so omit `--digits`.

With weighted worlds a proof concerns that particular distribution.  Without a world frame,
[identities] checks universal claims about unconditional Boolean events.

```model
ontology: UnionBound
version: 1
prove:
  - probability(A or B) <= probability(A) + probability(B)
```

For 1–10 distinct Boolean atoms, MODEL assigns a nonnegative real mass to each truth assignment,
requires total mass one, and asks Z3 whether the negated claim is satisfiable.  A satisfying
assignment supplies a counterexample.  An unsatisfiable result establishes the identity.  An
inconclusive solver result yields UNKNOWN.  No independence or background ontology constraints are
assumed in this mode.  Conditional probabilities require concrete weights.

## Discrete Random Variables

[Dice] declares a table under `random_variables` with the header
`distribution[6]{value,probability}:`.  The row count must match, numeric outcomes must be distinct,
and probabilities must form a distribution.  Outcomes can be negative.  Each table is a separate
marginal distribution.  MODEL compares outcomes by exact value, so `1/2` and `0.5` count as
duplicates.  A malformed number points to its row.  If the probabilities do not sum to one,
`model lint FILE --json` reports the exact total at the table header.

| Expression | Definition | Fair die |
| --- | --- | --- |
| `expectation(Die)` | Sum of each outcome times its probability | 7/2 |
| `variance(Die)` | Expected squared deviation from the mean | 35/12 |
| `standard_deviation(Die)` | Nonnegative square root of the variance | √(35/12) |

## Updating a Hypothesis

[Manufacturing] starts with a 2% defect rate.  An alarm occurs on 95% of defective items and 5% of
good items.  The defective and good branches contribute 0.019 and 0.049 respectively.  Among items
that trigger an alarm, the probability of a defect is 0.019 / 0.068 = 19/68.

```sh
uv run model probability explain examples/probability/manufacturing.model 'posterior(Manufacturing)' --digits 6
uv run model probability explain examples/probability/manufacturing.model '1 - posterior(Manufacturing)'
```

The first command gives the exact posterior `19/68` and its six-digit approximation `0.279412`.  The
second gives the probability that the item is good **given the same alarm**, `49/68`.  Both reports
identify the method as `exact Bayes` and show the same update.

The optional `--digits` argument takes an integer from 1 through 100.  It controls the display
precision in the separate `approximation` field.  The exact `value` and calculation trace stay the
same.  Omit the flag to return only exact results.  Python’s `Engine.result` accepts the same
range for `digits` on calculations and rejects booleans and fractional precision values.

Each named Bayesian model declares one binary hypothesis in `priors` and repeats its name under
`infer`.  Supply likelihoods for both branches for each observation.  List observed events under
`evidence`.  Replacing `- Alarm` with `- not Alarm` changes the evidence.  MODEL uses complementary
likelihoods and computes a defect probability of `1/932` when the alarm stays silent.  To verify
this variation with `model prove`, also change the expected value under `prove` from `19/68` to
`1/932`.

Multiple distinct observations require `conditionally_independent: true`, an explicit assumption of
conditional independence within each branch.  Duplicate or contradictory evidence and observations
with zero probability are rejected.  The optional inline `source` records the origin of the inputs.
Lint diagnostics identify the offending prior, likelihood, observation, or inference target.

In Python, the distribution and Bayesian steps returned in a calculation trace are snapshots.
Editing them leaves the model and subsequent calculations unchanged.

## English and Historical Queries

```sh
uv run model probability roundtrip 'There is a 30% chance of rain.'
uv run model db probability examples/probability/examples.modeldb Weather 'probability(Raining given Overcast)' --at 1
uv run model db query examples/probability/examples.modeldb 'SELECT ?event FROM Weather WHERE probability(?event) >= 0.50 ORDER BY probability(?event) DESC'
```

The controlled English commands `encode`, `decode`, and `roundtrip` use templates.  [Claims] stores
canonical expressions for review.  Even a plain statement in this section remains quoted.  Reports,
beliefs, qualitative likelihoods, and lack of knowledge supply no facts or numerical weights.

The earlier weather revision gives 1/5 for rain given overcast.  Omit `--at 1` to obtain 2/5.  The
current ranked query returns Warm (4/5), Clear (1/2), and Overcast (1/2).  Ties sort by event name.
To rank conditional probabilities, repeat the same expression in the filter and sort.

```sh
uv run model db query examples/probability/examples.modeldb 'SELECT ?event FROM Weather WHERE probability(?event given Overcast) >= 0.50 ORDER BY probability(?event given Overcast) DESC'
```

Only Overcast (1) and Warm (3/5) meet this threshold.  Raining (2/5) falls below it.  The query
considers atoms and membership tests listed as positive or negative world facts.  A negative fact
adds the event name to the candidates.  The score measures the positive event.

`model db plan` checks the condition's syntax and lists candidate events without computing their
probabilities.  `model db query` also checks that the condition has positive mass, even when the
candidate list is empty.  For example, `given Clear and Overcast` is invalid for this distribution.

Variable names are case-sensitive.  For example, `SELECT ?event` requires `?event` in the filter and
sort.  Both `plan` and `query` reject `?Event` in its place.

This release covers finite models.  Continuous distributions, sampling, fitting probabilities from
observations, and general Bayesian networks are outside its scope.

[Causal inference]: ../../CAUSAL.md
[examples/probability]: ../../examples/probability
[Claims]: ../../examples/probability/claims.model
[Dice]: ../../examples/probability/dice.model
[identities]: ../../examples/probability/identities.model
[Manufacturing]: ../../examples/probability/manufacturing.model
[Weather]: ../../examples/probability/weather.model
[Fuzzy logic]: ../logic/fuzzy.md
[Information theory]: information.md
