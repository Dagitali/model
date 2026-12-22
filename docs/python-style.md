<!--
python-style.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Python source, typing, and documentation conventions.

Maintainer Notes
- Check examples against the supported Python versions and source policies.
-->

# Python Source Conventions

Target Python 3.10.  Run `make format` to apply the locked Ruff formatter and import order.  Use
single-quoted strings and an 88-column code target.  Limit docstrings to 79 columns including
indentation.  Keep examples, diagnostic literals and generated data intact.

- [Public Contracts](#public-contracts)
- [Enforcement](#enforcement)

## Public Contracts

Write a module overview and a NumPy-style docstring for each public callable.  Describe meaning,
units, ordering, optional fields, mutation and failure behavior where relevant.  Use Parameters,
Returns or Yields, and Raises sections as applicable.  Explain which errors become returned
diagnostics.  Popo also detects locally caught raises, so label them as internal when documenting a
handler.

Use one parameter per line with a trailing comma except for a sole receiver.  Prefer specific result
types, including TypedDict for structured wire responses.  Keep runtime checks for data from users,
files and external processes.  Preserve evaluated annotation dependencies, dataclass field order and
command registration order.  Otherwise alphabetize independent declarations within a logical group.
Use explicit relative imports inside the package.  Keep deferred imports for optional engines and
circular dependencies.

## Enforcement

- `make check-python-source` checks signatures, parameter layout, module summaries, declaration docs
  and NumPy contracts on the files selected in [pyproject.toml].  These files include explicit
  receiver annotations because the checker inspects receivers.
- `make typecheck` runs strict mypy on that set and checks a typed consumer.  Imported modules
  supply signatures while diagnostics outside the selected set remain in the audit.
- `make type-audit` checks the entire package.  It currently reports outstanding errors.  Add a
  module to both lists once its implementation and docstrings pass.
- `make test-meta` checks exported functions, constructors, result fields and source overviews.  It
  also enforces 88 columns for the strict set and checks docstring width and parameter layout across
  the implementation and tools.
- `make test-e2e` checks the installed Python archives.

See [SDK v1] and [logic] for examples.

[logic]: ../modellang_core/logic.py
[SDK v1]: ../modellang_core/v1.py
[pyproject.toml]: ../pyproject.toml
