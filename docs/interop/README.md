<!--
README.md
model/docs/interop

Copyright © 2026 Dagitali LLC.  All rights reserved.

Graph exchange, identity alignment, and evidence across formats.

Maintainer Notes
- Verify round trips against the supported exchange profile.
-->

# MODEL Interoperability

Use the [public SDK] for Python, Node.js, and JSON Lines queries.  The examples cover graph
exchange and structured results.

- [Follow a Proof Across Formats](#follow-a-proof-across-formats)
- [Identity and Alignment](#identity-and-alignment)
- [Evidence](#evidence)
- [Structured Results](#structured-results)
- [Exchange Profile](#exchange-profile)
  - [Vocabulary Mappings and Losses](#vocabulary-mappings-and-losses)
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

## Structured Results

Run these commands from the repository root with a fresh database.  Each file describes the same
three books.  The [column mapping] names the ontology, the source snapshot URI, the subject column,
its class, and the fields to import.  Give each distinct snapshot its own URI and retain the
original row order.

```sh
rows=examples/interop/rows
mapping="$rows/mapping.json"
uv run model import "$rows/books.csv" --mapping "$mapping" > books.model
uv run model import "$rows/books.json" --mapping "$mapping" > books-json.model
uv run model import "$rows/books.sql.json" --format sql --mapping "$mapping" > books-sql.model
uv run model import "$rows/books.sparql.json" --format sparql --mapping "$mapping" > books-sparql.model
uv run model db init books.modeldb
uv run model db import books.modeldb books.model
uv run model db why books.modeldb Catalog 'Atlas has_a pages 42'
uv run model db why books.modeldb Catalog '¬Handbook is_a Available'
```

The first explanation cites `urn:example:catalog:snapshot:1` and `CSV row 1, column pages`.  Rows
count data records from one, excluding headers.  The fact `Ada is_a Author` has two citations
because both rows 1 and 3 name Ada.  These citations identify input records, not physical line
numbers or underlying database tables.

| Format | Expected input | Missing cell |
| --- | --- | --- |
| `csv` | Header followed by equal-width records | Empty field |
| `json` | Array of objects | Absent key or `null` |
| `sql` | JSON object with `columns` and positional `rows` | SQL NULL encoded as `null` |
| `sparql` | SPARQL SELECT results JSON with `head.vars` and `results.bindings` | Unbound variable |

The mapping requires `ontology`, `source`, `subject`, `class`, and `columns`.  Set `source` to an
absolute URI and `subject` to the column containing the individual key.  Every row asserts that its
subject belongs to the declared class.  The mapping for each additional column determines which fact
to assert.

| Column mapping | Example fact |
| --- | --- |
| `{"attribute": "digital", "type": "Boolean"}` | `Atlas has_a digital false` |
| `{"relation": "writtenBy", "type": "Author"}` | `Atlas writtenBy Ada` and `Ada is_a Author` |
| `{"membership": "Available"}` | `¬Handbook is_a Available` |

Each row requires a subject.  Use MODEL identifiers, nonnegative integer keys, or absolute URIs for
individuals.  Generated names reserve `Key_` and `IRI_`.  A relation also asserts its target class.
Attributes accept `Natural`, `PositiveInteger`, or `Boolean`.  Use canonical decimal integers and
lowercase `true` or `false`.  SQL and SPARQL also accept 1 and 0 for Booleans.  SPARQL uses URI or
plain literal keys and literal values with compatible scalar types.

Missing optional cells assert nothing.  A false Boolean attribute records a value.  A false
membership explicitly denies a claim.  Asking whether Handbook is available returns `DISPROVED`,
while the same question about Almanac returns `UNKNOWN`.  Keep this example in MODEL format.  RDF
export rejects explicit denials even with `--project`.

Unmapped fields are ignored.  CSV, SQL, and SPARQL must declare all mapped columns.  Individual
JSON objects may omit optional fields, even across the entire result set.  Use `--format` for
standard input or ambiguous extensions.  Use `json-ld` for RDF graphs.  The RDF option
`--project` cannot be combined with `--mapping`.

The importer never executes SQL or contacts a SPARQL endpoint.  Python callers can pass an already
executed DB-API cursor to `modellang_core.interop.structured.from_cursor(cursor, mapping)`.  It
consumes the remaining positional rows.  Both that function and `import_data(text, fmt, mapping)`
take the mapping as JSON text and return validated MODEL source.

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
| jsonld, json-ld | JSON-LD, one graph with expanded terms or an inline context. |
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

Snapshot cardinalities are exported as SHACL counts and MODEL validation metadata.  MODEL uses its
own typed semantics after import.  Use absolute named resources, explicit property signatures, and a
single ontology.  Import recognizes basic RDFS class edges and labels.  RDFS and SKOS labels must be
literals.  For example, use `rdfs:label "Square"@en`.  Untagged labels receive the undetermined
language code und.  Names are normalized to legal identifiers and collisions receive numeric
suffixes.  Extra triples, anonymous classes beyond the supported restrictions, and unsupported value
types can cause import to fail.  XML document types and entity declarations are disabled.

Export links typed modules into one graph.  Import returns a flat MODEL document.  Comments, module
layout, original rule names, proof requests, queries, theorem goals, and computation commands are
source features.  Keep the original `.model` files for these.

The RDF profile preserves labels for supported terms but omits dictionary source citations and
inflection tags.  Use `--project` to accept that loss.  Inflected spellings become alternative
labels.  Keep the dictionary for full attribution.

The RDF profile excludes propositions, fixed-arity declarations under `predicates`, general rules,
user axioms, definitions, mathematical data, and tentative memberships.  Modal, probabilistic,
causal, fuzzy, spatial, and temporal reasoning also fall outside the profile.  By default,
`model export` and `model graph` reject unsupported premises.  Use `--project` to omit them with a
warning on standard error.  Explicit negative facts and negative literals in Horn rules still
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

### Vocabulary Mappings and Losses

Import the [catalog] and round-trip it through JSON-LD from the repository root.

```sh
uv run model import examples/interop/catalog.ttl > catalog.model
uv run model check catalog.model
uv run model export catalog.model --format jsonld > catalog.jsonld
uv run model import catalog.jsonld > restored.model
uv run model diff catalog.model restored.model
```

The result has `"equivalent": true`.  The atlas is a book with 42 pages.  Every book requires
exactly one positive page count.  Declaring the atlas a journal as well violates the imported
disjointness constraint.  The English and Spanish labels for Maps survive the round trip.

- **RDFS** maps named classes, subclass edges, and labels.  A named property with one domain and one
  range can use `rdf:Property` or omit its type.  A supported scalar range selects an attribute.  A
  named class range selects a relation.  MODEL treats these as typed signatures.
- **SKOS** maps `skos:Concept` to a class and its instances to individuals.  The endpoints of
  `skos:broader`, `skos:narrower`, and `skos:related` are concepts.  MODEL keeps the asserted
  direction.  It does not infer subclass, inverse, symmetric, or transitive edges.  Preferred and
  alternative labels are grouped by language.  An RDFS label can supply the preferred spelling when
  no preferred label exists.
- **OWL** maps `owl:disjointWith` between named classes to `disjoint_with`.  This is an exclusion,
  not evidence that either class has members.  Equivalence and fixed-value restrictions use the
  mappings above.  Identity merging and arbitrary OWL class expressions are outside the profile.
- **JSON-LD** carries the same RDF terms.  Import accepts expanded data and an anonymous outer
  `@graph` array with an inline `@context` object.  Named graphs, nested graph containers, remote
  contexts, and context imports are disabled.  Export uses expanded data.
- **SHACL** supports a `sh:PropertyShape` with one `sh:targetClass`, or property shapes attached to
  a targeted `sh:NodeShape` by `sh:property`.  Use a simple IRI `sh:path`, a named `sh:class` or
  supported `sh:datatype`, and optional nonnegative integer `sh:minCount` and `sh:maxCount`.  An
  existing property range can supply the value type.  Targets, types, and counts must agree across
  declarations.  MODEL uses the target as the domain of a single global signature, so only use this
  mapping when the predicate has the same meaning throughout the graph.  MODEL checks counts on its
  linked snapshot.  It does not run a general SHACL validator.

Round trips preserve the supported meaning in MODEL's profile.  Export normalizes declarations,
label predicates, and shape layout.  Keep the original graph for shape identifiers, JSON-LD
contexts, and RDF syntax.  MODEL stops on unsupported constraints instead of silently weakening
them.

By default, import also rejects `rdfs:comment`, `skos:definition`, `skos:note`, `skos:hiddenLabel`,
and `owl:versionInfo`.  Use `model import FILE --project` to omit these annotations only.  The CLI
lists each omitted triple on standard error and writes MODEL source to standard output.  In Python,
pass an empty list as `restore(graph, omitted=losses)` to collect the same details.  A projected
graph can lose information.  Conflicting bounds and unsupported logical constraints still fail.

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
[catalog]: ../../examples/interop/catalog.ttl
[worksheet viewer]: ../../examples/interop/geometry.html
[geometry.model]: ../../examples/interop/geometry.model
[column mapping]: ../../examples/interop/rows/mapping.json
[the reasoning explorer]: ../interactive/explorer.md
[TOON specification]: https://github.com/toon-format/spec/blob/main/SPEC.md
[JSON-LD 1.1]: https://www.w3.org/TR/json-ld11/
[OWL 2 mapping to RDF]: https://www.w3.org/TR/owl2-mapping-to-rdf/
