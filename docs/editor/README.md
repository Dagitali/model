<!--
README.md
model/docs/editor

Copyright © 2026 Dagitali LLC.  All rights reserved.

Interactive editing and language service behavior.

Maintainer Notes
- Check examples against the server and editor client.
-->

# Interactive Editing

- [Set Up the Tools](#set-up-the-tools)
- [Use the Workbench](#use-the-workbench)
- [Follow a Proof](#follow-a-proof)
- [Edit and Navigate](#edit-and-navigate)
- [Imports and Refactoring](#imports-and-refactoring)
- [Other LSP Clients and Scope](#other-lsp-clients-and-scope)

## Set Up the Tools

Check the [extension requirements] before installing.  The current extension requires VS Code 1.91
or later in the 1.x series.  Follow the [installation guide] to install the CLI and Python language
server from source or a release wheel.  Run `model --version` to confirm the installation.

Select the [GitHub release] matching your CLI version and download its VSIX.  The [release archive]
lists installation instructions by version.  For a checkout, extract the `MODEL-distributions`
artifact from the same CI revision or [build the distributions] locally.  Both place the VSIX in
`dist/`.  The extension bundles its JavaScript dependencies, so you do not need Node.js to use it.

In VS Code, choose **Extensions → … → Install from VSIX** and select the VSIX file.  The extension
starts `model lsp` when a local .model file opens in a trusted workspace.  If VS Code cannot find
model, set **MODEL › Server Path** in User Settings to the full path of the model executable and
reload the window.  Use `command -v model` in a shell or `Get-Command model` in PowerShell to locate
it.  The setting takes an executable path without arguments.  In a remote workspace install the CLI
on the host running the extension.

## Use the Workbench

Open [geometry.model] in the editor.  Three editor title buttons are also available in the Command
Palette.

1. **MODEL: Construct Proof** lists goals, numbered context rows, and applicable rules.  Choose
   as_rhombus and then Suggest a verified step.  Accept or decline the suggestion, undo a step, or
   select another goal.  Finish both goals to export a new .modelproof file.  The [proof guide]
   covers the signed Horn fragment and source verification.
2. **MODEL: Open Knowledge Graph** opens the [explorer] beside the file.  The graph reflects open
   editor buffers and refreshes after MODEL text edits.  Each refresh resets the explored view.  Try
   [transfer.model] for the analogy view.
3. **MODEL: Start REPL** opens the [interactive shell] in a dedicated terminal.  It loads the saved
   active file.  If there are unsaved edits, choose whether to save first or start empty.  With no
   active MODEL file the shell starts empty.  Changes in the terminal stay in its own process.  Use
   :reload to read subsequent saves.

Proof construction uses current buffers.  Dismissing the picker retains steps until the document
closes, the linked source changes, or the server stops.  The server rejects stale actions.  Save the
same source and dependencies before checking an exported certificate against disk.  The editor never
inserts derived claims into your source.

## Follow a Proof

1. Open [squares.model].  A **PROVED · Explore proof** link appears
   above the theorem when CodeLens is enabled.
2. Click the link.  Choose **Open complete derivation** to inspect solver evidence and the checked
   Horn explanation alongside the source.  Choose **Go to goal** to return to its declaration.  Use
   **MODEL: Explore Proofs** in the Command Palette to choose any goal in the active file.
3. In the proof block, replace the second rule with the first one.  The compiler flags an invalid
   application.  Undo the edit and the proof result returns.
4. Open [campus.model].  Ada's membership follows from a rule.  Bea's tentative membership leaves
   her goal UNKNOWN.  Open [strategies.model] for solver traces with induction hypotheses and
   individual checks.

To compare opposite verdicts, open [negation.model].  Under `proofs`, remove `¬` from
`¬Tile is_a Circle`.  The first goal becomes `DISPROVED` because a rule establishes its opposite.
The second goal remains `PROVED`.  Each link opens the evidence for its own goal.  Undo the edit to
restore both proofs.

Proof links run native proof obligations on demand, independently of formatting.  A displayed result
belongs to the current in-memory analysis.  Use `model prove FILE --certificate` and
`model verify FILE.modelproof --against FILE` for portable Horn verification.  Substitute the actual
generated certificate name in the second command.  Solver-only claims have the native trace.  A
proof preview is an unsaved snapshot.

## Edit and Navigate

| Action | Behavior |
| --- | --- |
| Problems | Current syntax, type, import, consistency, and lint diagnostics. `DISPROVED` and `REFUTED` are errors. Unresolved goals and blocked analogy transfers are warnings. An invalid dependency points back to the import. |
| Quick Fix | Review spelling and qualification suggestions or remove trailing whitespace. Each action targets the open document version. |
| Trigger Suggest | Section names, keywords, local declarations, and qualified dictionary terms matched by label, alias, or inflection. A period after an import alias lists symbols in the imported file. |
| Type a backslash | Complete mathematical symbols such as `\forall`, `\exists`, `\implies`, `\iff`, `\xor`, `\in`, `\subseteq`, `\nat`, `\real`, and `\divides`. |
| Hover | See a declaration, property signature, or keyword description. |
| Go to Definition | Open a declaration, a locked dictionary definition, or an imported file. Ambiguous terms offer multiple destinations. |
| Find All References | Inspect references by source file and import alias. |
| Rename Symbol | Preview coordinated edits to classes, individuals, and properties. The server parses the affected sources with proposed edits before returning a workspace edit. |
| Go to Symbol in Editor | List hierarchical declarations and named claims. |
| Format Document | Normalize key spacing and trailing whitespace without flattening hierarchies, reordering statements, or deleting comments. |

In a new file, use the `ontology` snippet to insert the ontology and version headers.  Use
`stdimport` to choose a bundled ontology, or type `std.` after an import alias and select a
completion.  For a propositional example, open [propositions.model] and replace `xor` with `⊕` using
`\xor`.  The verdict stays the same.

The editor uses the same validation as `model fix FILE --format --safe`.  It offers no formatting
edits if parsing or resolution fails or the resolved program changes.  To preview operator changes
separately, use `model fix FILE --operators --dry-run`.

To enable automatic formatting when you save, merge these language-specific settings into your user
settings.

```json
{
  "[model-lang]": {
    "editor.defaultFormatter": "dagitali.model-language",
    "editor.formatOnSave": true,
    "editor.codeLens": true
  }
}
```

For complete canonical rewriting, use `model format` and a separate output path.  It can discard
comments.  The interactive formatter is intentionally conservative.

When an editor sends two changes for the same document version, MODEL keeps the first.  Closing the
document clears its diagnostics and lets the server recheck any remaining open documents without
that buffer.

```mermaid
sequenceDiagram
    participant E as Editor
    participant S as MODEL language server
    participant B as Open buffers
    E->>S: didOpen version 1
    S->>B: Store text and version
    S-->>E: publishDiagnostics
    E->>S: didChange version 2
    S->>B: Replace text and record version 2
    S-->>E: publishDiagnostics
    E->>S: didChange version 2 again
    Note over S: Ignore the duplicate version
    E->>S: didClose
    S->>B: Remove the closed document
    S-->>E: Clear its diagnostics
```

## Imports and Refactoring

Open the folder containing your .model sources.  Edit [gallery.model] and follow geo.Square to its
local declaration.  Local imports see open, unsaved buffers.  Definitions, references, and rename
edits use the URI the editor supplied for each open file, even when the path contains a symbolic
link.  Standard modules and locked package sources are resolved from disk.

Open the [cell workspace] and append the following block.

```text
facts:
  - Sample is_a Cell
```

The Problems panel flags `Cell` and lists `Biology.Cell` and `Spreadsheet.Cell`.  Request completion
at `Cell` or open **Quick Fix** and choose the intended class.  The replacement qualifies the
reference.  Go to Definition then opens that dictionary's declaration.  Changes to open local
dictionaries update the choices before saving.  Native source still requires the prefix even when
only one import matches.

For a direct standard import, class completion also offers qualified names.  With `si: std.si`, Go
to Definition on `si.Meter` opens the first membership declaration in the bundled `si.model`.
Standard definitions remain read-only.

For an offline dictionary example, run `model sync projects/jerry --frozen --offline` from the
repository root while the local dependencies are available.  Open `projects/jerry/src/main.model`
and use **Go to Definition** (F12) on `Mouse` in `r.Mouse`.  The destination is the declaration in
the locked copy under `.model/packages/`.  Hover shows the canonical ID, publisher, version, and
available source attribution.

In the unsaved buffer, replace `r.Mouse` with `mice` or `ratones` and request completion.  Select
`r.Mouse` to insert the native reference.  After `r.`, completion replaces only the term.  Use
underscores for spaces when searching a multiword label.  If a spelling matches several
dictionaries, F12 lists the matching declarations and the Problems panel links to the candidates for
an ambiguous reference.  Choose the intended alias explicitly.

The server checks locked imports against the installed package contents.  For a missing package, run
`model sync PROJECT --frozen` with the pinned source available.  If installed contents have changed,
investigate the discrepancy and sync from the reviewed lock in a clean workspace.  The editor never
substitutes a publisher working copy for the locked version.

For the project example, run `model sync projects/lesson --frozen --offline` from the source root
before opening `projects/lesson/src/main.model`.  Use `model lock projects/lesson` after intentional
edits to the lesson.  The server does not change locks, fetch packages, or invoke AI adapters.

Rename is limited to hierarchical declarations.  It excludes managed dependencies, standard modules,
and table sources.  Variables, propositions, rule names, aliases, and arbitrary strings are outside
rename support.  Rename checks syntax and binding, not meaning.  Review the preview and rerun proofs,
especially for public names.  Generated concept URIs change with names unless pinned.  Labels and
comments stay untouched.  To preserve a public URI, assign the old URI to the new symbol explicitly.

## Other LSP Clients and Scope

Launch `model lsp` or `model-lsp` with stdin and stdout connected to the editor.  The server uses
Content-Length framing, JSON-RPC 2.0, local file URIs, UTF-16 positions, full-text synchronization,
and push diagnostics.  The custom request `model/proofs` accepts a textDocument identifier and
returns line, status, goal, and detail records.  CodeLens invokes the VS Code client command
`model.explore`.

Use `textDocument/codeAction` to request quick fixes for a range.  Send the original MODEL
diagnostics in `context.diagnostics`.  The server checks their source revisions and returns no
actions for a stale revision.  Each proposed edit targets the open document version and uses
zero-based UTF-16 positions.  For errors in an imported file, open that file to request repairs.

The versioned request `model/graph` returns a standalone graph document.  `model/construct` supports
open, focus, hint, apply, undo, reset, and export actions.  Send textDocument with uri and version.
Subsequent actions require the latest returned revision and numbered choices use one-based indices.
For `focus` and `apply`, pass a number such as `1` or an unambiguous name in the `number` field.  A
missing, null, or boolean choice leaves the current revision available for a retry.  Use the
revision returned by `hint` even when no proof step changed.  Once the proof is complete, `export`
returns the certificate and leaves the revision unchanged.  Reopen the session after a change to the
linked proof sources, including unsaved imports.

The server counts UTF-8 bytes in each message body.  For example, a frame that declares three bytes
but ends after `{}` is truncated and returns a parse error (`-32700`).  A complete `null` body
returns an invalid request error (`-32600`) and the server continues reading requests.

The index targets native hierarchical syntax.  Period-terminated statements, table rows, and
implicit declarations have limited navigation.  References and rename share a limit of 500 distinct
paths, including the target and all open buffers.  The server scans workspace folders containing the
target for additional `.model` files.  It skips symbolic links, hidden directories, and directories
named `node_modules`, `dist`, `build`, or `venv`.  If the scan exceeds the limit, the request fails.
Close unrelated documents or open a smaller workspace and retry.

Analysis runs serially, so large ontologies and slow proof searches can delay feedback.  The server
has no background package installer.  Choose a trusted interpreter and workspace.

[build the distributions]: ../../DEVELOPMENT.md#build-the-distributions
[installation guide]: ../../MANUAL.md#install-model
[extension requirements]: ../../editors/vscode/README.md#requirements
[transfer.model]: ../../examples/analogy/transfer.model
[geometry.model]: ../../examples/construct/geometry.model
[cell workspace]: ../../examples/language/cells/workspace.model
[propositions.model]: ../../examples/logic/propositions.model
[gallery.model]: ../../examples/modules/gallery.model
[negation.model]: ../../examples/negation.model
[squares.model]: ../../examples/proofs/squares.model
[strategies.model]: ../../examples/proofs/strategies.model
[campus.model]: ../../examples/semantics/campus.model
[proof guide]: ../interactive/construction.md
[explorer]: ../interactive/explorer.md
[interactive shell]: ../interactive/repl.md
[release archive]: ../releases/README.md
[GitHub release]: https://github.com/Dagitali/model/releases
