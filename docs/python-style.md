<!--
python-style.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Python source conventions and documentation checks.

Maintainer Notes
- Keep examples aligned with the SDK and the Python policy in pyproject.toml.
- Distinguish Popo’s read-only checks from formatting, typing, and runtime validation.
-->

# Python Source Conventions

- [Status and Boundaries](#status-and-boundaries)
- [Public Contracts](#public-contracts)
  - [Type Hints and Signatures](#type-hints-and-signatures)
  - [NumPy Docstrings](#numpy-docstrings)
  - [Declaration Order and Imports](#declaration-order-and-imports)
- [Enforcement](#enforcement)

## Status and Boundaries

Target Python 3.13.  Use single-quoted strings, an 88-column code target, and a 79-column docstring
limit.  Run `make format` to sort imports and format Python files with the locked Ruff version.
Preserve examples, diagnostic literals, and generated data.

The [Python policy tests] check documentation and type hints across the package, tools, examples,
launchers, and tests.  For the files selected in [pyproject.toml], `popo check-python-source` parses
Python syntax without importing or modifying the files.  It checks whether annotations are present.
Mypy checks how the code uses those types.  Validate external data at runtime.

## Public Contracts

Use the [API guide] to identify the public operations and result types.  When changing an interface,
check how callers supply inputs, interpret the result, and handle failures.

### Type Hints and Signatures

Annotate parameters and return values.  Prefer specific types over `Any` at public boundaries.  Use
`TypedDict` for structured results such as [`CheckResult`][CheckResult].  Keep runtime validation
for data from users, files, and external processes.

Put each parameter and its default on a separate line with a trailing comma.  Include
positional-only, keyword-only, and variadic parameters.  A signature with no parameters or only
`self` can stay on one line.  Annotate every function and method, including nested helpers.  Use
`self: Self` for instances, `cls: type[Self]` for class methods, and `-> None` for functions that
return no value.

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

Document every module, class, function, and method, including private helpers, nested functions,
constructors, properties, and tests.  Use a concise summary for a test or other routine with no
parameters, result, or exceptions.  Add the applicable NumPy sections for other declarations.  Count
indentation and quote delimiters toward the 79-column documentation limit.

Start the module docstring with its dotted `:mod:` name and a blank line, then summarize its
purpose.  For `__init__.py`, use the package name and end the first line with `package.` In test
modules, identify the component or contract under test.  Use an optional `Notes` section for scope,
limitations, and maintainer guidance.  Keep command help separate from documentation markup.

```python
"""
:mod:`modellang_core.language.diagnostics` module.

Report syntax errors and lint warnings in MODEL source.

Notes
-----
Positions use one-based Unicode columns in the original text.
"""
```

| Section | What to Document |
| --- | --- |
| `Attributes` | Describe data class fields and SDK result fields, including units and optional values. |
| `Parameters` | Match the signature names, excluding an initial `self` or `cls`.  Include `*args` and `**kwargs` when present.  Describe units, defaults, and mutation where relevant. |
| `Returns` | Explain the result, its ordering, optional fields, and any returned diagnostics. |
| `Yields` | Describe each value a generator produces and the order of iteration. |
| `Raises` | Name the exception and the condition that causes it.  Identify locally caught exceptions as internal. |

The [diagnostics module] returns warnings from `lint` in source order.  Document those warnings
under `Returns`.  The SDK reports invalid input to `v1.check` through `SDKError`, which belongs
under `Raises`.  Popo detects explicit `raise` statements, including caught ones.  Review calls to
helpers for additional failures that can reach the caller.  Document a nested function's results and
exceptions in its own docstring.

### Declaration Order and Imports

Preserve evaluated annotation dependencies, dataclass field order, and command registration order.
Alphabetize independent declarations within a logical group.  Use explicit relative imports inside
the package.  Keep deferred imports for optional engines and circular dependencies.

Group related top-level declarations between `# SECTION: LABEL` and `# !SECTION` comments.  Use
uppercase labels such as `CONSTANTS`, `DATA CLASSES`, `FUNCTIONS`, and `TESTS`.  If dependencies
split a group, number its parts in source order, as in `FUNCTIONS (1 of 2)` and
`FUNCTIONS (2 of 2)`.  Keep the module overview in the docstring.  Preserve shebangs, encoding
declarations, license notices, and tool directives in their required positions.

## Enforcement

MODEL enables the following [Popo Python conventions] in [pyproject.toml].  The excerpt omits the
file list.  The [Python policy tests] require `tool.popo.python-source.include` and
`tool.mypy.files` to select the same files.

```toml
[tool.popo.python-source]
annotations = true
documentation-width = 79
file-overviews = true
parameter-lines = true
declaration-docs = true
parameter-docs = true
return-docs = true
raises-docs = true
```

Run these checks from the repository root after `make setup`.

- `make check-python-source` runs `popo check-python-source`.  It parses the selected files without
  importing them and checks annotations, parameter layout, module summaries, declaration docstrings,
  and NumPy sections.
- `make typecheck` runs strict mypy on that set and checks a typed consumer.  Imported modules
  supply signatures while diagnostics outside the selected set remain in the audit.
- `make type-audit` checks the entire package.  It currently reports outstanding errors.  Add a
  module to both lists once its implementation and docstrings pass.
- `make test-meta` checks exported functions, constructors, result fields, and source overviews.  It
  checks docstring presence, width, and required NumPy sections across the project, including tests
  and examples.  It also checks parameter layout in the implementation and tools and enforces 88
  columns for the strict set.
- `make test-e2e` checks the installed Python archives.

See [SDK v1] and [logic] for examples.

[diagnostics module]: ../modellang_core/language/diagnostics.py
[logic]: ../modellang_core/logic/horn.py
[CheckResult]: ../modellang_core/sdk/contracts.py
[SDK v1]: ../modellang_core/v1.py
[pyproject.toml]: ../pyproject.toml
[Python policy tests]: ../tests/meta/repository/test_m_python_policy.py
[API guide]: api/README.md
[Popo Python conventions]: https://github.com/Dagitali/popo/blob/main/docs/source-and-log-checks.md#python-conventions
