<!--
MANUAL.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

User guidance for writing, running, and inspecting ontologies.

Maintainer Notes
- Verify command examples against the CLI and linked sample files.
-->

# MODEL User Manual

MODEL records premises and asks what follows from them.  Begin with a small file whose results you
can predict.  A successful proof establishes a conclusion relative to the recorded premises.

- [Install MODEL](#install-model)
- [Build a Small Ontology](#build-a-small-ontology)
- [Explore Without Editing](#explore-without-editing)
- [Translate Controlled English](#translate-controlled-english)
- [Choose a Reference](#choose-a-reference)

## Install MODEL

Use Python 3.13 or later.  The first installation needs access to the dependencies or a populated
package cache.  From the root of a checkout or extracted source ZIP, use uv to install the CLI in an
isolated environment.

```sh
uv tool install .
model --version
model self-test
```

If you downloaded the wheel from a GitHub release, run
`uv tool install ./modellang_core-0.1.0-py3-none-any.whl` from the download directory instead.  The
source ZIP does not include a wheel.

To install from source with pip, create a fresh environment.  On macOS or Linux, run these
commands from the project root.

```sh
python3 -m venv .model-env
. .model-env/bin/activate
python -m pip install .
model self-test --json
```

On Windows use `py -m venv .model-env` and run `.model-env\Scripts\python.exe -m pip install .`.
Use `.model-env\Scripts\model.exe` for the commands below.  The self-test checks dependency loading,
standard library reasoning, SI dimensions and symbolic probability.  If the shell finds an earlier
executable, check `command -v model` or `Get-Command model` and the active environment.

## Build a Small Ontology

Save this UTF-8 text as `tiles.model`.  Use two spaces per indentation level.  The file declares an
individual tile, a rule about squares and a rule about rectangles.  The question about the tile
follows from both rules.

```model
ontology: Tiles
version: 1
declarations: implicit
facts:
  - Tile is_a Square
rules:
  inclusion:
    given: ?x is_a Square
    infer: ?x is_a Rectangle
  sides:
    given: ?x is_a Rectangle
    infer: ?x has_a sides 4
proofs:
  - Tile has_a sides 4
queries:
  rectangles:
    select: ?x
    where: ?x is_a Rectangle
```

```sh
model check tiles.model
model prove tiles.model
model run tiles.model
model infer prove tiles.model 'Tile is_a Rectangle'
model infer select tiles.model '?x where ?x is_a Rectangle' --json
```

`check` validates the definitions and consistency.  `prove` checks the saved obligations.  `run`
also evaluates the query.  The projected result has one row containing `Tile`.  In `infer`, quote an
expression as one argument in the shell so wildcard and operator characters remain intact.

## Explore Without Editing

Run `model` without arguments.  Enter these commands directly at the prompt.

```text
:help
:load tiles.model
:ask Tile is_a Rectangle
:why
:ask Tile is_a Circle
:select ?x where ?x is_a Rectangle
:help infer
:quit
```

The question about a circle returns UNKNOWN.  To record an explicit negative, add
`- ¬Tile is_a Circle` under `facts` with the same indentation as the first fact.  Reload the file.
The positive claim now returns DISPROVED.  Adding the positive claim as a fact too would introduce a
contradiction.

## Translate Controlled English

Try `model translate examples/language/shapes.en.txt --lang en --to es` from the release directory.
Inspect the vocabulary and the statements before treating a translation as knowledge.  See
[controlled language] and [document review] for disambiguation and citations.

## Choose a Reference

| Task | Reference |
| --- | --- |
| Write rules, compact tables or typed modules | [Native grammar] and [modules] |
| Understand syntax, scope, precedence and results | [Language reference] and [EBNF] |
| Compare numeric, modal and logical claims | [Unified reasoning] |
| Explore measurements or a scientific ontology | [SI] and [science examples] |
| Inspect proofs or exchange with Lean | [Proofs] and [Lean] |
| Automate queries or use VS Code | [SDK] and [editor] |
| Move an existing project | [Compatibility and migration] |

For help use `model --help`, `model prove --help` or `:help` inside the REPL.  When a command fails,
inspect the reported source line first.  Check indentation, header version, spelling, variable
bindings and import paths.  Use a file for imports so the resolver has a base directory.

[Compatibility and migration]: COMPATIBILITY.md
[document review]: DOCUMENTS.md
[editor]: EDITOR.md
[Native grammar]: LANGUAGE.md
[Lean]: LEAN.md
[modules]: MODULES.md
[controlled language]: NATURAL_LANGUAGE.md
[Proofs]: PROOFS.md
[Unified reasoning]: REASONING.md
[science examples]: SCIENCES.md
[SDK]: SDK.md
[SI]: SI.md
[Language reference]: spec/SPEC.md
[EBNF]: spec/model.ebnf
