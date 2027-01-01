<!--
README.md
model/docs/presentation

Copyright © 2027 Dagitali LLC.  All rights reserved.

Display proof and analogy evidence without running an interactive client.

Maintainer Notes
- Keep the examples relative to the repository root.
-->

# Presenting Evidence

Run these examples from the repository root to compare the same proof in formal text, LaTeX, and
Lean, then inspect the premises selected by proof search.

```sh
uv run model explain examples/proofs/squares.model --level formal
uv run model explain examples/proofs/squares.model --format latex
uv run model export examples/proofs/squares.model --format lean
uv run model search examples/search/geometry.model --goal tile_shape
```

For Python callers, the following modules live under `modellang_core`.  They consume results without
starting the CLI or shell.  Replay a Horn certificate before formatting its payload.  Formatting
alone does not check a proof.

| Function | Input | Output |
| --- | --- | --- |
| `presentation.analogy.display_analogy` | Mapping report | Prints obligations and transfer decisions in order |
| `presentation.explanations.explain` | Horn payload, detail level, and LaTeX flag | Text or LaTeX string |
| `presentation.rendering.render` | Signed atom | Human-readable sentence |
| `presentation.search.format_search` | Search result | Text with readable names and supporting premises |
| `interop.lean_proofs.lean` | Horn payload | Lean source with explicit premises |

The [Lean interchange guide] covers the separate formula and function translator.  See
[proof search] for evidence and solver budgets.

[Lean interchange guide]: ../interop/lean.md
[proof search]: ../logic/search.md
