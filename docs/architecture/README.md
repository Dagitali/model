<!--
README.md
model/docs/architecture

Copyright © 2026 Dagitali LLC.  All rights reserved.

Architecture navigation and an editor troubleshooting example.

Maintainer Notes
- Trace saved files and unsaved buffers through their respective entry points.
- Keep the component map and change-impact links current when modules move.
-->

# Architecture Notes

Read the [component map] for ownership and the [design decisions] for compatibility constraints.
Use the [change impact map] before modifying an interface.

To trace an editor issue, compare the same input in a saved file and an unsaved buffer.  Start in
the [server], then check the [document index] and [module resolver].  A CLI-only reproduction
narrows the investigation to shared language behavior.

[component map]: ../../ARCHITECTURE.md
[design decisions]: ../../DESIGN.md
[document index]: ../../modellang_core/editor.py
[module resolver]: ../../modellang_core/modules.py
[server]: ../../modellang_core/server.py
[change impact map]: change-impact-map.md
