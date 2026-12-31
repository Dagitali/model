<!--
README.md
model/docs/language

Copyright © 2026 Dagitali LLC.  All rights reserved.

Native language syntax and example declarations.

Maintainer Notes
- Preserve source headers in example source.
-->

# MODEL Language Reference · Basic Syntax

This guide covers basic blocks and tables with implicit declarations.  See [modules] for strict
declarations and imports and the [language specification] for the complete MODEL grammar.

For older files that end each statement with a period, see [period-terminated statements].

- [File Structure](#file-structure)
  - [Core Grammar](#core-grammar)
- [Sections](#sections)
- [Tables](#tables)
- [Semantics and Limits](#semantics-and-limits)

## File Structure

Use UTF-8, two spaces per level, and one entry per line.  No periods terminate statements.  Blank
lines and text after # are ignored.  Tabs are invalid in source.  A file requires one ontology
header and `version: 1`.  Add `declarations: implicit` for the syntax in this guide.  All other
sections are optional and nonempty when present.  Each section occurs once, as a block or a table.
Different sections may use different layouts.  Mapping keys are unique within each block.  Maximum
indentation depth is 64.

MODEL borrows indentation and table headers from YAML and TOON.  It has its own grammar.  Quotes,
escaping, YAML type conversion, anchors, and multiline values are unsupported.  Use underscores for
spaces in names.  No external schema or parser is needed.

### Core Grammar

The following EBNF shows the canonical header order for new files with implicit declarations.
INDENT and DEDENT mark two-space changes and NL marks the end of a line.  Spaces between tokens in
atoms are required.  Separators may have surrounding spaces.

```ebnf
file       = header, { block | table } ;
header     = "ontology:", id, NL, "version: 1", NL, "declarations: implicit", NL ;
block      = id, ":", NL, INDENT, entry, {entry}, DEDENT ;
entry      = "-", atom, NL | "-", id, NL | key, ":", scalar, NL
           | key, ":", NL, INDENT, entry, {entry}, DEDENT
           | id, [":"], NL ;
table      = id, ["[", digits, "]"], "{", id, {",", id}, "}", ":", NL,
             INDENT, row, {row}, DEDENT ;
row        = cell, {",", cell}, NL ;
atom       = [ "¬" | "not" ], unsigned ;
unsigned   = term, ("is_a" | "is a"), id
           | term, [ "has_a" | "has" ], role, term
           | term, ("∈" | "⊆"), term ;
body       = atom, {("∧" | "and"), atom} ;
implication = body, "⇒", body ;
term       = key | "?", id ;
key        = id | numeral ;
id         = letter, {letter | digit} ;
numeral    = "0" | nonzero, {digit} ;
digits     = digit, {digit} ;
letter     = "A" … "Z" | "a" … "z" | "_" ;
digit      = "0" | nonzero ;
nonzero    = "1" … "9" ;
```

Scalar and cell types depend on the section below.  A cell holds a single nonempty value without
commas.  A role is an identifier other than isa.  Infix relations additionally reserve is_a, has_a,
is, and has.  Use `is_a` or `is a` for membership.  With implicit declarations,
`Tile instance_of Circle` asserts a binary relation named `instance_of`.  It does not establish
`Tile is_a Circle`.

Names are case sensitive.  Use ∧ for conjunction to avoid ambiguity with identifiers named and.
Numbers are opaque nonnegative integer symbols.  No arithmetic is performed.

## Sections

| Section | Entry | Interpretation |
| --- | --- | --- |
| classes | - Class or nested class names | Declare a class. Each nested child is a subclass of its parent. |
| is_a | Child: Parent or Child: [P, Q] | Every Child is a member of each parent class. |
| has_a | Class then indented role: value | Every member of Class has this fixed value. |
| instances | entity: Class or Class: [a, b] | A scalar assigns one class to an entity. Brackets group entities under a class, even for one element. |
| properties | entity then indented role: value | Ground property assertion about one entity. |
| facts | - atom | Additional ground assertion. |
| rules | name then given and infer | Universally quantified implication. |
| theorems | name then given and prove | Check an implication without adding a rule. |
| proofs | - atom | Ask for a ground proof. |
| queries | name then select and where | Return distinct matching projections. |

Classes may be introduced implicitly.  Declaring a class does not assert an instance exists.  For a
nested tree, use a trailing colon on each non-leaf and indent its children.  Use is_a for extra
parents.  Cyclic inclusions are legal and imply mutual membership.  Property values accumulate
without overriding inherited values.  There is no uniqueness constraint.  “Every Car has_a engine
E1” means all cars share E1.  It cannot express the existence of a distinct engine per car.

Rules and theorems also accept if/then field pairs or a single implication after the name.
Conditions may be one atom, a conjunction, or a dash list.  Multiple rule heads expand to separate
rules.  Theorems require exactly one conclusion.  Variables in a conclusion must occur in its body.
Labels are unique across rules and theorems.  Queries select distinct bound variables separated by
commas.  Their where field uses the same body syntax.  Repeated variables implement equality of
bindings.  All commands see all rules and facts.

```model
ontology: Membership
version: 1
declarations: implicit

facts:
  - 7 ∈ B
  - B ⊆ A

rules:
  transfer:
    given:
      - ?x ∈ ?b
      - ?b ⊆ ?a
    infer: ?x ∈ ?a

queries:
  containers:
    select: ?set
    where: 7 ∈ ?set
```

The symbols ∈ and ⊆ abbreviate member_of and subset_of.  Their direction is significant.  Define
transfer and transitivity explicitly.  They are ordinary binary relations and do not automatically
interact with is_a.

## Tables

An optional row count appears before the braces.  The compiler validates the count, field names, and
row widths.  Blank lines and comments do not count.

| Header | Rows |
| --- | --- |
| is_a{subclass,superclass} | One inclusion per row |
| instances{entity,class} or facts{entity,class} | One membership per row |
| has_a{class,property,value} | One universal property per row |
| properties{entity,property,value} | One individual property per row |
| properties{number,parity,classification} | First column names the subject, remaining column names are roles |
| has_a{class,side_count,right_angle_count} | Wide table of class properties |
| rules{name,if,then} | Named implication with body and conclusion |
| theorems{name,if,then} | Named theorem with body and conclusion |

Both three-column property/value schemas are reserved for long tables.  Wide tables require unique
column names.  In a wide table, parity=Even produces a binary property, not membership in the Even
class.

```text
rules[2]{name,if,then}:
  transfer,?x ∈ ?b ∧ ?b ⊆ ?a,?x ∈ ?a
  transitivity,?a ⊆ ?b ∧ ?b ⊆ ?c,?a ⊆ ?c
```

## Semantics and Limits

The shared representation uses (isa, entity, class) and (role, subject, object) triples.  An
inclusion becomes a one-premise Horn clause.  A class property becomes a clause with a constant
value.  General rules produce the same form.  Facts are deduplicated.  Forward chaining derives new
ground atoms until the finite set stops growing.  Large joins may consume substantial time and
memory.

Each theorem substitutes fresh constants for its variables, adds temporary hypotheses, then runs
inference in isolation.  No input can mention a fresh constant.  Substitution therefore generalizes
the derivation.  The verifier checks each step against already established premises.  A trace shows
one valid derivation.

Use `¬` or `not` to state an explicit negative fact.  For example, given only
`not Tile is_a Circle`, the goal `Tile is_a Circle` is `DISPROVED`, while `Tile is_a Square` is
`UNKNOWN`.  A missing fact does not establish its opposite.  If both signs of a fact are given or
derived, MODEL rejects the inconsistent premises.  See [explicit negation] for the proof and
certificate rules.

Only the documented sections are implemented.  Imports, type checking, external serialization
standards, and unrestricted natural-language translation are outside this subset.  Each file is
self-contained.

[language specification]: ../../spec/SPEC.md
[explicit negation]: ../../spec/SPEC.md#explicit-negation-and-three-outcomes
[period-terminated statements]: legacy.md
[modules]: modules.md
