<!--
first-ontology.md
model/docs/tutorials

Copyright © 2026 Dagitali LLC.  All rights reserved.

First proof, explicit negation, and inspection of supporting evidence.

Maintainer Notes
- Check results against the negation example and Python API.
-->

# Prove Your First Ontology

- [Prove the Example Claims](#prove-the-example-claims)
- [Ask the Opposite Question](#ask-the-opposite-question)

## Prove the Example Claims

Run the following commands from the repository root in a POSIX shell.

```sh
make setup
. .venv/bin/activate
model prove examples/negation.model
```

The [example] declares that Tile is a square.  The rule `exclude` derives an explicit negative
conclusion about circles.  The rule `record` combines both statements.  Look for two PROVED lines
and the numbered support for each.

## Ask the Opposite Question

```python
from modellang_core import v1

path = 'examples/negation.model'
answer = v1.ask('Tile is_a Circle', file=path)
assert answer['status'] == 'DISPROVED'
selection = v1.select('?x where ¬?x is_a Circle', file=path)
assert selection['rows'] == [['Tile']]
```

The first call asks whether Tile is a circle.  The proof of the opposite claim explains DISPROVED.
The second call searches for objects known to be outside that class.  Try the [REPL] to explore the
difference between explicit negation and UNKNOWN.

[REPL]: ../../REPL.md
[example]: ../../examples/negation.model
