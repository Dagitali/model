<!--
language-comparison.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Compare four ways to reason about the same classification problem.

Maintainer Notes
- Keep the tile example aligned with the Quickstart and distinguish proposed integrations.
-->

# Prolog, SQL, Lean, and MODEL

Every square is a rectangle.  Every rectangle is a quadrilateral.  Tile is a square.  Which language
should you reach for?  It depends on what you want back.

| Language | Question | Main benefit |
| --- | --- | --- |
| Prolog | Which objects satisfy the rules? | Search for solutions by binding variables. |
| SQL | Which rows meet the criteria? | Combine and filter data using an optimized query plan. |
| Lean | Does the argument hold for every square? | Check a general proof against explicit assumptions. |
| MODEL | Why is Tile a quadrilateral? | Trace a conclusion to readable facts and rules. |

- [Prolog Finds Solutions](#prolog-finds-solutions)
- [SQL Retrieves Matching Rows](#sql-retrieves-matching-rows)
- [Lean Checks a General Proof](#lean-checks-a-general-proof)
- [MODEL Explains a Conclusion](#model-explains-a-conclusion)
- [What Remains Unknown](#what-remains-unknown)
- [How the Languages Can Work Together](#how-the-languages-can-work-together)

## Prolog Finds Solutions

Save these clauses in a Prolog file and load it into a session.

```prolog
square(tile).
rectangle(X) :- square(X).
quadrilateral(X) :- rectangle(X).
```

Ask `?- quadrilateral(X).` and Prolog binds `X = tile`.  The same predicate also lets you test a
particular candidate with `?- quadrilateral(tile).` Unification matches the goal to a rule.  If
several objects qualify, [backtracking] lets you request additional solutions.

## SQL Retrieves Matching Rows

This query defines two small relations inline.  The recursive step joins each known category to its
parent.  Use the same query with stored tables by replacing the two `VALUES` clauses with your data
sources.

```sql
WITH RECURSIVE
  objects(item, category) AS (VALUES ('Tile', 'Square')),
  parents(child, parent) AS (
    VALUES ('Square', 'Rectangle'), ('Rectangle', 'Quadrilateral')
  ),
  hierarchy(item, category) AS (
    SELECT item, category FROM objects
    UNION
    SELECT h.item, p.parent
    FROM hierarchy AS h
    JOIN parents AS p ON p.child = h.category
  )
SELECT item FROM hierarchy WHERE category = 'Quadrilateral';
```

The result is one row containing `Tile`.  A [recursive query] makes the traversal explicit.  The
[query planner] chooses how to execute the joins.  To count matching items instead, replace the
final `SELECT item` with `SELECT COUNT(*)`.

## Lean Checks a General Proof

In Lean, represent each shape category as a property of an object.  The two rules become hypotheses
of a theorem, and the proof works for any object `x`.

```lean
theorem square_is_quadrilateral {α : Type}
    (Square Rectangle Quadrilateral : α → Prop)
    (h₁ : ∀ x, Square x → Rectangle x)
    (h₂ : ∀ x, Rectangle x → Quadrilateral x)
    (x : α) (hx : Square x) : Quadrilateral x :=
  h₂ x (h₁ x hx)
```

Read the proof from the inside out.  The expression `h₁ x hx` establishes that `x` is a rectangle.
Applying `h₂` to that evidence establishes that it is a quadrilateral.  The [Lean kernel] checks the
argument.  The two classification rules remain assumptions.

## MODEL Explains a Conclusion

Enter these lines in the [MODEL REPL].  The first three define the facts and rules available to the
reasoning engine.  The last two ask for a conclusion and its justification.

```text
Every square is a rectangle.
Every rectangle is a quadrilateral.
Tile is a square.
Is Tile a quadrilateral?
Why?
```

MODEL reports `PROVED Tile is_a Quadrilateral`.  The explanation shows where each rule enters the
argument.

```mermaid
flowchart TD
    A["Tile is a square"] --> C["Tile is a rectangle"]
    B["Every square is a rectangle"] --> C
    C --> E["Tile is a quadrilateral"]
    D["Every rectangle is a quadrilateral"] --> E
```

The square rule gives the intermediate conclusion that Tile is a rectangle.  The rectangle rule then
establishes the claim.  This step-by-step explanation lets a reader check which premises a
particular answer depends on.

## What Remains Unknown

Now ask `Is every rectangle a square?` The rules only go one way.  Tile satisfies both properties,
so it provides no counterexample.  MODEL reports `UNKNOWN`.

| Language | How to interpret an unsuccessful attempt |
| --- | --- |
| Prolog | Finite failure means the goal found no solution.  Negation as failure succeeds in that case. |
| SQL | An empty result means no rows matched.  SQL's `UNKNOWN` can arise in comparisons involving `NULL`. |
| Lean | A failed proof attempt leaves the proposition open.  Its negation also requires proof. |
| MODEL | `UNKNOWN` means neither the claim nor its opposite was established.  `DISPROVED` requires evidence against the claim. |

A rectangle explicitly known to be **outside** the class of squares would refute the converse.  A
rectangle whose square status is missing would leave it open.  Try the [first ontology tutorial] to
compare the outcomes.

## How the Languages Can Work Together

Consider a quality inspection system.  SQL retrieves observations, Prolog searches for candidate
classifications, MODEL explains decisions, and Lean checks selected formal claims.

```mermaid
flowchart LR
    S["SQL"] -->|Observations| M["MODEL"]
    M -->|Constraints| P["Prolog"]
    P -->|Candidates| M
    M -->|Supported claims| L["Lean"]
    L -->|Verification reports| M
    M -->|Conclusions and reasons| U["Reviewer"]
```

This diagram proposes an application design.  MODEL already provides [Lean interchange] for
supported declarations.  The SQL and Prolog arrows describe adapters an application would supply.
Preserve missing observations as unknown and check candidate classifications before using them as
facts.  A verified proof still depends on the accuracy of those facts.

[MODEL REPL]: ../README.md#quickstart
[Lean kernel]: https://lean-lang.org/doc/reference/latest/Elaboration-and-Compilation/
[query planner]: https://www.postgresql.org/docs/current/planner-optimizer.html
[recursive query]: https://www.postgresql.org/docs/current/queries-with.html
[backtracking]: https://www.swi-prolog.org/pldoc/man?predicate=findall/3
[Lean interchange]: interop/lean.md
[first ontology tutorial]: tutorials/first-ontology.md
