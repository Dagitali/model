<!--
README.md
model/docs/architecture

Copyright © 2026 Dagitali LLC.  All rights reserved.

Architecture navigation, component ownership, and editor diagnostics.

Maintainer Notes
- Trace saved files and unsaved buffers through their respective entry points.
- Keep the component map and change-impact links current when modules move.
- Keep implementation evidence separate from proposed design changes.
-->

# Architecture Notes

Start with the [architecture overview], then use the [component map] to trace requests from the CLI,
SDK or editor to the language engines.  The [design decisions] explain the compatibility
constraints.  Before changing a public interface, use the [change-impact map] to select tests and
the [interface checklist] to review the effect on existing clients.  The [shared procedures] index
links each checklist to the corresponding MODEL policy.

For a change that crosses components, trace the request from its entry point to the code that
produces the result.  The [API guide] distinguishes Python exports from SDK v1 operations.  The
[source inventory] pairs each public contract with its implementation and validation command.

To trace an editor issue, compare the same input in a saved file and an unsaved buffer.  If the CLI
reproduces the issue with the saved files, investigate the shared language implementation.  If only
the editor reproduces it, start in the [server], then check the [document index] and
[module resolver].

For example, the [import buffer test] opens an unsaved dependency that defines `Tile` while the file
on disk still defines `Box`.  The importing document's diagnostic clears and Go to Definition finds
`Tile` without a save.  Run the test from the repository root in the [quality environment].

```sh
python -m unittest tests.test_editor.EditorTests.test_import_buffers
```

[component map]: ../../ARCHITECTURE.md
[design decisions]: ../../DESIGN.md
[architecture overview]: ../../README.md#architecture
[document index]: ../../modellang_core/editor.py
[module resolver]: ../../modellang_core/modules.py
[server]: ../../modellang_core/server.py
[import buffer test]: ../../tests/test_editor.py
[quality environment]: ../REPOSITORY_TOOLS.md
[API guide]: ../api/README.md
[shared procedures]: ../engineering.md#shared-procedures
[source inventory]: ../source-inventory.md#maintained-sources
[change-impact map]: change-impact-map.md
[interface checklist]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
