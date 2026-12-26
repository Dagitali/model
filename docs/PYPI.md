<!--
PYPI.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Project description for PyPI and TestPyPI.

Maintainer Notes
- Use absolute documentation links and examples that work outside a checkout.
- Let the package index display the uploaded version.
-->

# MODEL

**Mathematical Ontology Decoder/Encoder Language**

MODEL lets you describe relationships, derive facts, and check mathematical claims.  Use the
interactive shell to explore a question, the command line to check an ontology, or the [Python SDK]
to integrate reasoning into an application.

## Installation

Use Python 3.13 or later in a virtual environment.  To install the stable release from PyPI, run

```sh
python -m pip install modellang-core
model --version
model self-test
```

The distribution is `modellang-core`.  Import the SDK with `from modellang_core import v1`.

## Try a Proof

Run `model` and enter these lines one at a time.

```text
Every square is a rectangle.
Every rectangle is a quadrilateral.
Tile is a square.
Is Tile a quadrilateral?
Why?
```

MODEL reports `PROVED Tile is_a Quadrilateral`.  The explanation shows how each rule applies.  Try
`Is every rectangle a square?` to see what remains unknown.  Enter `:quit` to exit.

## Documentation

Follow the [first ontology tutorial] to write a file, or browse the [user manual],
[language reference], and [documentation index].  The [project overview] covers the available
reasoning engines and examples.  See the [release notes] for compatibility changes and the
[support guide] for help.

MODEL is distributed under the [MIT License].

[MIT License]: https://github.com/Dagitali/model/blob/main/LICENSE
[user manual]: https://github.com/Dagitali/model/blob/main/MANUAL.md
[project overview]: https://github.com/Dagitali/model/blob/main/README.md
[Python SDK]: https://github.com/Dagitali/model/blob/main/SDK.md
[support guide]: https://github.com/Dagitali/model/blob/main/SUPPORT.md
[documentation index]: https://github.com/Dagitali/model/blob/main/docs/README.md
[release notes]: https://github.com/Dagitali/model/blob/main/docs/releases/README.md
[first ontology tutorial]: https://github.com/Dagitali/model/blob/main/docs/tutorials/first-ontology.md
[language reference]: https://github.com/Dagitali/model/blob/main/spec/SPEC.md
