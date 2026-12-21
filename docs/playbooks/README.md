# Change playbooks

- [Change a language feature](#change-a-language-feature)
- [Update a runtime dependency](#update-a-runtime-dependency)

## Change a language feature

1. Reproduce the old behavior with a small input and identify its language header.
2. Record expected verdicts, diagnostics and serialized output.  Check the
   [impact map](../architecture/change-impact-map.md) for affected clients.
3. Add regression tests, update the implementation and revise the specification and examples
   together.
4. Run `make check` and capture any changed SDK or proof output in the PR.

## Update a runtime dependency

1. Edit both the project requirement and its mirror in `requirements.txt`.
2. Run `uv lock` and inspect version, platform and hash changes.
3. Run `make setup check`.  For packaging changes, follow the
   [release checks](../releases/README.md).
4. Review matrix results before merging.  Restore the previous declarations and lock together if
   needed.
