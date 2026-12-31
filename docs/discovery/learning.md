<!--
learning.md
model/docs/discovery

Copyright © 2026 Dagitali LLC.  All rights reserved.

An interactive lesson on building an ontology.

Maintainer Notes
- Replay shell input in order to preserve conversational context.
-->

# Interactive Ontology Learning

- [Learn a Rule About Squares](#learn-a-rule-about-squares)
- [Ask About One Object](#ask-about-one-object)
- [Search Behavior and Limits](#search-behavior-and-limits)

## Learn a Rule About Squares

Start `model` and enter the following statements.  The shell remembers that “it” refers to an
arbitrary square.

```text
A square is a rectangle.
It has four equal sides.
Is it also a rhombus?
:learn
```

The answer is UNKNOWN.  The two rules describe squares, but neither concludes Rhombus.  MODEL
proposes a new rule.

```text
?x is_a Rectangle ∧ ?x has_a equal_side_count 4 ⇒ ?x is_a Rhombus
```

Read it as “Every rectangle with four equal sides is a rhombus.” This implication is sufficient for
the original question.  It leaves open whether other shapes can be rhombuses.  MODEL temporarily
adds the candidate, checks the source, and replays a proof of the original claim.  The trial
establishes what follows **if** the candidate holds.  Deciding whether the candidate is true in the
intended domain remains a human judgment.

If the implication fits your ontology, continue with these commands.

```text
:approve 1
Why?
:assumptions
Tile is a square.
Is it a rhombus?
Why?
```

The last answer cites ASSUMPTION 1.  The explanation identifies the precise premise and the proof
steps that used it.  Ask whether Tile is a rectangle and that assumption drops out of the
explanation.  For the complete demonstration, run `model < examples/repl/learning.repl` in a POSIX
shell.

## Ask About One Object

Start with a fresh ontology and provide a rule first.

```text
:new
:rule recognize: ?x is_a Rectangle ∧ ?x has_a equal_side_count 4 ⇒ ?x is_a Rhombus
Tile is a rectangle.
Is it a rhombus?
:learn
```

MODEL asks whether to assume `Tile has_a equal_side_count 4`.  That assertion concerns only Tile.
If you have no evidence for it, use `:reject`.  The original answer stays UNKNOWN.  You can still
propose a different premise by typing `:propose` followed by one native fact or Horn rule.

To see how an approved fact affects later answers, keep the proposal pending and run these commands
instead of rejecting it.

```text
:approve 1
:assumptions
:rule assumption_1: ?x is_a Rectangle ⇒ ?x is_a Polygon
Is Tile a polygon?
Why?
:impact 1
:retract 1
Is Tile a rhombus?
Is Tile a polygon?
```

The rule deliberately shares the fact's number.  The polygon proof uses only the rectangle fact and
the new rule.  The rule name alone does not mark it as an approved assumption.  Removing the
equal-side count returns the rhombus answer to UNKNOWN.  The polygon answer remains PROVED.

| Command | Effect |
| --- | --- |
| `:learn` | Search for sufficient changes to explain the last unresolved yes/no question. |
| `:propose FACT_OR_RULE` | Test a user-supplied premise in isolation. Direct restatements of the requested fact or implication are rejected. |
| `:approve N` | Recheck the selected change, add it to the current source, and report the conditional result. |
| `:reject` | Dismiss the whole proposal list without editing the source. |
| `:assumptions` | List approved premises with their persistent assumption numbers. |
| `:impact N` | Preview what would change if assumption N were removed. |
| `:retract N` | Remove assumption N and recheck the remaining evidence. |
| `Why?` | Show approved premises used in the current derivation, followed by its proof. |
| `:undo` | Revert the last committed edit, including an approval. |
| `:save learned.model` | Write a new source file. The original file remains unchanged. |

A new question, accepted edit, alias change, source load, or undo clears pending proposals.  For
example, after `:learn` in the square example, `:infer prove Tile is_a Square` clears the rhombus
proposal.  To review it again, ask `Is every square a rhombus?` and run `:learn`.  Previously
approved assumptions remain in the source until you edit or retract them.

The number in `:approve N` selects a proposal in the current list.  For `:impact N` and
`:retract N`, use the number printed by `:assumptions`.  An ordinary assertion or `:rule` is an
explicit source edit.  Learning suggestions always require approval, including in redirected
scripts.

## Search Behavior and Limits

- Learning targets standalone signed Horn ontologies.  General quantified formulas, induction, and
  cross-module inference are outside this search.  An undeclared symbol in a typed ontology must be
  declared before it can be queried.
- MODEL works backward through matching rules and tries to fill one missing premise at a time,
  respecting shared variables.  It visits at most 64 distinct targets and presents at most five
  independently tested proposals.  Several alternatives may work.  No claim of uniqueness or
  necessity follows.
- If no rule matches the target, MODEL may propose a sufficient implication from properties of the
  subject.  This heuristic considers up to 16 candidate conditions.  A generalized rule can affect
  other individuals.  Inspect its scope carefully.  If no candidate succeeds, MODEL reports an
  unresolved condition or missing rule.
- Each approval is a native fact or named rule marked with a source comment.  Rules also have a name
  such as assumption_1.  The marks support attribution in the REPL and survive ordinary save and
  reload.  They are editable annotations, not authenticated records.  A formatter or export that
  removes comments can lose attribution.  Portable Horn certificates verify consequences under their
  embedded premises.
