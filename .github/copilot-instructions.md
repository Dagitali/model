<!--
copilot-instructions.md
model/.github

Copyright © 2026 Dagitali LLC.  All rights reserved.

Repository guidance for GitHub Copilot.

Responsibilities
- Direct contributors to the authoritative repository policies.
- Route diagram requests to shared, portable Mermaid guidance.

Maintainer Notes
- Keep AGENTS.md authoritative; avoid duplicating development policy here.
- Do not require editor extensions or external services for ordinary changes.
- Preserve the Mermaid section markers when editing its shared guidance.
-->

# Repository Instructions

Follow the [agent instructions] and [contributing guide].  Use the [change impact map] to select
tests.  Use Python 3.10-compatible syntax and the locked Ruff configuration.  Preserve proof
verdicts, source positions, runtime validation and SDK v1 output, including error fields.  Keep
editor source and generated bundles in sync.  Include a minimal regression test and a matching
example for behavior changes.

Follow the [Python source conventions] for typing, parameter layout and NumPy-style docstrings.  Use
Title Case for Markdown headings, GitHub release categories and issue form labels.  Match each table
of contents entry to the exact wording and capitalization of the heading it links to.  Sort
reference definitions by destination at the end of the file.  Limit documentation to 79 columns.

Run `make setup` and `make check`.  Use `make docs` to check headings, contents entries and links.
Include `make typecheck test-meta` for public API changes.  Report skipped checks and read the
[delivery rules] before changing automation.

<!-- mermaid-ai-skills:start -->
## Mermaid Diagrams

When the user asks to create, edit, or visualize a diagram, follow the [Mermaid instructions].
<!-- mermaid-ai-skills:end -->

[agent instructions]: ../AGENTS.md
[delivery rules]: ../CI-CD-WORKFLOWS.md
[contributing guide]: ../CONTRIBUTING.md
[change impact map]: ../docs/architecture/change-impact-map.md
[Python source conventions]: ../docs/python-style.md
[Mermaid instructions]: instructions/mermaid.instructions.md
