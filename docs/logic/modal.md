<!--
modal.md
model/docs/logic

Copyright © 2026 Dagitali LLC.  All rights reserved.

Modal reasoning over finite worlds.

Maintainer Notes
- Check accessibility relations when revising example verdicts.
-->

# Modal Logic on Finite Frames

See [Knowledge and belief] for agent-specific alternatives and nested claims.

- [Start with the Weather](#start-with-the-weather)
- [Valuations and Results](#valuations-and-results)
- [Formula Reference](#formula-reference)
- [Frame Validity and Countermodels](#frame-validity-and-countermodels)
- [Context, Time, and Mathematics](#context-time-and-mathematics)
- [Hypothetical Scenarios](#hypothetical-scenarios)
- [Controlled English](#controlled-english)

## Start with the Weather

Run these commands after `uv sync` in the repository root.

```sh
uv run model prove examples/modal/weather.model
uv run model modal ask examples/modal/weather.model Actual 'contingently Raining'
uv run model modal ask examples/modal/weather.model Alternative 'actually Raining'
```

In [weather.model] Actual can access itself and Alternative.  Both are cloudy.  Rain holds at Actual
and fails at Alternative.  From Actual, cloudiness is necessary and rain is contingent.  From
Alternative, rain fails locally but holds at the designated actual world.

```model
ontology: Weather
version: 1
modal:
  actual: Actual
  system: S4
  valuation: complete
worlds:
  Actual:
    facts: [Raining, Cloudy]
  Alternative:
    facts:
      - Cloudy
      - ¬Raining
accessibility:
  Actual: [Actual, Alternative]
  Alternative: [Alternative]
prove:
  Actual:
    - necessarily Cloudy
    - possibly Raining
    - contingently Raining
    - impossibly Sunny
```

Declare a world without premises using `facts: []`.  The inline list holds identifiers.  Use an
indented list for formulas or negated facts.  Choose the actual world explicitly when possible.
Otherwise MODEL uses Actual if present, then the first declared world.  Omitted rows in
accessibility have no outgoing edges.  The listed graph is fixed and edges are never added to repair
a frame.

Use `model lint FILE --json` to locate a frame error.  For example, changing the second
accessibility row above to `Alternative: [Alternative, Missing]` reports an unknown world on that
row.  MODEL checks that targets exist before testing symmetry or transitivity.  For a missing edge,
the diagnostic points to the row that needs the edge, or to the world declaration if the row is
absent.  If the frame comes from an imported module, lint reports that module’s path and line.

Lint locates malformed formulas and invalid references such as an unknown agent at the list item in
`facts`, `prove`, `laws`, or a counterfactual.  For example, replace `- necessarily Cloudy` above
with `- necessarily`.  The operator needs an operand, so lint reports an incomplete modal expression
on that line.  An inline fact list shares one location, the `facts` field.

## Valuations and Results

The default **open** valuation admits every assignment consistent with the premises.  A world may
have formulas as premises, including implications and modal expressions.  **Complete** accepts
signed Boolean facts and named memberships.  It sets each unlisted Boolean atom to false at that
world.  This convention does not assign integer values.  Inconsistent premises are rejected.

- PROVED means every admissible assignment satisfies the goal.
- REFUTED means every admissible assignment falsifies the goal.
- UNKNOWN without a solver diagnostic means both outcomes are possible.  The countermodel shows an
  assignment making the goal false.

If a goal check times out, MODEL returns UNKNOWN with a `reason`.  If it already found a
countermodel, it includes that assignment too.  A countermodel alone establishes that the goal can
be false.  Refuting a local goal also requires ruling out every satisfying assignment.  An
inconclusive premise check stops validation before MODEL can issue a goal verdict.

The [open version] intentionally leaves impossibly Sunny unresolved.  Compare revisions of the
bundled database.

```sh
db=examples/modal/weather.modeldb
uv run model db modal "$db" Weather Actual 'impossibly Sunny' --at 1
uv run model db modal "$db" Weather Actual 'impossibly Sunny' --at 2
```

Revision 1 returns UNKNOWN.  Revision 2 returns PROVED.  The same API in Python is
`db.modal("Weather", "Actual", "impossibly Sunny", at=2)`.  A revision number or timestamp selects
the stored frame.  Local facts stay out of timeless database rows.  The query evaluates its formula
against the saved frame.  Use `model prove` to run all declared goals, laws, and scenarios.  The
`model modal ask` and `model db modal` commands return JSON and exit with 0 for any completed query,
including a REFUTED or UNKNOWN result.  The `model prove` command exits with 1 if any obligation is
unresolved or refuted.

## Formula Reference

At world w let R(w) be its accessible worlds.  Truth is evaluated under one assignment at a time.

| Spelling | Alternate spelling | Truth condition |
| --- | --- | --- |
| necessarily P | □P or []P | P holds at every member of R(w). |
| possibly P | ◇P or <>P | P holds at some member of R(w). |
| impossibly P | ¬◇P or !<>P | No member of R(w) satisfies P. |
| contingently P | ◇P ∧ ◇¬P | Both outcomes occur among the successors in the same assignment. |
| actually P | @P | P holds at the designated actual world. |

An empty successor set makes necessity true and possibility false.  Modal possibility carries no
probability.  An unassigned proposition may be undecided even when the frame has exactly one
successor.  Contingency then fails because no single assignment gives that successor both truth
values.

MODEL validates the entire formula before applying these rules.  For example, with `domain: [Alice]`
at a world with no successors, `necessarily Teacher(Alice)` is PROVED.  `necessarily Teacher(Bob)`
is an input error because Bob is outside the declared domain.  Class inclusion still requires a
nonempty domain, and agent names must be declared even inside a nested formula that reaches no
worlds.

Prefix operators bind most tightly, followed by `∧`, `∨`, `⇒`, and `⇔`.  Implication associates to
the right.  The other binary connectives associate to the left.  For example, `P ⇒ Q ⇒ R` means
`P ⇒ (Q ⇒ R)`.  ASCII forms include `not`, `and`, `or`, `implies`, `iff`, `!`, `&`, `|`, `->`, `=>`,
`<->`, and `<=>`.  Atoms are Boolean names, unary membership such as `Teacher(Alice)`, class
inclusion such as `Square ⊆ Rectangle`, or comparisons between a named integer and a literal.  Use
`subset_of` for ASCII inclusion.  Names are case-sensitive.

## Frame Validity and Countermodels

| System | Required edges |
| --- | --- |
| K (default) | Any declared relation |
| D | At least one successor per world |
| T | Every world reaches itself |
| B | Reflexive and symmetric |
| S4 | Reflexive and transitive |
| S5 | Reflexive, symmetric, and transitive |

A laws list checks each expression at **every world under every valuation on the supplied finite
frame**.  This deliberately ignores the world's asserted facts and complete defaults.  A single
falsifying assignment refutes a law.  A successful result on one graph does not establish validity
over every possible frame in the system.

```sh
uv run model prove examples/modal/nontransitive.model
```

This [negative example] exits with 1.  The T graph contains A → B and B → C but lacks A → C.  All
worlds reach themselves.  Assign P true at A and B and false at C.  At A, □P is true while □□P is
false.  Changing only the system to S4 makes the frame invalid.  The diagnostic identifies the
missing edge.  Countermodels show relevant assignments, edges, actual world, and domain.  Unused
atoms may be omitted.  Solver support lists are explanations rather than portable proof
certificates.

## Context, Time, and Mathematics

- [structures.model] uses `context` to import local assumptions and all their ancestors into one
  world.  Sibling assumptions remain isolated.  A context and world must have different names.  The
  numeric angle-sum claims here are assumptions.  No geometry laws are built in.
- [history.model] uses `at` with a Gregorian date to load local, positive class memberships from the
  corresponding timeline snapshot, including inherited memberships.  Other predicates and unrelated
  global facts do not enter a world automatically.  Dates do not create accessibility edges.  A
  world needs a dated timeline to use `at`.  An invalid date such as `at: 2024-02-30` produces
  `E001` on that field.
- [shapes.model] declares a finite domain under modal.  Inclusion means that every listed member
  satisfying the left class satisfies the right class at the same world.  Inclusion requires a
  nonempty domain.  Membership names must lie in that domain if one is specified.  An individual has
  the same name across worlds but its memberships may vary.

## Hypothetical Scenarios

Each named counterfactual has assuming and infer lists.  The optional from field defaults to the
actual world.

1. With local rules and no selection, MODEL uses an isolated open valuation over the frame.  Only
   the stated assumptions and rules are available.  The WetGround example includes Raining ⇒
   GroundWet.  No conclusion is committed to Actual.
2. With `select: accessible`, the [selection example] filters the successors of the origin by the
   assumptions and any local rules.  At least one compatible successor must be possible.  The
   conclusion must hold at every compatible successor in each assignment admitting a match.  MODEL
   reports an error if none can match.  If the solver cannot determine whether any successor
   matches, the scenario returns UNKNOWN with the solver's reason.

The only supported selection policy is `accessible`.  Write `assuming`, `infer`, and any local
`rules` as nonempty indented lists.  A scenario without a selection policy or rules is rejected.
Neither mode chooses a closest world or infers causal laws.

## Controlled English

```sh
uv run model modal encode 'Necessarily, every square is a rectangle.'
uv run model modal decode '¬◇Student(Alice)'
uv run model modal roundtrip 'If it rains, the ground must be wet.'
```

The position of a modal prefix determines its scope.  Compare these two round trips.

```sh
uv run model modal roundtrip 'If necessarily, P, then Q.'
uv run model modal roundtrip 'Necessarily, if P, then Q.'
```

The first sentence gives `(□P ⇒ Q)`.  Only the premise is necessary.  The second gives
`□(P ⇒ Q)`.  The entire implication is necessary.  In a nested conditional, each `then` completes
the innermost unfinished `if`.  For example, “If P, then if Q, then R.” gives `(P ⇒ (Q ⇒ R))`.

These commands translate one formula fragment.  Supply the frame and domain in the ontology where
the formula is used.  The round trip verifies the normalized syntax tree.  In Python use
`encode_modal` and `decode_modal` from `modellang_core`.  Supported phrases include “Alice might be
a teacher”, “Alice must be a person”, “Alice cannot be a student”, modal prefixes, and the
rain/wet-ground conditional.  Probability expressions and arbitrary prose are outside this grammar.
Use `model modal` explicitly because the earlier general English translator treats “might” as
tentative evidence.

[history.model]: ../../examples/modal/history.model
[negative example]: ../../examples/modal/nontransitive.model
[open version]: ../../examples/modal/open.model
[selection example]: ../../examples/modal/selection.model
[shapes.model]: ../../examples/modal/shapes.model
[structures.model]: ../../examples/modal/structures.model
[weather.model]: ../../examples/modal/weather.model
[Knowledge and belief]: agents.md
