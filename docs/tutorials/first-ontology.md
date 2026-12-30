<!--
first-ontology.md
model/docs/tutorials

Copyright © 2026 Dagitali LLC.  All rights reserved.

First proof, explicit negation, and inspection of supporting evidence.

Maintainer Notes
- Check results against the negation example and Python API.
-->

# Prove Your First Ontology

Use Python 3.13 or later with `modellang-core` installed in your [Python environment].  Start in an
empty directory.  You will prove that a square tile is outside the class of circles and see why the
same evidence leaves a question about rectangles open.

- [Write the Ontology](#write-the-ontology)
- [Prove the Example Claims](#prove-the-example-claims)
- [Ask the Opposite Question](#ask-the-opposite-question)
- [Investigate an Unknown Answer](#investigate-an-unknown-answer)

## Write the Ontology

Save the following as `negation.model` in UTF-8.  This is also the [negation example] in the
repository.  Keep the indentation and the symbols for negation (`¬`), conjunction (`∧`), and
implication (`⇒`).

```model
ontology: Shapes
version: 1
declarations: implicit

facts:
  - Tile is_a Square
  - ¬Tile has_a sides 3
rules:
  exclude: ?x is_a Square ⇒ ¬?x is_a Circle
  record: ?x is_a Square ∧ ¬?x is_a Circle ⇒ ?x is_a NonCircularSquare
proofs:
  - ¬Tile is_a Circle
  - Tile is_a NonCircularSquare
queries:
  noncircles:
    select: ?x
    where: ¬?x is_a Circle
```

The first fact makes Tile a square.  The rule `exclude` says that every square is outside the class
of circles.  The variable `?x` stands for the same object on both sides of the rule.  The rule
`record` needs both a square and explicit evidence that it is outside the circle class.

## Prove the Example Claims

Run these commands in the directory containing the file.

```sh
model lint negation.model
model prove negation.model
```

Look for `PROVED ¬Tile is a Circle` and `PROVED Tile is a NonCircularSquare`.  Read the numbered
steps under the second result.  The last step cites `record` and refers back to the square fact and
the conclusion from `exclude`.

## Ask the Opposite Question

Start Python in the same directory and enter the following code.

```python
from modellang_core import v1

path = 'negation.model'
answer = v1.ask('Tile is_a Circle', file=path)
assert answer['status'] == 'DISPROVED'
selection = v1.select('?x where ¬?x is_a Circle', file=path)
assert selection['rows'] == [['Tile']]
```

Both assertions should pass silently.  The first asks whether Tile is a circle.  MODEL can disprove
that claim because it proved the opposite.  The second asks for all objects known to be outside the
circle class.  Only Tile qualifies.

## Investigate an Unknown Answer

Continue in the same Python session.

```python
print(v1.ask('Tile is_a Rectangle', file=path)['status'])
```

Expect `UNKNOWN`.  This file contains no rule connecting squares to rectangles.  Add the line
`  inclusion: ?x is_a Square ⇒ ?x is_a Rectangle` under `rules:`, aligned with `exclude`.  Save the
file and repeat the last Python command.  The answer becomes `PROVED`.

Explore more questions in the [REPL] or try the [worked examples].

[Python environment]: ../../MANUAL.md#install-model
[negation example]: ../../examples/negation.model
[REPL]: ../interactive/repl.md
[worked examples]: ../worked-examples.md
