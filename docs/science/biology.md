<!--
biology.md
model/docs/science

Copyright © 2026 Dagitali LLC.  All rights reserved.

Taxonomic and anatomical relationships in the biology example.

Maintainer Notes
- Keep subclass, membership, and part relationships distinct.
-->

# Biology

A cat belongs to a species.  Its heart is an organ.  A muscle cell can be part of that heart without
being an organ itself.  MODEL records these as separate claims, each with its own proof.

- [Run the Example](#run-the-example)
- [Write a Biology Block](#write-a-biology-block)
  - [Taxonomy](#taxonomy)
  - [Anatomy](#anatomy)
- [Ask Questions](#ask-questions)
- [References for the Example](#references-for-the-example)

## Run the Example

From the extracted MODEL directory, run these commands.

```sh
model run examples/sciences/biology.model
model biology lineage examples/sciences/biology.model Luna
model biology parts examples/sciences/biology.model Luna
model biology containers examples/sciences/biology.model MuscleCell
model repl examples/sciences/biology.model < examples/repl/biology.repl
```

The [example] uses a fictional domestic cat named Luna.  It proves ten claims and queries which of
Luna's recorded parts are organs.  The result is LunaHeart.  The sample describes only a few
structures.  It makes no claim that the cat has only one organ.

## Write a Biology Block

```model
ontology: Cat
version: 1
imports:
  bio: std.biology
biology:
  taxonomy:
    Mammalia: class
    Felidae: family in Mammalia
    Felis: genus in Felidae
    Felis_catus: species in Felis
  organisms:
    Luna: Felis_catus
  anatomy:
    Circulation: CardiovascularSystem part_of Luna
    LunaHeart: Heart part_of Circulation
    Myocardium: MuscleTissue part_of LunaHeart
    MuscleCell: CardiacMuscleCell part_of Myocardium
rules:
  mammal: ?x bio.in_taxon Mammalia ⇒ ?x is_a bio.Mammal
prove:
  - Luna is_a bio.Vertebrate
  - Luna bio.in_taxon Felidae
  - Luna has_a bio.has_part MuscleCell
  - MuscleCell bio.part_of LunaHeart
  - ¬MuscleCell is_a bio.Organ
```

The import alias is arbitrary.  Keep the same alias in your rules and proof requests.  The shorthand
uses the first direct std.biology import.  Use identifiers with underscores for names containing
spaces.  A taxon such as Mammalia is an individual whose rank is Class.  Mammal is a class of
organisms.  The explicit mammal rule connects those two representations.  No classification is
guessed from a name.

### Taxonomy

The supported ranks, from broadest to most specific, are domain, kingdom, phylum, class, order,
family, genus, and species.  An entry can begin at any rank.  A parent names the next broader taxon
recorded in this file, so intermediate ranks may be omitted.  The shortened example skips order.
The full example includes Carnivora.

| Statement | Meaning |
| --- | --- |
| `Felis_catus is_a bio.Species` | The taxon has species rank. |
| `Felis_catus bio.parent_taxon Felis` | Felis is the recorded parent. |
| `Felis_catus bio.subtaxon_of Felidae` | Ancestry extends through the recorded parent chain. |
| `Luna bio.classified_as Felis_catus` | Luna's primary classification is Felis_catus. |
| `Luna bio.in_taxon Felidae` | Luna belongs to this broader taxon by inheritance. |

The model supports one primary classification per organism and one parent per taxon.  It rejects
cycles, conflicting ranks, and reversed rank order.  Unranked taxa can be declared with ordinary
facts.  The eight ranks are a simplified teaching scheme.  The library does not include a global
species catalogue or infer evolutionary distances.

### Anatomy

The anatomy block accepts Cell, Tissue, Organ, OrganSystem, Heart, MuscleTissue, CardiacMuscleCell,
and CardiovascularSystem.  A bare class declares a structure.  Adding part_of records a direct
connection within the model.  This shorthand compiles to bio.direct_part_of.  Use a regular fact
with bio.part_of for containment when the intermediate structures are unspecified.

| Statement | Meaning |
| --- | --- |
| `LunaHeart is_a bio.Organ` | Classification of one structure. |
| `Luna has_a bio.has_component Circulation` | A direct component of Luna. |
| `MuscleCell bio.direct_part_of Myocardium` | The inverse direct connection. |
| `Luna has_a bio.has_part MuscleCell` | Containment through the recorded chain. |
| `MuscleCell bio.part_of Luna` | The inverse containment relation. |

In MODEL, has_a introduces a named property or relation and its value.  The predicates
bio.has_component and bio.has_part determine whether direct or general containment is intended.  The
shorter form `Luna bio.has_part MuscleCell` has exactly the same meaning.  Nested parts never
acquire the class or taxonomic membership of their containing structure through containment alone.

The ontology explicitly excludes organ membership for cells, tissues, and organ systems, and
excludes organism membership for organs.  A cell may itself be an organism.  These are modeling
choices for this teaching ontology.  Unrecorded relationships remain unknown unless the ontology
proves their negations.

## Ask Questions

Start `model repl examples/sciences/biology.model`. Try the following lines.

```text
:biology lineage Luna
:biology parts Luna
:biology containers MuscleCell
Is Luna a mammal?
Is Luna in Felidae?
Is MuscleCell part of LunaHeart?
Why?
Does Luna have MuscleCell as a part?
Is MuscleCell a direct part of LunaHeart?
Is MuscleCell an organ?
```

The last two questions illustrate different outcomes.  A direct link to the heart is UNKNOWN because
the recorded route passes through tissue.  Organ membership is DISPROVED by the cell exclusion rule.

The navigation commands show the current rule closure.  DIRECT marks an immediate connection.
NESTED gives one shortest recorded path through direct links.  A general relation without such a
path is displayed by its predicate name.  Use `:ask` or a proof request for a logical check,
including any additional first-order axioms.  Declarative English edits such as
`MuscleCell is part of LunaHeart.` assert general containment.  Use “is a direct part of” for an
immediate link.  Use `:undo` to reverse an edit.

## References for the Example

- [NCBI Taxonomy Browser, Felis catus][NCBI].  The example selects major ranks and uses Animalia for
  the animal kingdom.
- [OpenStax, Structural Organization of the Human Body][OpenStax].  Background on levels of
  anatomical organization.

[example]: ../../examples/sciences/biology.model
[OpenStax]: https://openstax.org/books/anatomy-and-physiology-2e/pages/1-2-structural-organization-of-the-human-body
[NCBI]: https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?name=Felis+catus
