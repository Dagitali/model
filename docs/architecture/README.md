# Architecture guide

Read the [component map](../../ARCHITECTURE.md) for ownership and the
[design decisions](../../DESIGN.md) for compatibility constraints.  Use the
[change impact map](change-impact-map.md) before modifying an interface.

To trace an editor issue, compare the same input in a saved file and an unsaved buffer.  Start in
the [server](../../modellang_core/server.py), then check the
[document index](../../modellang_core/editor.py) and
[module resolver](../../modellang_core/modules.py).  A CLI-only reproduction narrows the
investigation to shared language behavior.
