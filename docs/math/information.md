<!--
information.md
model/docs/math

Copyright © 2026 Dagitali LLC.  All rights reserved.

Information measures and their interpretation.

Maintainer Notes
- Keep units and numerical examples consistent.
-->

# Information Theory

- [Model an Erasure Channel](#model-an-erasure-channel)
- [Read the Results](#read-the-results)
- [Run the Example](#run-the-example)
- [Group Boolean Events](#group-boolean-events)
- [Choose a Distribution](#choose-a-distribution)
- [Precision and Scope](#precision-and-scope)

## Model an Erasure Channel

How much does a partial observation tell us?  Suppose X is a fair bit.  A channel either reveals X
or outputs the erasure symbol 2, each with probability 1/2.  The receiver sees Y.  Seeing 0 or 1
resolves all uncertainty about X.  Seeing 2 leaves a full bit of uncertainty.  The average remaining
uncertainty is half a bit.

```model
ontology: Signal
version: 1
joint_distributions:
  Channel:
    distribution[4]{X,Y,probability}:
      0, 0, 1/4
      1, 1, 1/4
      0, 2, 1/4
      1, 2, 1/4
evaluate:
  gain: information_gain(X given Y)
prove:
  - conditional_entropy(X given Y) = 1/2
  - mutual_information(X, Y) = entropy(X) - conditional_entropy(X given Y)
```

## Read the Results

| Expression | Meaning | Bits |
| --- | --- | ---: |
| `entropy(X)` | Uncertainty before observing Y | 1 |
| `entropy(Y)` | Uncertainty in the channel output | 3/2 |
| `joint_entropy(X, Y)` | Uncertainty in the pair | 2 |
| `conditional_entropy(X given Y)` | Average uncertainty remaining about X | 1/2 |
| `conditional_entropy(Y given X)` | Uncertainty about whether the channel erases X | 1 |
| `mutual_information(X, Y)` | Information shared by X and Y | 1/2 |
| `information_gain(X given Y)` | Expected reduction in uncertainty about X from observing Y | 1/2 |

Information gain averages over all possible observations.  It equals mutual information.
Conditional entropy depends on the order of the inputs.

## Run the Example

```sh
model information --help
model information report examples/probability/information.model
model information entropy examples/probability/dice.model Die
model information joint-entropy examples/probability/information.model X and Y
model information conditional-entropy examples/probability/information.model X given Y
model information mutual-information examples/probability/information.model X and Y
model information information-gain examples/probability/information.model X from Y
model prove examples/probability/information.model
```

The [complete example] includes ten proofs.  For interactive use, run `model`, enter
`:help information` and `:load examples/probability/information.model`, then try
`:information information-gain X from Y`.  To replay the [sample session] from the project root,
start with the channel already loaded.

```sh
model repl examples/probability/information.model < examples/repl/information.repl
```

## Group Boolean Events

In [Weather], `Warm and Clear` holds only in the sunny world.  Its probability is 1/2.  `Overcast`
holds in the other two worlds, also with total probability 1/2.  Knowing either event determines the
other, so their joint entropy and mutual information are both 1 bit.

```sh
model information joint-entropy examples/probability/weather.model '(Warm and Clear)' and Overcast
model information mutual-information examples/probability/weather.model 'Warm and Clear' and Overcast
```

The CLI accepts a quoted event as a single operand.  At the MODEL prompt, use parentheses without
shell quotes.  The first `and` outside parentheses separates the two operands.

```text
:load examples/probability/weather.model
:information mutual-information (Warm and Clear) and Overcast
```

In an ontology, separate the events with a comma, as in
`mutual_information(Warm and Clear, Overcast)`.

## Choose a Distribution

- A single variable can use an existing `random_variables` table.  A fair die has entropy log₂(6),
  about 2.585 bits.
- For two variables, declare one paired table with distinct, unused variable names and numeric
  outcomes.  The row count must match the header.  Each pair can appear once.  Probabilities must
  sum to one.  MODEL derives the marginals, so `expectation(X)` works without repeating the data.
  Separate marginals alone leave dependence unspecified.
- For [weighted worlds], use Boolean events such as `entropy(Rain)` or
  `mutual_information(Rain, Cloudy)`.  Each event must have a known truth value in every
  positive-weight world.  Keep both inputs in the same representation.

Use `model lint FILE --json` to check the channel table.  A malformed outcome or probability points
to its row.  For example, changing the third mass from `1/4` to `-1/4` fails on that row.  Changing
it to `1/3` instead makes the total `13/12`.  Lint reports that total at the distribution header.
Write the row count with ASCII digits.

## Precision and Scope

Shannon entropy sums −p log₂(p) for positive probabilities.  Zero masses contribute zero.  MODEL
uses exact rational inputs and symbolic logarithms.  CLI approximations are for display.  An
unresolved symbolic comparison returns UNKNOWN.  The native syntax supports finite discrete
distributions and pairs.  Continuous entropy, larger joint tables with three or more variables, and
controlled-English translation of these measures are outside this release.

[complete example]: ../../examples/probability/information.model
[Weather]: ../../examples/probability/weather.model
[sample session]: ../../examples/repl/information.repl
[weighted worlds]: probability.md
