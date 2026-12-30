<!--
construction.md
model/docs/interactive

Copyright © 2026 Dagitali LLC.  All rights reserved.

Interactive proof construction with a geometry example.

Maintainer Notes
- Replay the session when proof commands change.
-->

# Construct a Proof

- [Construct a Geometry Proof](#construct-a-geometry-proof)
- [Resume and Verify](#resume-and-verify)
- [Prompt Reference](#prompt-reference)
- [Python](#python)
- [Scope](#scope)

## Construct a Geometry Proof

Open a terminal in the extracted project. Run `uv sync` once, then start a proof session.

```sh
uv run model construct examples/construct/geometry.model
```

Each arrow applies one named rule from [the geometry example](../../examples/construct/geometry.model).
Either route proves the first goal.  The reverse rule, `recognize_square`, requires **both**
Rectangle and Rhombus for the same object.

```mermaid
flowchart TD
    S["Square"] -->|as_rectangle| R["Rectangle"]
    S -->|as_rhombus| H["Rhombus"]
    R -->|rectangle_parallel| P["Parallelogram"]
    H -->|rhombus_parallel| P
    P -->|four_sides| Q["Quadrilateral"]
```

The first goal asks whether an arbitrary square is a quadrilateral.  You have one assumption, that
?x is a square.  Type these commands at the proof prompt.

```text
context
choices
apply as_rhombus
hint
```

Both a rectangle and a rhombus are valid first conclusions.  After your choice, the hint recommends
rhombus_parallel using the second row.  It leads to a parallelogram and then a quadrilateral.  The
displayed path length includes the suggested step.  Try the alternative by typing undo and then
apply as_rectangle, or continue the rhombus proof.

```text
next
next
goals
focus 2
context
apply recognize_square
export my-geometry.modelproof
quit
```

The second goal starts a fresh context.  The two assumptions are that the same arbitrary object is a
rectangle and a rhombus.  The recognize_square rule needs both.  The exported proof includes both
claims.

## Resume and Verify

Type `save draft.modelsession` at any point to keep your progress.  Both save and export require a
new filename.  Paths are relative to the working directory.  Sessions and exported certificates use
UTF-8 and LF line endings on every platform.

To resume the supplied session, which already contains the first rhombus step, run the following
commands from the project root.

```sh
d=examples/construct
uv run model construct "$d/geometry.model" --resume "$d/geometry.modelsession" \
  --do next --do next --do 'focus 2' --do next --do 'export resumed.modelproof'
uv run model construct "$d/geometry.model" --check resumed.modelproof
uv run model verify resumed.modelproof
```

The session file records the one-based focus, the source manifest digest, and each goal's steps.
Resume reloads the source and imported modules, checks the digest, and reconstructs each step from
available applications.  LF, CRLF, and CR line endings produce the same lock in files and editor
buffers.  Changing a comment or adding a final newline changes the lock.

A draft does not contain the ontology.  If you start with unsaved edits, save the matching source
and imports before resuming from disk.  Export requires all claims to pass the standalone Horn
checker.  Use `--check` with the source and certificate alone, without `--resume` or `--do`.

| Command | What it checks |
| --- | --- |
| `model construct SOURCE --check PROOF` | Independent replay plus the same source manifest, rules, facts, and complete ordered list of claims and assumptions. Alternative valid derivations are accepted. |
| `model verify PROOF` | Replay using the embedded premises. |
| `model verify PROOF --against SOURCE` | Exact match to the regenerated certificate, including the chosen steps. The example's alternative rhombus proof differs from the default rectangle derivation. |

## Prompt Reference

| Input | Action |
| --- | --- |
| `goals`, `focus NAME`, or `focus N` | Inspect open and completed obligations or change the active one. |
| `context` | Show numbered facts, assumptions, and prior conclusions. |
| `choices` | List each rule and distinct new conclusion with supporting row numbers. |
| `apply NAME` or `apply N` | Apply a uniquely identified rule or select the current application number. The list changes after each step. |
| `hint` | Find a completion by forward chaining, replay it, and display only its first step. |
| `next` | Apply one verified hint. |
| `undo`, `reset` | Remove one step or clear the active goal's derivation. |
| `save PATH`, `export PATH` | Write a draft or a completed certificate. |
| `:help [TOPIC]` or `help [TOPIC]` | List commands or explain one command. |
| `quit` | Leave the proof prompt or stop processing batch commands without automatically saving. |

The prompt uses one-based numbers.  Certificate references are zero-based.  If several bindings of
the same rule yield the same conclusion, MODEL shows one witness.  When several conclusions are
possible, select by number.  Try `uv run model construct examples/sets.model` and type choices.

Separate the command from its argument with spaces or tabs.  Paths can contain spaces.  In a shell,
quote each complete `--do` argument.  For example, this batch exits with 1 because the proof remains
open.  The final `next` never runs.

```sh
uv run model construct examples/construct/geometry.model --do 'apply as_rhombus' --do quit --do next
```

`model construct` exits with 0 when complete, 1 when goals remain open, and 2 for a startup,
certificate check, or batch error.  Saving an unfinished draft leaves its goals open.  Interactive
command errors leave the prompt available for corrections.  In the [MODEL shell], `quit` or `:back`
returns to the ontology prompt.  Use `:quit` to exit the shell.

## Python

```python
from modellang_core import ProofSession

session = ProofSession("examples/construct/geometry.model")
session.apply("as_rhombus")
for goal in session.goals():
    number = goal["number"]
    assert isinstance(number, int)
    session.focus(number)
    while suggestion := session.hint():
        choice = suggestion["number"]
        assert isinstance(choice, int)
        session.apply(choice)
assert session.complete
proof = session.certificate()
session.verify(proof)
```

`hint()` leaves the draft unchanged.  It returns `None` for both a finished goal and a goal that the
available rules cannot reach.  Inspect each goal's `done` flag to distinguish the two.  Use
`session.save(path)` to write a draft and `ProofSession.resume(source_path, path)` to reopen it.

## Scope

Construction uses the [portable signed Horn fragment].  Start with explicit structured theorems or
ground proof requests.  MODEL validates source scripts on load.  Construction starts fresh,
including for scripted claims.  The session uses only explicit Horn rules and initial rows.  Each
applied step is replayed before acceptance.  A hint is one verified path, with no guarantee of
minimal length.  Full closure can be expensive on large ontologies.  An unreachable goal stays open.
This does not establish its negation.  For quantified formulas, induction, and specialized solvers,
use model prove.

[portable signed Horn fragment]: ../logic/proofs.md
[MODEL shell]: repl.md#work-with-an-existing-ontology
