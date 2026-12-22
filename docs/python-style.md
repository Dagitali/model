<!--
python-style.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Python source conventions, type hints, and NumPy-style docstrings.

Maintainer Notes
- Check examples against the supported Python versions and source policies.
- Distinguish Popo’s syntax checks from type checking and runtime validation.
-->

# Python Source Conventions

Target Python 3.13.  Run `make format` to apply the locked Ruff formatter and import order.  Use
single-quoted strings and an 88-column code target.  Limit docstrings to 79 columns including
indentation.  Keep examples, diagnostic literals and generated data intact.

- [Public Contracts](#public-contracts)
  - [Type Hints and Signatures](#type-hints-and-signatures)
  - [NumPy Docstrings](#numpy-docstrings)
  - [Declaration Order and Imports](#declaration-order-and-imports)
- [Enforcement](#enforcement)

## Public Contracts

Use the [API guide] to identify the public operations and result types.  When changing an interface,
check how callers supply inputs, interpret the result and handle failures.

### Type Hints and Signatures

Annotate parameters and return values.  Prefer specific types over `Any` at public boundaries.  Use
`TypedDict` for structured results such as [`CheckResult`][CheckResult].  Keep runtime validation
for data from users, files and external processes.

Put each parameter and its default on a separate line with a trailing comma.  A signature with no
parameters or only `self` can stay on one line.  The layout exception for `self` does not remove the
annotation requirement in files selected for Popo’s source checks.

For example, the [SDK v1] signature for `check` makes `file` keyword-only.

```python
def check(
    source: str | None = None,
    *,
    file: str | Path | None = None,
) -> CheckResult:
    ...
```

Exactly one of `source` and `file` must have a value other than `None`.  The SDK raises `SDKError`
with code `INVALID_PARAMS` if both have values or both are `None`.

### NumPy Docstrings

Write a module overview and document each public callable.  In the files selected for
`check-python-source`, Popo also checks classes, private functions and nested definitions.  Count
indentation and quote delimiters toward the 79-column documentation limit.

| Section | What to document |
| --- | --- |
| `Parameters` | Match the signature names, excluding an initial `self` or `cls`.  Describe units, defaults and mutation where relevant. |
| `Returns` | Explain the result, its ordering, optional fields and any returned diagnostics. |
| `Yields` | Describe each value a generator produces and the order of iteration. |
| `Raises` | Name the exception and the condition that causes it.  Identify locally caught exceptions as internal. |

The [diagnostics module] returns warnings from `lint` in source order.  Document those warnings
under `Returns`.  The SDK reports invalid input to `v1.check` through `SDKError`, which belongs
under `Raises`.  Popo detects explicit `raise` statements, including caught ones.  Review calls to
helpers for additional failures that can reach the caller.

### Declaration Order and Imports

Preserve evaluated annotation dependencies, dataclass field order and command registration order.
Alphabetize independent declarations within a logical group.  Use explicit relative imports inside
the package.  Keep deferred imports for optional engines and circular dependencies.

## Enforcement

Run these checks from the repository root after `make setup`.  In [pyproject.toml],
`tool.popo.python-source.include` and `tool.mypy.files` select the same files.  The
[Python policy tests] check that the two lists stay aligned.

- `make check-python-source` runs `popo check-python-source`.  It parses the selected files without
  importing them and checks annotations, parameter layout, module summaries, declaration docstrings
  and NumPy sections.
- `make typecheck` runs strict mypy on that set and checks a typed consumer.  Imported modules
  supply signatures while diagnostics outside the selected set remain in the audit.
- `make type-audit` checks the entire package.  It currently reports outstanding errors.  Add a
  module to both lists once its implementation and docstrings pass.
- `make test-meta` checks exported functions, constructors, result fields and source overviews.  It
  also enforces 88 columns for the strict set and checks docstring width and parameter layout across
  the implementation and tools.
- `make test-e2e` checks the installed Python archives.

See [SDK v1] and [logic] for examples.

[CheckResult]: ../modellang_core/contracts.py
[diagnostics module]: ../modellang_core/diagnostics.py
[logic]: ../modellang_core/logic.py
[SDK v1]: ../modellang_core/v1.py
[pyproject.toml]: ../pyproject.toml
[Python policy tests]: ../tests/meta/repository/test_m_python_policy.py
[API guide]: api/README.md
