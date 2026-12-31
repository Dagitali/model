<!--
README.md
model/docs/interop

Copyright © 2026 Dagitali LLC.  All rights reserved.

Graph exchange, identity alignment, and evidence across formats.

Maintainer Notes
- Verify round trips against the supported exchange profile.
-->

# MODEL Interoperability

Use the [public SDK] for Python, Node.js, and JSON Lines queries.  The following examples use graph
exchange.

- [Follow a Proof Across Formats](#follow-a-proof-across-formats)
- [Identity and Alignment](#identity-and-alignment)
- [Evidence](#evidence)
- [Exchange Profile](#exchange-profile)
  - [TOON Layout](#toon-layout)
  - [Semantic Comparison](#semantic-comparison)
  - [Format References](#format-references)

## Follow a Proof Across Formats

In [geometry.model], the worksheet identifies S as a regular quadrilateral.  The alignment relates
that class to Square.  Every square is a rectangle and every rectangle is a quadrilateral.  The
shared four-side property therefore applies to S.  The two proof commands check the alignment and
the inherited property.

Run these commands from the project root after `uv sync`.

```sh
uv run model prove examples/interop/geometry.model
uv run model export examples/interop/geometry.model --format ttl > shape.ttl
uv run model import shape.ttl > restored.model
uv run model diff examples/interop/geometry.model restored.model
uv run model graph restored.model > graph.html
```

The comparison should return `"equivalent": true` with all four change lists empty.  Open
`graph.html` locally, select S to see the worksheet evidence, then follow RegularQuadrilateral to
Square and Rectangle.  Search for sides to see its range and the fixed value.  The bundled
[worksheet viewer] works offline.

The viewer shows direct links and evidence.  It identifies properties by URI, even when two modules
use the same local name.  For example, rename `sides` to `equivalent` throughout a copy of
[geometry.model] and regenerate the page.  The property still points from Quadrilateral to 4 with a
one-way arrow.  The class alignment between Square and RegularQuadrilateral uses a two-way arrow.
Use [the reasoning explorer] to trace derived facts and proof steps.

## Identity and Alignment

```yaml
base_uri: <https://example.org/geometry#>
uris:
  Square: <https://example.org/concepts/square>
equivalent:
  Square: RegularQuadrilateral
```

Declare each symbol once using the usual typed declarations.  URI overrides map local symbols to
absolute identifiers.  Enclose URIs with fragments in angle brackets.  Generated IDs append the
symbol to the module base, inserting # unless the base ends in #, /, or a colon.  The default base
is urn:model:Namespace: with the actual module namespace substituted.  Choose a namespace you
control for cross-project uniqueness.  MODEL checks collisions within the linked program.  Renaming
a local symbol while retaining its URI preserves graph identity.

An alignment may use imported names such as geom.Square and a bracketed list of targets.  Matching
classes entail membership in both directions.  Equivalent properties require the same kind, domain,
and range and propagate values in both directions.  Each property keeps its own cardinality checks.
Individuals retain distinct identities.

## Evidence

```yaml
provenance:
  drawing:
    statement: S is_a RegularQuadrilateral
    source: <urn:example:worksheet:1>
    citation: Geometry worksheet, exercise 1
    confidence: 0.98
```

Each record needs a unique local name, an asserted statement, and a source URI.  Use another record
for a second source.  Statements can denote membership, individual attribute, or relation facts, or
explicit subclass edges such as `Square subclass Rectangle`.  A citation is optional single-line
text.  Confidence is an optional decimal from 0 through 1.  The example citation and score are
illustrative.  Proofs use asserted premises regardless of their score.  Sources are never fetched or
verified.

## Exchange Profile

Export defaults to Turtle.  Import infers its format from the file extension and defaults to Turtle
for standard input (`-`).  Supply `--format` for an unrecognized extension or a different input
format.  For example, this pipeline imports TOON from standard input.

```sh
uv run model export examples/interop/geometry.model --format toon | uv run model import - --format toon
```

| Option | Representation |
| --- | --- |
| ttl, turtle | RDF in Turtle |
| rdf, xml, owl | RDF/XML with OWL vocabulary. OWL/XML and Manchester syntax are outside this profile. |
| nt | N-Triples |
| jsonld, json-ld | JSON-LD, single graph. Use the expanded array form for exchange. Remote contexts, imports, and explicit graph containers are disabled. |
| toon | MODEL's two-table TOON encoding below |

| MODEL | Graph representation |
| --- | --- |
| Ontology, class, individual | owl:Ontology, owl:Class, owl:NamedIndividual |
| Membership, subclass | rdf:type, rdfs:subClassOf |
| Attribute, relation | owl:DatatypeProperty or owl:ObjectProperty with one rdfs:domain and rdfs:range |
| Natural, PositiveInteger, Boolean | xsd:nonNegativeInteger, xsd:positiveInteger, xsd:boolean |
| Common class value | Subclass of an owl:Restriction with owl:onProperty and owl:hasValue |
| Class or property alignment | owl:equivalentClass or owl:equivalentProperty |
| Preferred label, synonyms | skos:prefLabel, skos:altLabel per language |
| Evidence | rdf:Statement with prov:wasDerivedFrom, optional dcterms:bibliographicCitation, and mdl:confidence |
| Source names, validation bounds | mdl:identifier, mdl:minimum, mdl:maximum in urn:model:metadata: |

Snapshot cardinalities are MODEL validation metadata.  Other RDF tools may ignore them.  MODEL uses
its own typed semantics after import.  Use absolute named resources, explicit property signatures,
and a single ontology.  Import recognizes basic RDFS class edges and labels.  RDFS and SKOS labels
must be literals.  For example, use `rdfs:label "Square"@en`.  Untagged labels receive the
undetermined language code und.  Names are normalized to legal identifiers and collisions receive
numeric suffixes.  Extra triples, anonymous classes beyond the supported restrictions, and
unsupported value types can cause import to fail.  XML document types and entity declarations are
disabled.

Export links typed modules into one graph.  Import returns a flat MODEL document.  Comments, module
layout, original rule names, proof requests, queries, theorem goals, and computation commands are
source features.  Keep the original `.model` files for these.

The RDF profile preserves labels for supported terms but omits dictionary source citations and
inflection tags.  Use `--project` to accept that loss.  Inflected spellings become alternative
labels.  Keep the dictionary for full attribution.

The RDF profile excludes propositions, fixed-arity declarations under `predicates`, general rules,
axioms, definitions, mathematical data, and tentative memberships.  By default, `model export` and
`model graph` reject these inputs.  Use `--project` to omit unsupported declarations and premises
with a warning on standard error.  Explicit negative facts and negative literals in Horn rules still
prevent RDF export and graph generation, even with `--project`.

For example, add this section to a copy of [geometry.model] named `signals.model`.

```yaml
propositions:
  - Ready
```

```sh
uv run model export signals.model --project > projected.ttl
uv run model import projected.ttl > projected.model
uv run model diff examples/interop/geometry.model projected.model
```

The warning names `Geometry.Ready`.  The comparison reports the original geometry graph as
equivalent to the projection.  The proposition is absent from the restored source.  A projection can
entail fewer conclusions.  If only the ontology header remains, the graph lacks the class, property,
or individual required for import.  To inspect propositions directly, use `model explore` on the
original source.

### TOON Layout

The first table uses `terms[N]{kind,value,datatype,language}` with four JSON-quoted string cells per
row.  Kind is uri, blank, or literal.  Unused cells are empty strings.  The second uses
`triples[M]{s,p,o}` with zero-based integer references into terms.  Blank nodes are canonicalized
before sorting.  Repeated identifiers are stored once.  The reader checks the table counts and
column order.  Begin each data row with exactly two spaces.  A tab or third space before the first
cell is invalid.  LF, CRLF, and CR delimit rows.  Unicode separators such as U+2028 inside quoted
cells remain part of the text.  Savings depend on the graph and tokenizer.

### Semantic Comparison

Diff compares URI-based sets after expanding transitive subclass edges, equivalent classes and
properties, inherited memberships, and shared property values.  It includes signatures and
validation bounds.  It ignores local names, declaration order, and redundant consequences.  The
added and removed arrays describe changes in this closure.  Metadata arrays track labels and
evidence separately.  A source-only change leaves equivalent true.  This finite comparison covers
the graph profile only.  It does not decide arbitrary first-order or OWL equivalence.  `model diff`
rejects unsupported declarations and premises in either input and has no `--project` option.  Exit
code zero indicates successful comparison even if the sets differ.

### Format References

[OWL 2 mapping to RDF] · [JSON-LD 1.1] · [TOON specification]

[public SDK]: ../../SDK.md
[worksheet viewer]: ../../examples/interop/geometry.html
[geometry.model]: ../../examples/interop/geometry.model
[the reasoning explorer]: ../interactive/explorer.md
[TOON specification]: https://github.com/toon-format/spec/blob/main/SPEC.md
[JSON-LD 1.1]: https://www.w3.org/TR/json-ld11/
[OWL 2 mapping to RDF]: https://www.w3.org/TR/owl2-mapping-to-rdf/
