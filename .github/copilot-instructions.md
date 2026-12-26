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
tests and the [validation commands] to check your changes.  Preserve proof verdicts, diagnostic
locations, and SDK v1 output.

Follow the [Python source conventions] and [documentation obligations].  Limit documentation to 79
columns.  Read the [delivery rules] before changing automation.

<!-- mermaid-ai-skills:start -->
## Mermaid Diagrams

When the user asks to create, edit, or visualize a diagram, follow the [Mermaid instructions].
<!-- mermaid-ai-skills:end -->

[agent instructions]: ../AGENTS.md
[documentation obligations]: ../AGENTS.md#documentation-obligations
[validation commands]: ../AGENTS.md#validation-commands
[delivery rules]: ../CI-CD-WORKFLOWS.md
[contributing guide]: ../CONTRIBUTING.md
[change impact map]: ../docs/architecture/change-impact-map.md
[Python source conventions]: ../docs/python-style.md
[Mermaid instructions]: instructions/mermaid.instructions.md
