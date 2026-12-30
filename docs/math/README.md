<!--
README.md
model/docs/math

Copyright © 2026 Dagitali LLC.  All rights reserved.

Mathematical structures and worked language examples.

Maintainer Notes
- Check declarations against the documented syntax.
-->

# Mathematical Structures

Use the Z3 bindings described in README.md.  The files in examples/math are
complete programs.  Copy one, change a premise, and run it with
`python3 model.py run filename.model`.

- [A First Experiment](#a-first-experiment)
- [Declarations](#declarations)
  - [Sets and Products](#sets-and-products)
  - [Functions and Relations](#functions-and-relations)
- [Arithmetic and Quantification](#arithmetic-and-quantification)
- [Proof Boundaries and Diagnostics](#proof-boundaries-and-diagnostics)
- [MAT 103 Discussion Prompts](#mat-103-discussion-prompts)

## A First Experiment

```model
ontology: Squares
version: 1

sets:
  X: {-2, -1, 0, 1, 2}
  Y: {0, 1, 2, 3, 4}

functions:
  square:
    domain: X
    codomain: Y
    rule: ?x ↦ ?x^2

evaluate:
  outputs: range(square)
  unused: Y ∖ range(square)

theorems:
  misses_values: range(square) ⊂ codomain(square)
  collision: square(-2) = square(2)
```

The outputs are {0, 1, 4}. The unused values are {2, 3}. Remove 2 and 3 from Y. The same function graph now covers its codomain, so misses_values is REFUTED. Remove 4 instead and the declaration is invalid because an output falls outside Y.

## Declarations

Each section is optional and appears at most once.  Put finite data declarations before expressions
that use them.  Use one entry per line with two spaces per level.  A name must be a fresh local
identifier.  Avoid reserved operators, types, Boolean literals, and builtin names.  References to
mathematical names exported by a direct import use alias.name.

| Section | Example entry | Meaning |
| --- | --- | --- |
| numbers | third: 1 / 3 | Exact rational value |
| sets | A: {1, 2, 3} | Finite set, duplicates removed |
| tuples | t: (3, 2, 1) | Ordered tuple of at least two elements |
| functions | See Squares above | Total mapping between finite sets |
| binary_relations | See below | Finite graph of ordered pairs |
| evaluate | count: card(A) | Display a calculation when run |
| axioms, lemmas, theorems | identity: 1/3 + 1/6 = 1/2 | Closed proposition |

An evaluate label describes an output. To reuse a result, bind it under numbers, sets, or tuples.
Finite data may contain exact numbers, nested finite sets, and tuples. A tuple preserves order and
multiplicity. A set ignores both. Parentheses around one term group an expression. Use {} or
∅ for the empty set.

### Sets and Products

| Expression | Meaning |
| --- | --- |
| x ∈ A, x ∉ A | Membership, nonmembership |
| A ⊆ B, A ⊂ B | Subset, proper subset |
| A ∪ B, A ∩ B | Union, intersection |
| A ∖ B | Set difference |
| complement(A, U) | U ∖ A, requiring A ⊆ U |
| A × B | Cartesian product of ordered pairs |
| card(A) | Number of distinct elements |

A × B × C groups as (A × B) × C and contains nested pairs.  The flat triple (1,2,3) differs from
((1,2),3).  ASCII alternatives include in, subset, union, intersect, and product(A,B).  A Cartesian
product is limited to 10,000 pairs.

### Functions and Relations

```text
functions:
  f:
    domain: {1, 2}
    codomain: {3, 4}
    graph: {(1,3), (2,3)}

binary_relations:
  le:
    on: {1, 2, 3}
    rule: (?x, ?y) ↦ ?x ≤ ?y
```

Give either a graph or a rule.  The ASCII spelling of ↦ is ->.  A function rule maps one input to an
output.  Every domain element must have exactly one output in the codomain.  Repeated identical
graph pairs count once.  A relation rule maps two inputs to a Boolean.  Use on for a common carrier
or specify domain and codomain separately.  Relation graphs may omit inputs and may relate one input
to several outputs.

Use f(1) for application, le(1,2) for a truth value, and image(f,{1,2}) for an image. domain,
codomain, range, and graph accept a named function or relation. For a relation, domain means the
declared source set. Range always means the attained outputs.

| Property on X | Test for the graph R |
| --- | --- |
| reflexive(R) | Every x in X has (x,x) in R. |
| symmetric(R) | Every (x,y) in R has (y,x) in R. |
| antisymmetric(R) | If both directions occur, then x = y. |
| transitive(R) | If (x,y) and (y,z) occur, then (x,z) occurs. |

These four tests require equal source and target sets.  The identity relation is both symmetric and
antisymmetric.  The binary_relations section uses finite data.  The existing relations section
declares open-world ontology predicates with class signatures.

## Arithmetic and Quantification

Decimal literals and division of constants use exact rational arithmetic.  Write 0.5 with a leading
zero.  Use * for numeric multiplication and × for products of sets.  A divisor must be a nonzero
constant.  Powers use constant integer exponents from 0 through 1000.  The exponent-zero convention
yields 1, including 0^0.  Very large constant powers are rejected. abs accepts finite numeric
values.

Highest to lowest binding strength:

1. Calls, parentheses, sets, and tuple literals
2. Exponentiation ^ or **, associating right
3. Unary + and -
4. Multiplication * and division / or ÷
5. Addition and subtraction
6. Cartesian product ×
7. Intersection ∩
8. Union ∪ and difference ∖
9. Membership, subset, and numeric comparisons including =, ≠, <, ≤, >, ≥
10. Negation ¬, conjunction ∧, disjunction ∨, implication ⇒, and biconditional ⇔ in that order

Use conjunction for a two-sided comparison.  Write 0 ≤ ?x ∧ ?x ≤ 1.  Each quantifier binds one
variable and extends to the end of its scope.  Nest quantifiers for several variables.

| Domain | Numeric interpretation |
| --- | --- |
| Natural or ℕ | Integers greater than or equal to zero |
| Integer or ℤ | All integers |
| Rational or ℚ | Integer numerator divided by a strictly positive integer denominator |
| Real or ℝ | Z3 real arithmetic, including irrational witnesses |

MODEL includes zero in the natural numbers.  The smallest element of `Natural` (ℕ) is 0.  For an
attribute that must be at least 1, use `PositiveInteger`.  For example, a count of children can be
zero, while a position in a list numbered from 1 must be positive.

In a mathematical formula, quantify over `Natural` and restrict the claim to positive values with
`?n > 0`.  The attribute range `PositiveInteger` and the notation ℕ⁺ are not quantifier domains.
The `positive` theorem below checks that every positive natural number has a natural predecessor.

```model
ontology: NumericDomains
version: 1

theorems:
  zero: 0 ∈ ℕ
  minimum: ∀ ?n ∈ ℕ. ?n ≥ 0
  positive: ∀ ?n: Natural. ?n > 0 ⇒ ?n - 1 ∈ ℕ
  finite: ∀ ?x ∈ {1, 2, 3}. ?x < 4
  integers: forall ?n: Integer. ?n * (?n + 1) >= 0
  rationals: ∀ ?q ∈ ℚ. ?q + ?q = 2 * ?q
  reals: ∃ ?r ∈ ℝ. ?r^2 = 2
```

Finite quantifiers enumerate the specified elements.  Universal quantification over the empty set is
true and existential quantification is false.  Quantifiers over the four numeric domains are
symbolic.  No numeric sampling is used.  The prover can establish existence without producing a
decimal approximation.  The hierarchy ℕ ⊂ ℤ ⊂ ℚ ⊂ ℝ is built in.  Express each inclusion as its own
comparison.  Numeric domains cannot be enumerated for products or function tables.

## Proof Boundaries and Diagnostics

Use evaluate for concrete computations.  Use axioms, lemmas, or theorems for symbolic numeric
formulas.  The same file can include ontology statements.  Each formula is parsed as one language
fragment.  Avoid combining ontology predicates and mathematical expressions inside a single formula.
Typed attributes use scalar types.  Mathematical numbers are a separate expression system.  The
basic English encoder emits implicit declarations.

The finite evaluator calculates concrete expressions before Z3 sees the resulting proposition.
Finite tables cannot be applied to an unbounded symbolic variable.  Use a finite binder such as ∀ ?x
∈ X.  Z3 handles the remaining numeric formulas, subject to the existing solver time limit.
Nonlinear and quantified problems can be inconclusive.  A support label identifies premises or
built-in reasoning, not a standalone formal certificate.

The check action validates declarations and premise consistency.  The run action additionally prints
evaluated values and attempts proof obligations.  The ir action exports normalized finite values and
formula trees.  The format action preserves mathematical blocks.  Keep relative imports in the same
directory.  Use small trusted examples because nested finite quantifiers can multiply the amount of
work.

## MAT 103 Discussion Prompts

- Sets: Predict the intersection before running sets.model.  Which part of De Morgan’s law requires
  the universal set?
- Functions: In functions.model, compare the range with the codomain.  Which two inputs share an
  output?
- Relations: In relations.model, add the reverse pair (2,1) to the graph of ≤.  Which properties
  survive?  Include the rest of the original graph when replacing the rule.
- Number systems: In numbers.model, change the square-root existential from ℝ to ℤ.  Why does the
  proof status change?
