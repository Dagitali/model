<!--
advanced.md
model/docs/logic

Copyright © 2026 Dagitali LLC.  All rights reserved.

Executable evaluations of four isolated reasoning fragments.

Maintainer Notes
- Keep examples executable with doctest from the repository root.
- Document counterexamples and promotion criteria for each fragment.
-->

# Advanced Logic Prototypes

These four experiments run independently in a source checkout.  They add no MODEL syntax, engine
selection, SDK exports, or proof certificates.  Their results never become classical premises.  Use
Python 3.13 or later from the repository root to replay all examples.

```sh
python -m doctest -v docs/logic/advanced.md
```

- [Description Logic](#description-logic)
- [Temporal Logic](#temporal-logic)
- [Deontic Logic](#deontic-logic)
- [Defeasible Logic](#defeasible-logic)
- [Promotion Criteria](#promotion-criteria)

## Description Logic

[Classification] computes the least closure of positive memberships under A ⊑ B and ∃r.A ⊑ B.  The
second rule requires a known edge to a member of A.  Each individual and concept is an opaque name.
With n individuals and c concepts, at most n × c memberships can enter the worklist.

```pycon
>>> from tools.prototype_description import classify
>>> types = {('Jo', 'Student')}
>>> edges = {('Lee', 'teaches', 'Jo')}
>>> rules = {('teaches', 'Person', 'Teacher')}
>>> sorted(classify(types, {('Student', 'Person')}, edges, rules))
[('Jo', 'Person'), ('Jo', 'Student'), ('Lee', 'Teacher')]
>>> classify(types, set(), edges, rules)
{('Jo', 'Student')}

```

Removing the inclusion leaves Jo's personhood unknown.  The edge alone cannot classify Lee.  The
fragment creates no witnesses and supports neither negative constraints nor arbitrary concept
expressions.  Before extending it, compare its closure with existing Horn derivations and specify
how anonymous witnesses would affect termination.

## Temporal Logic

[Response monitoring] checks G(trigger → F reply) on a nonempty sequence of Boolean pairs.  A reply
discharges every outstanding trigger, including one at the same position.  The monitor needs one
pass and stores the earliest unanswered index.  An unfinished prefix always stays pending because a
continuation can introduce another trigger.

```pycon
>>> from tools.prototype_temporal import response
>>> trace = [(False, True), (True, False)]
>>> response(trace, complete=True)
('violated', 1)
>>> response(trace, complete=False)
('pending', 1)
>>> response(trace + [(False, True)], complete=True)
('satisfied', None)

```

An earlier reply cannot satisfy a later trigger.  There are no deadlines, paired identifiers, or
infinite traces.  The existing [interval queries] use dated facts.  Connecting those facts to this
monitor would require explicit rules for ordering observations and closing a trace.

## Deontic Logic

[Duty classification] evaluates one action in a nonempty set of ideal alternatives with complete
Boolean valuations.  Occurrence in every alternative makes the action required.  Absence from every
alternative makes it forbidden.  Both required and optional actions are permitted.

```pycon
>>> from tools.prototype_deontic import duty
>>> duty({'RouteA': True, 'RouteB': True})
'required'
>>> duty({'RouteA': True, 'RouteB': False})
'optional'
>>> duty({'RouteA': False, 'RouteB': False})
'forbidden'

```

One permitting alternative cannot establish an obligation.  An empty set raises an error to avoid
vacuously requiring and forbidding the same action.  Actual conduct is independent of ideal conduct.
There are no nested duties, reparations, or conflicting norm sets.  Define how ideal alternatives
are selected and how violations are reported before considering integration.

## Defeasible Logic

[Ranked defaults] concern one ground claim, here whether a particular bird flies.  A rule supplies a
trigger, integer priority, and polarity.  Only the greatest applicable priority counts.
Disagreement at that priority blocks either conclusion.  An explicit strict value takes precedence.

```pycon
>>> from tools.prototype_defeasible import conclude
>>> rules = [('Bird', 1, True), ('Penguin', 2, False)]
>>> conclude(set(), rules)
'unknown'
>>> conclude({'Bird'}, rules)
'supported'
>>> conclude({'Bird', 'Penguin'}, rules)
'opposed'
>>> conclude({'Bird', 'Penguin'}, rules + [('Bird', 2, True)])
'conflict'
>>> conclude({'Bird'}, rules, strict=False)
'opposed'

```

Adding a fact can withdraw support.  Missing support cannot establish the opposite.  There is no
rule chaining, implicit specificity, or conflict resolution between strict facts.  Any future
integration must track dependencies and invalidate conclusions when priorities or facts change.

## Promotion Criteria

Keep all four experimental.  Classification and response monitoring have finite, directly testable
bounds.  Duty classification still requires a policy for ideal worlds, and ranked defaults require a
policy for retraction.  Before promoting any fragment, specify its input diagnostics, evidence, and
interaction with [reasoning profiles].  Replay the counterexamples and compare results with an
independent reference on small inputs.  Preserve uncertainty when a check cannot finish.

[Ranked defaults]: ../../tools/prototype_defeasible.py
[Duty classification]: ../../tools/prototype_deontic.py
[Classification]: ../../tools/prototype_description.py
[Response monitoring]: ../../tools/prototype_temporal.py
[reasoning profiles]: reasoning.md#reasoning-profiles
[interval queries]: temporal.md
