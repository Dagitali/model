<!--
README.md
model/docs/documents

Copyright © 2026 Dagitali LLC.  All rights reserved.

Ontology extraction from English documents.

Maintainer Notes
- Keep source locations aligned with the document fixtures.
-->

# Building an Ontology from English Documents

MODEL reads UTF-8 text, Markdown, and Word .docx files locally.  A deterministic English grammar
proposes statements.  It can recognize several forms of the same idea, but it can miss a
qualification or misclassify an unfamiliar phrase.  Review the proposed meanings before relying on
the ontology.  No language model, network service, or API key is needed.

- [Try the Geometry Example](#try-the-geometry-example)
- [Review Your Own Document](#review-your-own-document)
- [English Forms](#english-forms)
- [Trace a Conclusion](#trace-a-conclusion)
- [Input Limits and Python API](#input-limits-and-python-api)

## Try the Geometry Example

Run `uv sync` from the extracted MODEL directory.  Start with the [source document].

```sh
uv run model document review examples/documents/geometry.md -o review.json
uv run model document build examples/documents/geometry.md --name Geometry -o initial.model
uv run model discover initial.model --prove
```

The [review] contains twelve sentences.  Ten have a proposed interpretation.  Two stay on hold.  “It
is a square” has an unclear referent.  “Panel might be a rhombus” expresses a possibility.  The
[first ontology] contains neither statement.  Its two conjectures can already be proved from the
definitions and premises.

The [sample decisions] illustrate what a reviewer could do if the author confirmed that “It”
referred to Panel.  This is an illustrative human interpretation.  The extractor never chooses the
referent.  The second uncertain sentence is explicitly excluded.

```sh
uv run model document build examples/documents/geometry.md --name Geometry --review examples/documents/geometry.decisions.json --strict -o reviewed.model
uv run model document trace reviewed.model --against examples/documents/geometry.md
```

Compare [the reviewed ontology] to the initial one.  The reviewed citation preserves both “It is a
square.” and the replacement “Panel is a square.” The content digest ensures that decisions from a
different document revision cannot silently carry forward.

The two sentences on hold take different paths through the sample review.  The decisions file
records both choices.  Only the approved replacement adds a claim about Panel.

```mermaid
flowchart TD
    D["geometry.md"] --> R["Review 12 sentences"]
    R --> A["10 proposed readings"]
    R --> B["It is a square."]
    R --> C["Panel might be a rhombus."]
    B -->|Reviewer resolves the pronoun| E["Panel is a square."]
    C --> X["Exclude the tentative claim"]
    A -->|Accepted| M["Reviewed ontology"]
    E --> M
    M -->|document trace| T["Check citations against geometry.md"]
```

## Review Your Own Document

Start with a local `notes.docx`.  Generate the review before running a strict build.

```sh
uv run model document review notes.docx -o notes.review.json
```

Review each sentence's quote, role, normalized terms, and proposal.  A consistent preview means the
included premises passed MODEL's validation.  It does not establish their truth.  A blocked preview
includes a diagnostic.  Revise or exclude the conflicting rows and rebuild.

Edit only the decision and optional replacement in a sentence row.  Keep all rows in order.  If the
extractor marked a sentence as `hold`, use `replace` or `exclude` before a strict build.  Changing
the decision to `include` fails because the extractor has no supported interpretation.  Each build
rereads the original file and reconstructs statements from the decisions.  It ignores the summary
and proposals.

| Decision | Effect |
| --- | --- |
| `include` | Keep an interpretation supported by the extractor. |
| `hold` | Leave unresolved wording out of the ontology. |
| `exclude` | Deliberately omit a sentence. |
| `replace` | Add a `replacement` string containing one explicit sentence. MODEL parses it again and stores it alongside the quote. |

For example, change the decision in the existing sentence row and add the second field below.

```json
{
  "decision": "replace",
  "replacement": "Panel is a square."
}
```

Save the edited `notes.review.json` after resolving every hold.  Build the ontology and check the
citations against the same document.

```sh
uv run model document build notes.docx --name Lesson --review notes.review.json --strict -o lesson.model
uv run model document trace lesson.model --against notes.docx
```

Without a review file, the default build includes recognized statements, omits held ones, and prints
their IDs to standard error.  Use `--strict` to reject any outstanding hold.  Either mode rejects
inconsistent premises, conflicting functional values, duplicate definitions, definition cycles,
invalid names, and empty results.  Commands print to standard output unless `-o` names a new file.
They do not overwrite existing files.

## English Forms

| Example | Interpretation |
| --- | --- |
| Ada Lovelace is a mathematician. | Named individual AdaLovelace belongs to Mathematician. |
| All squares are rectangles. | Square is a subclass of Rectangle. |
| No square is a circle. | A universal exclusion axiom. |
| Alice is not a teacher. | Explicit negated membership. |
| A square is defined as a rectangle and a rhombus. | A two-way class definition. |
| If something is a rectangle and a rhombus, then it is a square. | A one-way inference rule. |
| Every quadrilateral has four sides. | An inherited numeric property. |
| Wheel is part of Car. | A directed part_of relation. |
| Conjecture: Every square is a quadrilateral. | A named conjecture, checked with `model discover FILE --prove`. |
| Is Tile a square? | A membership conjecture. |

Names use up to three capitalized ASCII words.  Class phrases use up to three words and simple
plural normalization.  Numeric quantities accept digits or zero through twelve.  Numeric properties
are single-valued natural counts.  Named relations include part of, depends on, contains, owns,
teaches, member of, works for, and located in.  A generated DocumentEntity class types relation
endpoints and property owners without inferring a more specific occupation or category.  Definitions
participate in first-order reasoning.  Explicit Horn rules also contribute to the stored
materialized facts.

The [school document] and [its ontology] show named people and relations.  The reader holds
unsupported wording, pronouns, alternatives, qualified claims, and suspected identity statements.
Recognized question, exercise, theorem, and conjecture headings mark potential goals.  Quotation and
speculation headings trigger review.  Unsupported questions stay on hold.  A replacement is
interpreted as a standalone sentence, so explicitly mark conjectures in replacements.

## Trace a Conclusion

```sh
uv run model db why examples/documents/examples.modeldb Geometry 'Tile has_a sides 4'
uv run model db citations examples/documents/examples.modeldb Geometry --at 1
uv run model db citations examples/documents/examples.modeldb Geometry --at 2
```

The first command returns the three steps with their source quotations.  Tile is a rectangle.  Every
rectangle is a quadrilateral.  Every quadrilateral has four sides.  Revision 1 contains the default
extraction.  Revision 2 contains the sample decisions.  The database also stores the School
ontology.

The native `citations` block stores a filename, a SHA-256 source URI, and a passage map.  Each
passage has a one-based paragraph, optional heading, zero-based start, and exclusive end in Unicode
characters, original quote, optional replacement, and normalized target.  Targets use a section
name, a slash surrounded by spaces, and the selected statement.  Subclass targets use child is_a
parent.  Named conjecture targets use the label and statement.  Duplicate sentences retain separate
citations to a single statement.  Existing fact and subclass provenance links remain available.

`trace --against` checks the original byte digest, sentence spans, headings, quotations, and
replayed targets for the cited passages.  It cannot authenticate authorship, establish that a
replacement was authorized, or guarantee that an edited ontology has no additional uncited
statements.  Generated files contain source excerpts.  Review them before sharing.

## Input Limits and Python API

Text offsets refer to decoded UTF-8 without a leading byte-order mark.  Markdown headings and simple
list items are recognized.  MODEL skips code indented by four spaces or a tab.  Fenced code is
skipped until a line containing only the same fence character repeated at least as many times, with
up to three leading spaces and optional trailing whitespace.  For example, inside a block opened
with `~~~~text`, both `~~~` and `~~~~text` are code.  A line with `~~~~` ends the block.

DOCX extraction reads main-body paragraphs, including table cells, joins text runs, and separates
paragraphs with two newlines.  Word title and heading styles provide context.  Resolve tracked
changes first.  Headers, footnotes, comments, images, and PDFs are outside this reader.  Paragraph
and character offsets for Word refer to extracted text.  Limits are 8 MiB per input and uncompressed
Word body, 3,000 sentences, and 500 normalized characters per automatically interpreted sentence.

```python
from modellang_core import review_document, build_document, trace_document

path = "examples/documents/geometry.md"
review = review_document(path)
result = build_document(path, "Geometry", review=review)
print(result["held"])
print(trace_document(result["model"], path)["verified"])
```

[the reviewed ontology]: ../../examples/documents/geometry-reviewed.model
[sample decisions]: ../../examples/documents/geometry.decisions.json
[source document]: ../../examples/documents/geometry.md
[first ontology]: ../../examples/documents/geometry.model
[review]: ../../examples/documents/geometry.review.json
[its ontology]: ../../examples/documents/school.model
[school document]: ../../examples/documents/school.txt
