<!--
README.md
model/docs/natural-language

Copyright © 2026 Dagitali LLC.  All rights reserved.

Controlled natural language syntax and translation examples.

Maintainer Notes
- Check translations against the supported grammar.
-->

# Controlled Natural Language

The translator maps English and Spanish statements to one typed program.  It recognizes a bounded
vocabulary and sentence grammar.  Its deterministic path uses no external service.  Use one sentence
per line, a period for statements, and a question mark for questions.  Run file-based examples from
a checkout or extracted source distribution.  In a checkout, use `uv run model` if the project
environment is inactive.

- [Verify the Bilingual Example](#verify-the-bilingual-example)
- [Supported Sentence Families](#supported-sentence-families)
- [Normalization and Ambiguity](#normalization-and-ambiguity)
- [Custom Vocabulary](#custom-vocabulary)
  - [Ontology Dictionaries](#ontology-dictionaries)
- [Search the Standard Library](#search-the-standard-library)
- [Validation and Review](#validation-and-review)
  - [Optional Local Language-Model Adapter](#optional-local-language-model-adapter)
- [Python Interface](#python-interface)

## Verify the Bilingual Example

```sh
model encode examples/language/shapes.en.txt --lang en --name Shapes > english.model
model encode examples/language/shapes.es.txt --lang es --name Shapes > spanish.model
cmp english.model spanish.model
model prove english.model
model decode english.model --lang es
```

The two text files use different synonyms, inflections, and number words.  Both generate the same
UTF-8 program when the name and formatting options match.  The program proves that S is a rectangle
and that it has four sides.  Its negative axiom rules out membership in Circle for any square.
Neither the dictionary nor the translator supplies the geometric premises.

Follow the same question through both encoders.  The shared program supplies the premise that every
quadrilateral has four sides.  The prover uses it to answer the question about S.

```mermaid
flowchart TD
    EN["Does S have 4 sides?"] -->|English| P["Shapes program"]
    ES["¿Tiene S 4 lados?"] -->|Spanish| P
    P --> S["S is_a Square"]
    S --> R["S is_a Rectangle"]
    R --> Q["S is_a Quadrilateral"]
    P --> A["Quadrilateral has_a sides 4"]
    Q --> F["S has_a sides 4"]
    A --> F
```

## Supported Sentence Families

| English | Spanish | Meaning |
| --- | --- | --- |
| Every square is a rectangle. | Cada cuadrado es un rectángulo. | ∀x (Square(x) ⇒ Rectangle(x)) |
| All squares are rectangles. | Todos los cuadrados son rectángulos. | Same inclusion |
| Some squares are rectangles. | Algunos cuadrados son rectángulos. | ∃x (Square(x) ∧ Rectangle(x)) |
| No square is a circle. | Ningún cuadrado es un círculo. | ∀x (Square(x) ⇒ ¬Circle(x)) |
| S is a square. | S es un cuadrado. | Square(S) |
| S is not a circle. | S no es un círculo. | ¬Circle(S) |
| Every quadrilateral has four sides. | Cada cuadrilátero tiene cuatro lados. | Common attribute value |
| Q has 4 sides. | Q tiene 4 lados. | Ground attribute assertion |
| Ada mentors Bea. | Ada orienta a Bea. | Binary relation in subject–object order |
| Is S a rectangle? | ¿Es S un rectángulo? | Ground question |
| Does S have 4 sides? | ¿Tiene S 4 lados? | Attribute question |
| Does Ada mentor Bea? | ¿Ada orienta a Bea? | Relationship question |
| Is every square a rectangle? | ¿Es cada cuadrado un rectángulo? | Universal proof obligation |

These are sentence patterns, not a list of premises to assert together.  Subject types must be
established for property and relationship facts.  For example, Q must be classified as a
Quadrilateral or a subclass.  The built-in sides attribute is a classroom example scoped to
quadrilaterals.  It accepts one positive integer at most.  Use a different dictionary for other
shapes.  For mentors the teacher and student types must be known.  See
examples/language/people.en.txt.

## Normalization and Ambiguity

- The bundled English vocabulary maps “mouse” and “mice” to `Mouse` and “small” to `Small`.  Try
  “All mice are small.”, “Jerry is a mouse.”, and “Is Jerry small?” on separate lines.  The
  adjective has an English label only.  Relation verbs in this mode require dictionary entries and
  the declared domain and range.  See [advanced English] for passage-based verb handling.
- Vocabulary matching uses NFC Unicode normalization, whitespace folding, and case folding.
  Articles on class labels are normalized.  Plurals and synonyms must be declared.  Number words
  zero through twelve map to digits.  Natural values and Boolean literals true and false are
  accepted.
- Every statement becomes a tuple of mode, subject, predicate, and object.  Modes are all, some,
  none, fact, deny, ask, and ask_all.  Statements are sorted and duplicates removed before
  compilation.  This canonicalizes supported paraphrases without deciding equivalence of arbitrary
  logical formulas.
- New proper names use a single uppercase-initial ASCII identifier, for example Ada or S.  Declared
  labels can localize names.  For relationship sentences keep subject and object names to one token.
  Use labels for roles and use explicit names instead of pronouns.  The decoder verifies that every
  rendered sentence parses back to the same statement.
- Questions never become premises.  A claim about some members does not imply a claim about all
  members.  For example, input “Some squares are rectangles.” and “Is every square a rectangle?” on
  separate lines yields UNKNOWN.
- Try “D is a diamond.” The core dictionary assigns diamond to Gemstone and Rhombus.  Write “D is a
  diamond [Rhombus].” or “D is a diamond [Gemstone].” to choose the meaning for that occurrence.
  Invalid choices and unsupported words are errors.

## Custom Vocabulary

```sh
model translate examples/language/campus.en.txt --vocab examples/language/campus.model --lang en --to es
```

The result includes “José es un estudiante.” The same individual is Joseph in English.  The
dictionary can store additional language labels, such as French, without providing sentence grammar
for those languages.

```model
ontology: Campus
version: 1
classes:
  - Learner
vocabulary:
  Learner:
    en: student | pupil | learner
    es: un estudiante | alumno
    fr: étudiant
```

The first label is preferred for output.  Supply a Spanish article for noun gender.  Use the English
article explicitly if the initial-letter heuristic is wrong.  Labels may be shared across concepts,
but input then requires an explicit choice within the expected kind.  Use `--vocab` to replace the
bundled `modellang_core/vocabulary.model` dictionary.

### Ontology Dictionaries

The [animal dictionary] gives `Animals.Mouse` the stable URI `urn:example:animals:001`.  It uses the
following entry under `vocabulary`.

```yaml
Mouse:
  source: MODEL animal vocabulary, entry 001
  en:
    label: mouse
    aliases: house mouse
    inflections:
      plural: mice
  es: un ratón | ratones
```

“Mouse,” “house mouse,” and “mice” identify one class.  The dictionary also declares `Small` and the
signature `Chases: [Cat, Mouse]`.  Neither declaration says anything about Jerry.  Run this example
from the repository root.

```python
from modellang_core import compile_text, v1

path = 'examples/language/mice.model'
question = 'Jerry is a mouse.\nIs Jerry small?'
for rule in ('', 'All mice are small.\n'):
    source = compile_text(rule + question, vocab=path)
    print(v1.ask('Jerry is_a Small', source=source)['status'])
```

The first answer is `UNKNOWN`.  Only the second passage supplies the rule that makes the answer
`PROVED`.  See the [dictionary specification] for permitted declarations and identity rules.

For dictionaries maintained by separate publishers, see [distribute ontology dictionaries].  Use
`model dictionary --project projects/jerry --define mice` after syncing the project.

To check names and signatures across dictionaries, run
`model check examples/language/cells/workspace.model`.  Both dictionaries declare `Cell`.  Their
namespaces keep the terms distinct.  For an example of a conflict, add the following top-level block
to a copy of the spreadsheet dictionary alongside the other example files and import that copy in
place of the original.

```yaml
uris:
  Cell: urn:model:Biology:Cell
```

The checker identifies the spreadsheet URI binding and the biology class declaration that supplies
the same ID.  Remove the override to restore the spreadsheet term’s own ID.

The compiled dictionary stores preferred labels, aliases, and inflected spellings in `vocabulary`.
The optional `term_metadata` map retains sources and named inflections by qualified term key.
Encoding a passage copies selected declarations, relevant spellings, and role signatures into the
new ontology.  Keep the original dictionary for its identifiers, attribution, and form tags.
Decoding renders statements and questions and rejects unsupported formulas, queries, imports, and
computations.

## Search the Standard Library

The installed CLI can search the bundled ontologies from any directory.  These commands do not add
any premises to your workspace.

```sh
model dictionary square
model dictionary --define StdGeometry.Square
model dictionary --module std.algebra --define square --json
model dictionary "cardiac muscle"
```

The first search finds both the geometry class and the algebra function.  Search ignores case and
matches parts of names and generated labels.  For example, `cardiac muscle` matches
`CardiacMuscleCell`, and `part of` matches `part_of`.  Omit the query to list all terms.  A search
with no matches succeeds with an empty result.

With `--define`, MODEL requires one full match.  An exact qualified ID takes precedence, so
`StdCategory.Identity` (class) and `StdCategory.identity` (relation) lead to different lines.  A
missing or ambiguous definition exits with status 2.  For example,
`model dictionary --define square` lists both candidates on standard error and exits.  Rerun it with
a qualified name or restrict the module as shown above.

Add `--json` for an array, even for a single definition.  Each entry includes the import name
(`module`), qualified ID (`name`), namespace, symbol, label, kind, section, source path, one-based
line, and original declaration text.  The path points into the installation running the command.

These views come from the bundled source files.  An import still loads the module's rules and facts.
The declaration-only restriction for custom `--vocab` files remains in effect.

## Validation and Review

The encoder parses and links generated MODEL, checks types, replays Horn inferences, checks
cardinalities, and tests premise consistency with Z3 before writing output.  Use `model prove` to
answer the questions.  Satisfiable input is not necessarily true in the world.  Translation checks
that the target text returns to the same normalized statements under the same dictionary.

### Optional Local Language-Model Adapter

Use this only when you have a compatible local chat-completions server already running.  The example
client posts to 127.0.0.1 on port 8080 by default, with the path /v1/chat/completions.  Specify a
model served by that process.

```sh
export MODEL_LOCAL_LLM='your-local-model-name'
export MODEL_LOCAL_PORT=8080
model suggest examples/language/freeform.en.txt --lang en --adapter tools/local_chat_adapter.py
```

The adapter gets the source sentences, templates, selected labels, and concept kinds.  It receives
no authority to add declarations to MODEL.  The CLI invokes an explicitly selected executable or
Python script.  Use only trusted adapters because they run with your permissions and can transmit
the input.  Ordinary encode, decode, and translate commands do not invoke an adapter.

An adapter reads one UTF-8 JSON request from stdin and returns a single object containing a
sentences array, with exactly one controlled sentence per input, in order.  The provided freeform
example could produce the following response.

```json
{"sentences":["S is a square."]}
```

Keep line breaks outside the sentence strings.  For example, `"S is a square.\n"` is invalid even
though the line break comes after the period.  The same rule applies to the original and proposed
sentences in a saved review.

MODEL rejects malformed or multiline proposals, count mismatches, changed parses of already
understood input, detected ambiguity, changed question status, lost explicit negation, and altered
numeric literals.  The `review_required` report pairs each original with a numbered candidate and
its normalized meaning.  Check unfamiliar prose carefully.  A fluent paraphrase can be wrong.

Suggestion stops before inference.  Use `model review` to select translations explicitly.  MODEL
checks the selected premises for consistency and rejects invalid combinations.  To check a claim
without asserting it, follow the [claim review example].

## Python Interface

```python
from modellang_core import compile_text, render_text, translate

text = "Every square is a rectangle.\nS is a square.\nIs S a rectangle?"
program = compile_text(text, lang="en", name="Demo")
print(render_text(program, lang="es"))
print(translate(text, "en", "es"))
```

The optional suggest(source, lang, provider, vocab=None) interface accepts a callable receiving the
request dictionary and returning the response dictionary.  It applies the same checks as the CLI.
The provider receives copies of the sentences and labels.  For example, if the input is
`S is a square.`, changing the request in place to `S is a rectangle.` still fails the meaning
check.  Translation and comparison read the vocabulary once per request.

[animal dictionary]: ../../examples/language/mice.model
[dictionary specification]: ../../spec/SPEC.md#ontology-dictionaries
[distribute ontology dictionaries]: ../distribution/README.md#distribute-ontology-dictionaries
[advanced English]: advanced.md
[claim review example]: semantics.md#check-an-ai-generated-claim
