<!--
causal.md
model/docs/math

Copyright © 2026 Dagitali LLC.  All rights reserved.

Causal graphs and intervention examples.

Maintainer Notes
- Preserve the distinction between observed and intervention probabilities.
-->

# Causal Inference

A fictional shop runs promotions more often when demand is high.  On promotion days, the chance of a
sale is 75%.  On other days, it is 25%.  Would running a promotion on every day increase the sale
probability by 50 percentage points compared with never running one?

**The model predicts a 20 percentage point increase.** Demand affects both promotion decisions and
sales.  To compare policies, keep the population mix of high and low demand the same under both
policies.

- [Define a Causal Graph](#define-a-causal-graph)
- [Compare Three Calculations](#compare-three-calculations)
- [Run the Example](#run-the-example)
- [Expressions and Limits](#expressions-and-limits)
- [Further Reading](#further-reading)

## Define a Causal Graph

```model
ontology: Store
version: 1
causal:
  Shop:
    source: Fictional promotion and sales example
    variables:
      Demand: 1/2
      Promotion given Demand:
        0: 1/4
        1: 3/4
      Sale given Demand, Promotion:
        00: 1/10
        01: 3/10
        10: 7/10
        11: 9/10
evaluate:
  observed: causal(Shop, Sale given Promotion)
  promoted: causal(Shop, Sale given do(Promotion))
  baseline: causal(Shop, Sale given do(not Promotion))
prove:
  - effect(Shop, Promotion on Sale) = 1/5
```

Every variable is binary.  Each probability specifies the chance of true.  Write the parents once,
in the order used by the table.  For `Sale given Demand, Promotion` the row `01` means low demand
with a promotion.  Its sale probability is 3/10.  Use one bit per parent and preserve leading zeros.
The declaration above generates the following graph.

```mermaid
flowchart TD
  Demand --> Promotion
  Demand --> Sale
  Promotion --> Sale
```

## Compare Three Calculations

| Quantity | Promotion | No promotion | Difference |
| --- | ---: | ---: | ---: |
| Observed sale probability | 3/4 | 1/4 | 1/2 |
| Sale probability under intervention | 3/5 | 2/5 | 1/5 |
| Sale probability by parent adjustment | 3/5 | 2/5 | 1/5 |

**Observation.** Conditioning on a promotion selects days that tend to have high demand.  Three
quarters of promotion days have high demand, so the observed sale probability is
\((1/4)(3/10)+(3/4)(9/10)=3/4\).

**Intervention.** `do(Promotion)` fixes the treatment and cuts the incoming arrow from Demand.  The
sale mechanism remains unchanged.  Half the days still have high demand.

**Parent adjustment.** Group the observational distribution by the treatment's parents and average
the within-group rates using each group's original population share.

| Demand | Weight | Sale with promotion | Sale without promotion |
| --- | ---: | ---: | ---: |
| Low | 1/2 | 3/10 | 1/10 |
| High | 1/2 | 9/10 | 7/10 |

The adjusted rates are \((3/10 + 9/10)/2 = 3/5\) and \((1/10 + 7/10)/2 = 2/5\).  MODEL checks these
against direct interventions and computes the risk difference \(3/5 - 2/5 = 1/5\).

## Run the Example

From the repository root, use the [full example].  Quote shell arguments containing
parentheses.

```sh
model causal --help
model causal report examples/probability/causal.model
model causal query examples/probability/causal.model Shop Sale given Promotion
model causal query examples/probability/causal.model Shop Sale given 'do(Promotion)'
model causal query examples/probability/causal.model Shop Sale given 'do(Promotion), not Demand'
model causal adjusted examples/probability/causal.model Shop Sale given Promotion
model causal adjusted examples/probability/causal.model Shop Sale given not Promotion
model causal effect examples/probability/causal.model Shop Promotion on Sale
model prove examples/probability/causal.model
```

The mixed query sets Promotion to true and then conditions on low demand.  The result is 3/10, the
rate in row `01`.  The adjusted rate of 3/5 averages over both demand levels.

The `query`, `adjusted`, and `effect` commands print an exact value followed by a JSON explanation.
The effect trace includes both treatment levels, the ordered parent list, the weight and
conditional probability for every positive-mass stratum, and the direct intervention result.
With no parents, the empty bit string denotes the single population stratum.

Replay the [REPL example] with the graph loaded.

```sh
model repl examples/probability/causal.model < examples/repl/causal.repl
```

For an interactive session, start `model` and enter these commands without shell quotes.

```text
:load examples/probability/causal.model
:help causal
:causal query Shop Sale given Promotion
:causal query Shop Sale given do(Promotion)
:causal query Shop Sale given do(Promotion), not Demand
:causal effect Shop Promotion on Sale
```

## Expressions and Limits

- `causal(G, Y)` computes the marginal probability that Y is true.  `causal(G, Y given not X)`
  conditions on X being false.  `causal(G, Y given do(X), do(not Z), W)` fixes X and Z, then
  conditions on W.  Assign each variable at most once.
- `adjusted(G, Y given X)` uses the observed treatment parents and one treatment level.
  `effect(G, X on Y)` uses both levels.  These operations require distinct treatment and outcome
  variables.
- The graph describes assumed causal mechanisms.  Exact rational enumeration covers up to 12 binary
  variables, or 4,096 assignments before interventions.  Input tables must be complete and
  probabilities must lie in [0, 1].  MODEL rejects cycles, unknown parents, and conditioning on
  zero-mass evidence.
- Parents can be declared after their children.  If a parent is missing, `model lint FILE --json`
  reports `E001` on the declaration that names it.  For example, changing `Promotion given Demand`
  to `Promotion given Missing` reports `unknown parent Missing` on that line.
- List unobserved variables under `hidden: [Demand]` beside `variables`.  MODEL sums over hidden
  variables and rejects direct queries or assignments to them.  Parent adjustment requires every
  treatment parent to be observed and the requested treatment level to have observational support in
  each positive-mass parent group.  Other identification strategies may exist.
- To try the hidden-parent case, keep only the graph from the example and add `hidden: [Demand]`.
  Direct intervention still returns a prediction using the supplied mechanisms.  The effect command
  reports that parent adjustment is unavailable.
- The checker evaluates the stated assumptions.  It does not learn a graph from data, certify the
  absence of hidden causes, or implement general symbolic do-calculus.  Use `model prove` to
  recompute numerical claims and inspect their traces.

## Further Reading

[Judea Pearl, Causal inference in statistics: An overview][Judea Pearl] discusses intervention by
truncated factorization and adjustment.

[Probability] · [Roadmap]

[Roadmap]: ../../ROADMAP.md
[full example]: ../../examples/probability/causal.model
[REPL example]: ../../examples/repl/causal.repl
[Judea Pearl]: https://ftp.cs.ucla.edu/pub/stat_ser/r350.pdf
[Probability]: probability.md
