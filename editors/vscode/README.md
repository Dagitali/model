<!--
README.md
model/editors/vscode

Copyright © 2026 Dagitali LLC.  All rights reserved.

VS Code extension setup and language support.

Maintainer Notes
- Check command names and settings against the extension manifest.
-->

# MODEL Language Support

- [Requirements](#requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Features](#features)
- [Documentation](#documentation)

## Requirements

Use VS Code 1.91 or later in the 1.x series and Python 3.13 or later.  The VSIX includes the
JavaScript client.  It does not install a Python interpreter or fetch ontology packages.

## Installation

Download the `modellang-core` wheel and VSIX from the same [GitHub release].  Follow the matching
[release archive] entry to install the wheel.  Confirm the version with `model --version`, then
select the VSIX using **Extensions → … → Install from VSIX**.  Open a `.model` file in a trusted
workspace.  If needed, select MODEL with the language mode picker.

## Configuration

The extension runs `model lsp`.  If the CLI is outside your `PATH`, set `model.serverPath` in User
Settings to the absolute path of the `model` executable and reload the window.  For a remote
workspace, install the CLI on the host running the extension.

## Features

- Choose **MODEL: Construct Proof** to select a goal, apply rules, ask for a verified hint, and
  export a completed signed Horn proof.  Dismiss and reopen the picker to continue on unchanged
  source.
- Choose **MODEL: Open Knowledge Graph** for an interactive view beside the editor.  Graphs follow
  MODEL text edits.
- Choose **MODEL: Start REPL** to experiment on a copy of the saved ontology.  Try
  `Every square is a rectangle.` in an empty session.  Type `:help` for shell commands or `:proof`
  for guided construction.
- Inspect proof results in Problems.  Disproved and refuted goals are errors.  Unresolved goals are
  warnings.
- Use the `stdimport` snippet to choose a bundled ontology.  Type a backslash followed by `forall`,
  `exists`, `implies`, `xor`, or `nat` for mathematical completion.
- Use Go to Definition, Find All References, and Rename Symbol on hierarchical declarations.  Rename
  excludes installed dependencies and tables.
- Complete dictionary labels, aliases, and inflections as qualified references.  Use F12 to inspect
  candidate definitions for an ambiguous term.  After sync, locked definitions work offline.
- Use Quick Fix on a highlighted name to review spelling or qualification suggestions.  For
  ambiguous names, choose the intended import alias.  Recheck Problems after applying an edit.
- Choose Format Document, or enable `editor.formatOnSave` for `model-lang`.
- Click a proof link above a goal or run **MODEL: Explore Proofs**.  Choose a derivation, jump to
  the goal, or return to the list of goals.
- Run `model sync` for projects with locked dependencies.  Use `model lock` after intentional project
  changes.

## Documentation

See the [editor guide] for the full tutorial, supported refactorings, and limitations.  The Python
source archive includes `docs/editor/README.md` for that release.  The VSIX includes the bundled
client licenses in `THIRD_PARTY.md`.

If you bookmarked a guide at the repository root, find its new location in the
[domain and subsystem guides] index.

[domain and subsystem guides]: https://github.com/Dagitali/model/blob/main/docs/README.md#domain-and-subsystem-guides
[editor guide]: https://github.com/Dagitali/model/blob/main/docs/editor/README.md
[release archive]: https://github.com/Dagitali/model/blob/main/docs/releases/README.md
[GitHub release]: https://github.com/Dagitali/model/releases
