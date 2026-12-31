<!--
modules.md
model/docs/language

Copyright © 2026 Dagitali LLC.  All rights reserved.

Module imports and typed ontology declarations.

Maintainer Notes
- Verify name resolution against the linked module examples.
-->

# Modules and Typed Ontologies

Format `version: 1` uses strict declarations by default.  This guide covers blocks, tables, and
proofs with explicit names, typed properties, and imports.

- [Start with One File](#start-with-one-file)
- [Names and Imports](#names-and-imports)
- [Types and Declarations](#types-and-declarations)
- [When Checks Happen](#when-checks-happen)
- [Commands and Compatibility](#commands-and-compatibility)

## Start with One File

```model
ontology: Reading
version: 1

classes:
  - Person
  - Student
  - Book

is_a:
  Student: Person

attributes:
  active:
    domain: Person
    range: Boolean
    cardinality: 1

relations:
  reads:
    domain: Person
    range: Book
    cardinality: 0..2

instances:
  Alice: Student
  Intro: Book

properties:
  Alice:
    active: true
    reads: Intro

proofs:
  - Alice is_a Person
  - Alice reads Intro
```

Save this as reading.model and run `python3 model.py check reading.model`.  Alice inherits
membership in Person, so the required active flag applies.  Remove the active line to see a minimum
violation.  Change the reads value to Alice to see a range violation.  Use `run` to print both
proofs after the checks succeed.

## Names and Imports

An ontology name supplies the default namespace.  Override it with an identifier such as
`namespace: Geo`.  The namespace is the stable prefix used in the linked program, diagnostics, and
results.  Each importing file chooses its own short aliases.

```text
imports:
  geo: lib/geometry.model
  cat: lib/catalog.model
```

In [the gallery example](../../examples/modules/gallery.model), each arrow points to an imported file
and carries the alias chosen by the importer.  Gallery uses `geo.Square` and Catalog uses `g.Polygon`.
Both names resolve through the same geometry module.

```mermaid
flowchart TD
    A["gallery.model"] -->|cat| B["lib/catalog.model"]
    A -->|geo| C["lib/geometry.model"]
    B -->|g| C
```

Use `geo.Square` to reference the exported Square class.  Use `cat.Sample cat.contains S` to link an
imported individual to a local one.  Modules export declared classes, individuals, attributes,
relations, propositions, and fixed-arity predicates.  For example, importing
`examples/logic/between.model` as `g` makes `g.Between(g.A, g.B, g.C)` available in formulas.  Only
direct imports are addressable.  Names without a prefix bind only to local declarations.  If a name
is missing, MODEL can suggest qualified terms from directly imported dictionaries.  It never selects
an import implicitly.  A reference contains at most one dot.  Rule names and query labels are local
to a module.

Use a [standard import] such as `geo: std.geometry` for a bundled ontology or a [package import] for
an installed dependency.  Both use the same alias syntax as a local file.  Imports require strict
declarations, so omit `declarations: implicit`.

These examples use UTF-8 `.model` files with `version: 1`.  Local paths are relative to the
importing file.  Local imports must stay within the entry file's directory after resolving symlinks.
MODEL rejects absolute paths, network imports, missing files, cycles, and distinct files claiming
the same namespace.  The depth limit of 64 counts the entry module and its active chain of imports.
It does not limit the total number of files across independent branches.

Each load reads and links a shared dependency once per resolved path.  Every importer still checks
language version compatibility.  If `lib/catalog.model` imports `../gallery.model` in the example
above, MODEL reports the cycle at that import in Catalog.  Use a filename when imports are present.
In Python, pass the entry path to `parse(source, path)` or `run(source, path)`.

Imported facts and rules participate in a single closure.  For example, `gallery.model` imports
Geometry directly and through Catalog.  Its five facts yield ten more facts and the query returns
`Gallery.R` and `Gallery.S` with four sides each.

Only the entry file supplies the commands for the main run.  Linking can still evaluate domain
expressions and check proof requests in dependencies.  For example, if an imported file asks for
`degree(Quiet, Home)` but its membership table omits `Home`, loading the entry file fails.  Use
`model lint FILE --json` on the entry file to find the path and line of the offending request.
Python callers can inspect `v1.SDKError.details` for the same location.

## Types and Declarations

| Construct | Meaning |
| --- | --- |
| classes | Explicit class names, flat or nested. Declare every local class, including parents. |
| individuals | Optional list of named individuals with no required starting classification. |
| instances | A local membership assertion also declares its subject as an individual. |
| attributes | Named predicates from an individual of a domain class to a scalar. |
| relations | Named predicates from an individual of a domain class to an individual of a range class. |
| propositions | Boolean names used without arguments in formulas. |
| predicates | [Fixed-arity predicates] with ordered class or scalar argument types for formulas. |
| properties / facts | Assert individual values or links using declared attributes and relations. |
| has_a | Assert a fixed value or link for every member of a class. |

Names are case-sensitive.  The same local symbol cannot be a class, individual, and predicate.
Attributes and relations also cannot share a name.  Natural, PositiveInteger, Boolean, true, false,
and isa are reserved as local data names.  Natural accepts decimal numerals from zero.
PositiveInteger starts at one.  Boolean accepts true and false.  Numerals have no leading zeros
except zero itself.  For a numeric individual in a basic file, use a name such as N2 and store 2 as
an attribute.

Use one dash entry per unclassified individual.

```text
individuals:
  - Sample
```

For a Horn fact using a declared relation, establish domain and range memberships independently by
facts or inference.  A true formula predicate application instead implies membership in each class
listed for its arguments.  For example, given `Between: [Point, Point, Point]`, the axiom
`Between(A, B, C)` entails `Point(B)`.  Overlapping class memberships are legal.

## When Checks Happen

1. Parsing and linking check declarations, resolve names, check scalar literals, validate bounds,
   and reject variables used across incompatible scalar and individual positions.  Rule heads
   assigning variables to a predicate must establish its expected types from the body.  The checker
   uses explicit membership, signatures, single-premise class inclusions, and PositiveInteger as a
   subtype of Natural.  For more complex implications, add the relevant class condition explicitly.
2. The engine computes the combined closure and verifies derivations.  For each actual relationship,
   it checks domain and range.  The checks cover inferred facts as well as direct assertions.  A
   rule with a constant endpoint may require a runtime check when it fires.
3. For every known member of each domain class the engine counts distinct values of its predicate.
   The count must be inside the inclusive bounds.  Repeated derivations do not inflate counts.  Only
   named, known members are counted.  There is no requirement that a class have a member.
4. The run command then evaluates entry-file obligations and queries.  Hypothetical theorem
   assumptions stay separate from the validated snapshot.  Cardinality constraints are data checks,
   never logical proof premises.

| Cardinality | Allowed count per subject |
| --- | --- |
| omitted or 0..* | Any count |
| 1 | Exactly one |
| 0..1 | Optional single value |
| 1..* | At least one |
| 2..4 | Two through four |

Minimum counts apply to the loaded snapshot.  An absent required value makes the snapshot invalid
even though its absence cannot prove a negative statement.  An unrelated unprovable claim yields
UNKNOWN.

## Commands and Compatibility

- check parses, links, derives, and validates the snapshot.  It skips proof and query execution.
- run performs the same checks and executes the entry commands.
- ir emits linked JSON including schemas, individuals, and canonical names.  It does not compute
  closure.
- `model format FILE` prints canonical source to standard output, preserving the schema and imports.
  Use `--table` to convert eligible data blocks.  Redirect output to a different file in the same
  directory to preserve relative imports.  Redirecting to the input file truncates it before MODEL
  reads it.
- `encode` defaults to implicit declarations because basic English supplies no complete schema.
  `decode` rejects unsupported declarations to avoid silently dropping schema information.

For `model prove` and `model run`, exit code 0 means all obligations were proved.  Any unmet
obligation, including a disproved or unknown goal, gives 1.  Invalid input or schema violations give
2.  The implementation is for small trusted files.  It does not perform general theorem proving
about schema consistency.

[standard import]: ../../spec/SPEC.md#linking-and-standard-vocabulary
[package import]: ../distribution/README.md
[Fixed-arity predicates]: ../logic/README.md#fixed-arity-predicates
