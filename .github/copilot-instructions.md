# MODEL contributions

Follow [AGENTS.md](../AGENTS.md) and the
[change impact map](../docs/architecture/change-impact-map.md).  Use Python 3.10-compatible syntax
and the locked Ruff configuration.  Keep proof verdicts, source positions and SDK v1 output stable.
Exercise changed behavior with a minimal regression test and a matching example.  Keep editor source
and its generated bundle together.

Run `make setup` then `make check`.  Report skipped checks explicitly.  Review
[delivery rules](../CI-CD-WORKFLOWS.md) before changing automation.

Use [Python source conventions](../docs/python-style.md) for typing, parameter layout and
NumPy-style docstrings.  Keep documentation within 79 columns.  Preserve runtime validation and SDK
error fields.  Include `make typecheck test-meta` for public API changes.
