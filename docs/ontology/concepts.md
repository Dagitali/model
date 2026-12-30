<!--
concepts.md
model/docs/ontology

Copyright © 2026 Dagitali LLC.  All rights reserved.

Class and property extraction with explanations.

Maintainer Notes
- Verify generated statements against the source passage.
-->

# Classes, Properties, and Explanations

- [Start with an Argument](#start-with-an-argument)
- [Define Properties Once](#define-properties-once)
- [Necessary and Sufficient Conditions](#necessary-and-sufficient-conditions)
- [Parts and Dependencies](#parts-and-dependencies)
- [Distinguish an Empty Class from a Contradiction](#distinguish-an-empty-class-from-a-contradiction)
- [Diagnose a Contradiction](#diagnose-a-contradiction)
- [Controlled English and Round Trips](#controlled-english-and-round-trips)

## Start with an Argument

> Every square is a rectangle. Every rectangle is a quadrilateral. ABCD is a square. Prove that ABCD is a quadrilateral.

Run these commands from the extracted project after `uv sync`.

```sh
uv run model encode --concepts examples/concepts/classes.txt --name Shapes > shapes.model
uv run model check shapes.model
uv run model prove shapes.model
uv run model reason shapes.model
uv run model decode shapes.model
uv run model roundtrip shapes.model
```

The two universal sentences give Square ⊆ Rectangle ⊆ Quadrilateral.  The third gives ABCD ∈ Square.
Applying the two inclusions gives ABCD ∈ Quadrilateral.  The final sentence requests a proof.  It
contributes no evidence.

The reason command shows a checked derivation of each ground proof request.  Use prove for
first-order goals and solver-backed obligations.  A missing Horn derivation alone leaves a claim
unresolved.

## Define Properties Once

```model
ontology: Geometry
version: 1
classes:
  Polygon:
    has:
      sides: Natural
  Quadrilateral:
    is: Polygon
    where:
      sides: 4
  Rectangle:
    is: Quadrilateral
  Square:
    is: Rectangle
instance_of:
  ABCD: Square
prove:
  - ABCD instance_of Polygon
  - ABCD has_a sides 4
```

A .model file uses its own indentation grammar with two spaces per level.  The
[complete geometry example] includes two additional attributes and a disjointness constraint.  A
class block accepts the following fields.  List entries are conjunctive.  Each field may occur once.

| Form | Meaning |
| --- | --- |
| `is: [A, B]` | Every member belongs to both A and B. This is multiple inheritance. |
| `has: ` followed by typed slots | Each slot is an optional, single-valued attribute on this class. Use `Natural` for integers starting at 0, `PositiveInteger` for integers starting at 1, and `Boolean` for truth values. |
| `where:` followed by values | Membership entails all the stated attribute values. A child cannot override an inherited value. |
| `iff: true` | All conditions from is and where together also imply membership. At least one condition is required. |
| `implies: B` | Membership entails B. This consequence stays outside the reverse test. |
| `equivalent_to: B` | Each class includes the other. Their identifiers remain distinct. |
| `disjoint_with: B` | An individual cannot belong to both classes. This also becomes a universal exclusion in the first-order solver. |

The `is_a` mapping expresses class inclusion.  In a fact or proof with strict declarations, `is_a`
and `instance_of` both express membership.  The `instance_of` section aliases `instances`, and
`prove` aliases `proofs`.  Use one spelling per section.  With `declarations: implicit`, use `is_a`
for membership because `instance_of` is an ordinary relation name.

In a class description is, implies, equivalent_to, and disjoint_with
accept one class or a bracketed list.  Imported classes use alias.Name.  Keep nested child
declarations and definition fields in separate class blocks.

Declare shared attributes on a common ancestor. A local where key without a declaration introduces a single-valued attribute on the first class that fixes it. A number selects Natural and true or false selects Boolean. Use has to choose the domain explicitly or to specify PositiveInteger. A scalar attribute declared in the existing attributes section needs maximum cardinality one for use in where. Use distinct names for attributes and classes.

## Necessary and Sufficient Conditions

In [classification.model], a Shape with four sides qualifies as a Quadrilateral.  A Quadrilateral
with equal sides qualifies as a Rhombus.  A Square is defined by membership in both Rectangle and
Rhombus.

```yaml
  Square:
    is: [Rectangle, Rhombus]
    iff: true
    equivalent_to: RegularQuadrilateral
    implies: Symmetric
```

Tile starts as a Rectangle with equal sides. Inheritance supplies the four sides. The reverse rules establish Rhombus and then Square. Frame has four sides but lacks evidence of right angles or equal sides. It qualifies as a Quadrilateral. MODEL cannot establish Square for Frame. Delete iff from Square to remove the reverse rule. Equivalence to RegularQuadrilateral remains in force.

## Parts and Dependencies

[components.model] demonstrates two named relations.  A locally declared part_of relation requires
the same domain and range and generates a transitive rule.  Hub is part of Wheel and Wheel is part
of Bicycle, so Hub is part of Bicycle.  This relation permits cycles and infers no inverse.  A
depends_on edge is directed and has no automatic composition or symmetry.  Add a rule to specify a
stronger application-specific interpretation.  Neither relation transfers class properties from the
object to the subject.

## Distinguish an Empty Class from a Contradiction

The [combined example] imports a shared dictionary and two independent assumptions.  The
[inclusion rule] says every X is a Y.  The [exclusion axiom] says no X is a Y.  Together they force
X to be empty.  Neither statement asserts that an X exists.

```sh
uv run model check examples/language/conflicts/empty.model
```

The check reports `EMPTY Terms.X` with both source locations and finishes with `VALID`.  Y has no
asserted members either, but a Y could exist.  MODEL checks whether a hypothetical member would
contradict the premises.  A solver timeout is inconclusive.

To see a contradiction, copy the example alongside its imports and append the following.

```yaml
instances:
  Sample: t.X
```

Checking the copy now fails.  The diagnostic identifies Sample, the inclusion rule, and the
exclusion axiom.  An existential assertion that some X exists also makes the premises inconsistent,
even without a name for the individual.

## Diagnose a Contradiction

Append the following to a copy of geometry.model and run `uv run model check copy.model`.

```yaml
facts:
  - ABCD has_a sides 3
```

The diagnostic cites the asserted value 3, the asserted Square membership, the two inheritance
steps, and the required value 4.  The same check runs during database imports.  A failed import
rolls back its transaction.  Disjointness rejects an actual common member.  An uninhabited class can
have impossible requirements without making the entire ontology inconsistent.

## Controlled English and Round Trips

Use these sentence patterns, ending each sentence with a period. Use single identifiers for names and capitalize class identifiers in MODEL. The English encoder capitalizes the first letter of class names. It preserves individual and attribute spelling.

| Purpose | Sentence |
| --- | --- |
| Declaration | Polygon is a class. |
| Inclusion | Every Square is a Rectangle. |
| Signature | Every Polygon can have sides of type Natural. |
| Constraint | Every Quadrilateral has sides 4. |
| Reverse rule | Membership in Quadrilateral is defined by its conditions. |
| Exclusion | Every Triangle is disjoint from Quadrilateral. |
| Equivalence | Every Square is equivalent to RegularQuadrilateral. |
| Implication | Every Square implies membership in Symmetric. |
| Membership | ABCD is a Square. |
| Value | ABCD has sides 4. |
| Relation | Relation part_of links Component to Component. |
| Edges | Hub is part of Wheel. Controller depends on Battery. |
| Goal | Prove that ABCD is a Polygon. |

Decoding a supported class description regenerates English and re-encodes it using the original
ontology name.  The compiled representations must match, including rules, facts, signatures,
exclusions, and proof requests.  This checks preservation of the supported representation.  It does
not decide general logical equivalence or verify that goals hold.  Use the same --name when manually
re-encoding.  Imports, arbitrary rules, solver formulas, and unsupported sections are rejected by
this English fragment.  Use vocabulary-based translation for labeled terms.

In Python use `modellang_core.encode_concepts(text, name)`,
`modellang_core.decode_concepts(source)`, and `modellang_core.reasons(source)`.  In VS Code open
geometry.model for class-field completion, diagnostics, and proof links.  Formatting a class
description retains the authored layout, including class blocks, even when table formatting is
requested.

[classification.model]: ../../examples/concepts/classification.model
[components.model]: ../../examples/concepts/components.model
[complete geometry example]: ../../examples/concepts/geometry.model
[combined example]: ../../examples/language/conflicts/empty.model
[exclusion axiom]: ../../examples/language/conflicts/exclusion.model
[inclusion rule]: ../../examples/language/conflicts/inclusion.model
