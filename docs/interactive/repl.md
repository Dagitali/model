<!--
repl.md
model/docs/interactive

Copyright © 2026 Dagitali LLC.  All rights reserved.

Interactive shell commands and example sessions.

Maintainer Notes
- Replay commands in order to check session state.
-->

# MODEL Interactive Shell

A read–evaluate–print loop (REPL) keeps an ontology in memory between commands.  Use it to try a
rule, check a consequence, and inspect a proof before saving a new .model file.  The terminal
command and VS Code use the same shell.

- [Start and Get Help](#start-and-get-help)
- [A Conversation with MODEL](#a-conversation-with-model)
  - [Controlled English](#controlled-english)
- [Context, Pronouns, and Synonyms](#context-pronouns-and-synonyms)
  - [Resolve Ambiguity Before Committing](#resolve-ambiguity-before-committing)
  - [Choose a Dictionary Term](#choose-a-dictionary-term)
- [Review Missing Premises](#review-missing-premises)
- [Unified Reasoning](#unified-reasoning)
- [Information Theory](#information-theory)
- [Fuzzy Logic](#fuzzy-logic)
- [Knowledge and Belief](#knowledge-and-belief)
- [Causal Inference](#causal-inference)
- [Category Theory](#category-theory)
- [Computer Science](#computer-science)
- [Astronomy](#astronomy)
- [Meteorology](#meteorology)
- [Geology](#geology)
- [Biology](#biology)
- [Chemistry](#chemistry)
- [Measurements and Mechanics](#measurements-and-mechanics)
- [Explicit Negation](#explicit-negation)
- [Revising Assumptions](#revising-assumptions)
- [Native Syntax](#native-syntax)
- [Enter a Block](#enter-a-block)
- [Work with an Existing Ontology](#work-with-an-existing-ontology)
- [Design and Limits](#design-and-limits)

## Start and Get Help

| Terminal command | Result |
| --- | --- |
| `model` | Start an empty REPL. From a source checkout use `uv run model`. |
| `model repl` | Explicit alias for the same shell. |
| `model repl examples/analogy/ecology.model` | Start with a saved ontology. |
| `model --help` or `model -h` | List command groups and startup options. |
| `model repl --help` | Show supported English forms and REPL commands. |
| `model analogy verify --help` | Show help for a nested command. |

Type `:help` at the MODEL prompt.  Use `:help english` for sample sentences or `:help retract` for a
command.  The command colon is optional in a topic, so `:help :retract` works too.  Help preserves
pending choices, proposals, and unfinished source blocks.  Bare `help` remains a shortcut at the
main prompt.  Exit with `:quit`.  Bare `model` also accepts redirected REPL commands without
prompts.  Use `model run FILE` for a .model source file.

To replay a help example, start a fresh session from the repository root and paste the topic's
output at the prompt.  Lines starting with `#` are comments.  Displaying help leaves your work
intact, but running an example's `:load` command replaces the current ontology.

Separate a command from its argument with spaces or tabs.  For example, `:load my example.model`
opens a file whose name contains a space.  The shell preserves indentation inside source blocks.

## A Conversation with MODEL

```text
model> Every square is a rectangle.
Accepted ?x is_a Square ⇒ ?x is_a Rectangle
model> Every rectangle is a quadrilateral.
Accepted ?x is_a Rectangle ⇒ ?x is_a Quadrilateral
model> Tile is a square.
Accepted Tile is_a Square
model> Is Tile a quadrilateral?
PROVED Tile is_a Quadrilateral
model> Why?
Goal — Tile is a quadrilateral
1. Given Tile is a square.
2. Every square is a rectangle.  Substitute Tile for ?x (universal instantiation).  From step 1,
   Tile is a rectangle.
3. Every rectangle is a quadrilateral. Substitute Tile for ?x (universal instantiation). From step 2, Tile is a quadrilateral.
Therefore Tile is a quadrilateral.
```

Try the complete [conversation script] with `uv run model < examples/repl/conversation.repl` in a
POSIX shell.  Its second question asks whether every rectangle is a square.  The rules only justify
the forward direction.  MODEL reports UNKNOWN even though Tile belongs to both classes.

### Controlled English

Write one supported sentence per line.  End statements with a period and questions with a question
mark.  Class words get an initial capital.  Object and property identifiers retain their spelling.
Use single identifiers such as RightTriangle for multiword names.  Singular class names are the
safest choice.  Plural handling includes irregular forms such as mice, geese, and children.

Try the following turns in a fresh session.

```text
All mice are small.
Jerry is a mouse.
Is Jerry small?
Why?
Is every small thing a mouse?
Why?
Tom chases Jerry.
Does Tom chase Jerry?
```

The first explanation ends with “Therefore Jerry is small.” The second shows a countermodel.  A
small individual could fail to be a mouse.  Its label `@1` is local to that explanation.  The
converse remains `UNKNOWN`.  Relational verbs preserve direction.  “Does Jerry chase Tom?” also
remains `UNKNOWN` unless another statement settles it.  Use “Tom does not chase Jerry.” for an
explicit denial in a separate session.  See [advanced English] for the controlled adjective and verb lists.

| Example | Formal meaning |
| --- | --- |
| Every square is a rectangle. | A universal implication. Each and simple plural All statements also work. |
| Tile is a square. | A membership fact. |
| Every rectangle has 4 sides. | A rule deriving the property sides with value 4. |
| Ada has mentor Eve. | A directed property assertion. |
| Is every square a rectangle? | Check a universal implication using an arbitrary object. |
| Is Tile a rectangle? | Check a membership claim. |
| Does Tile have 4 sides? | Check a specific property value. |
| How many sides does Tile have? | List entailed values of sides. This reads a stored or inferred property value. |
| Which objects are rectangles? | List matching individuals. |
| Why? or :why | Show the explanation for the most recent yes/no answer. |

Horn answers use the independent certificate checker before presenting a derivation.  For
first-order reasoning, MODEL identifies solver evidence separately.  DISPROVED indicates evidence
for the negation.  UNKNOWN leaves both directions open.  INCONCLUSIVE indicates an unresolved solver
check.  A new question, edit, load, or undo clears the previous explanation.  Use `:show` to inspect
the native source.  Temporary questions never become facts or proof obligations.

## Context, Pronouns, and Synonyms

MODEL tracks the subject of the last successful English turn.  A generic class and an individual
have different meanings.  Try these lines in a fresh shell.

```text
A square is a rectangle.
It has four equal sides.
Is it also a rhombus?
Why?
:rule recognize: ?x is_a Rectangle ∧ ?x has_a equal_side_count 4 ⇒ ?x is_a Rhombus
Is every square a rhombus?
Why?
```

The first two statements create universal rules about Square.  The first question returns UNKNOWN.
The explicit recognition rule supplies the missing implication, so the second question returns
PROVED.  The shell recognizes number words zero through twelve in property values.  The phrase equal
sides maps to the property equal_side_count.  The shorter property sides remains distinct.

For an individual, `Tile is a square.` followed by `It has four sides.` asserts a property of Tile
alone.  The subject pronouns it, he, she, and they use the active subject.  They carry no gender
inference.  A subjectless pronoun prompts you to state a subject explicitly.  Check the active
subject with `:context`.

### Resolve Ambiguity Before Committing

Continue the preceding square example or run [context.repl].

```text
:alias diamond = Rhombus
Tile and Block are squares.
Is it a diamond?
:choose 2
Why?
```

The prompt lists Block first and Tile second.  Choose by the displayed number or type `:cancel` to
discard the turn.  An assertion containing an ambiguous reference makes no change until you choose.
MODEL also asks for clarification when a relationship introduces two individuals or one label has
multiple meanings.  A script that ends with an outstanding choice returns status 2.

Use `:alias PHRASE = ClassName` for session-local class synonyms.  Aliases resolve to canonical
identifiers before checking and add no logical premise.  The saved source contains the resolved
facts and rules.  To keep names across sessions, use the English vocabulary section of a typed
ontology.  Try `model repl examples/language/campus.model`, then `Joseph is a pupil.`, and
`Is he a student?`.  The ontology maps Joseph to Jose and both pupil and student to Learner.

Native edits clear the subject.  Starting over, loading, reloading, or replacing a source also
clears session aliases.  Undo restores the preceding source, subject, and aliases.  Questions never
become assumptions.  The controlled grammar does not infer arbitrary omitted premises or interpret
free-form prose.  For additional language forms see `model understand --help` and
`model document --help`.

### Choose a Dictionary Term

Search the standard library from any session.  The following lookups leave the current ontology and
undo history unchanged.

```text
:dictionary square
:define StdGeometry.Square
:define StdAlgebra.square
```

The two definitions show the original class and function declarations with their file locations.  If
`:define square` reports ambiguity, repeat the command with one of the listed names.  Use `:choose`
only when the shell prompts you to select a numbered option.

Use `:term` to resolve a local name or label, a labeled term from a directly imported dictionary, or
a term from a direct standard import.  Run `model repl examples/standard.model` and try
`:term geo.Square`, `:term alg.square`, and `:define alg.square`.  The first two commands show the
kind and usable reference.  The third follows the standard import alias to the function source.

Run `model repl examples/language/cells/workspace.model` from the repository root.  The
[cell workspace] imports two dictionaries with the same class name.  Try these turns.

```text
:term Cell
:choose 2
Sample is a Cell.
:choose 1
Is it a Biology.Cell?
Is it a Spreadsheet.Cell?
```

The first lookup offers `Biology.Cell` and `Spreadsheet.Cell` in that order.  Choosing the
spreadsheet class displays the term without adding a fact.  The assertion asks again.  Choosing the
biology class records `Sample is_a Biology.Cell`.  The two questions return `PROVED` and `UNKNOWN`,
respectively.  Use `:cancel` to abandon a choice or `:undo` to reverse a completed edit.

Use `:term living cell` or `:term grid cell` for a unique English alias.  Import prefixes preserve
case.  If an import uses a short alias, the shell also accepts the dictionary namespace unless an
import alias already uses it.  Saved assertions use the import alias.  Native commands such as
`:ask Sample is_a Biology.Cell` follow the file's explicit qualification rules.  Run
`:help dictionaries` for a replayable example.

## Review Missing Premises

For a standalone Horn question in English or `:ask` that returns UNKNOWN, use `:learn` to request
possible premises.  Test your own with `:propose ?x is_a Rectangle ⇒ ?x is_a Polygon`.  Review the
proposed fact or rule before typing `:approve N`.  Use `:reject` to discard all suggestions or
`:assumptions` to inspect approved entries.  See [Interactive learning] for limits, examples, and
how proof dependencies are displayed.

## Unified Reasoning

Use `:help infer` for examples.  Requests use the current source and its imports without changing
them.  Run the [sample session][reasoning session] from the repository root with its starting file.

```sh
model repl examples/reasoning.model < examples/repl/reasoning.repl
```

At the prompt, load the same file before asking questions.

```text
:load examples/reasoning.model
:infer prove Sunny --world Clear
:infer evaluate entropy(Sunny) --engine information
:infer prove entropy(Sunny) = 2 * probability(Sunny)
:infer evaluate degree(Warm, 24) --json
```

Use `:ask` for a ground atom and `:infer prove` for a Boolean formula.  Enter the formula without
shell quotes.  In `:help propositions`, the first two requests return PROVED for `Q` and DISPROVED
for `P xor Q` because both propositions follow.  The second file gives only `Q` and `P → Q`, so
`P` can be true or false.  The final request returns UNKNOWN.

Each `:infer` request prints its own evidence and clears the previous explanation and pending
learning proposals, even if the request fails.  To revisit a question with `:why` or `:learn`, ask
it again in English or with `:ask`.  Help commands such as `:infer prove --help` preserve the
current question.

See [Unified reasoning] for result fields, status, and engine selection.

## Information Theory

Use `:help information` for syntax.  Run the [sample session] from the repository root.

```sh
model repl examples/probability/information.model < examples/repl/information.repl
```

To try individual commands at the prompt, load the ontology first.

```text
:load examples/probability/information.model
:information entropy X
:information conditional-entropy X given Y
:information information-gain X from Y
```

Here observing Y reduces the expected uncertainty about X from one bit to half a bit.  For weighted
worlds, [group Boolean events] with parentheses to distinguish a conjunction inside an event from
the `and` between two events.

## Fuzzy Logic

Use `:help fuzzy` for syntax.  Run the [sample session][fuzzy session] from the repository root.

```sh
model repl examples/math/fuzzy.model < examples/repl/fuzzy.repl
```

To try individual commands at the prompt, load the ontology first.

```text
:load examples/math/fuzzy.model
:fuzzy report
:fuzzy degree Warm and Hot at 24
:fuzzy cut Warm at 1/2
```

The [inclusive cut] returns the interval from 15 through 25.

## Knowledge and Belief

Use `:load examples/modal/agents.model` followed by `:modal agents`.  Compare
`:modal ask Actual Bob knows Raining` and `:modal ask Actual Bob believes not Raining`.  For nested
claims see `:help modal` and the [knowledge and belief guide].

## Causal Inference

Use `:load examples/probability/causal.model` and `:help causal`.  Compare
`:causal query Shop Sale given Promotion` with `:causal query Shop Sale given do(Promotion)`.  Use
`:causal effect Shop Promotion on Sale` to inspect the adjusted difference.  See
[Causal inference].

## Category Theory

Enter `:load examples/math/category.model`, then `:category compose f then g`, and
`:category table Toggle`.  Ask `:ask Chain is_a cat.VerifiedCategory` to inspect the proof.  See
`:help category` and [Category theory].

## Computer Science

Load `:load examples/sciences/computer_science.model`, then try `:computer-science trace Missing`
and `:ask Missing is_a cs.VerifiedRun`.  See `:help computer-science` and the [search guide] for
trace checks and bounds.

## Astronomy

Use `:load examples/sciences/astronomy.model`, then `:astronomy orbit Moon`, and
`:ask Moon astro.in_system_of Sun`.  The commands `:astronomy convert 1 au to km` and
`:astronomy light-time 1 au` also work before loading a file.  See `:help astronomy` and the
[astronomy guide].

## Meteorology

Use `:load examples/sciences/meteorology.model` and `:meteorology report`.  Try
`:meteorology compare Local with Reference`, `:ask Local met.provided_by Sensor`, and
`:help meteorology`.  The [guide] explains when MODEL can compare two readings.

## Geology

Load `:load examples/sciences/geology.model`.  Compare `:geology compare 155 ± 3 Ma with 151 ± 2 Ma`
with `:geology compare Base with Cap`.  The second command uses the recorded orientation.  Check
`:ask Base geo.older_than Cap` for its evidence.  See `:help geology` and the
[geology guide].

## Biology

Load the cat example with `:load examples/sciences/biology.model`.  Try `:biology lineage Luna`,
`:biology parts Luna`, and `:biology containers MuscleCell`.  Ask `Is Luna in Felidae?` or
`Does Luna have MuscleCell as a part?` and type `Why?` for the derivation.  See `:help biology` and
the [biology guide].

## Chemistry

Use `:chemistry count Ca(OH)2` to inspect atom counts and `:chemistry convert 36.03 g of H2O to mol`
to calculate a molar amount.  Enter `:chemistry balance Fe + O2 -> Fe2O3` for integer coefficients.
These commands leave the current source unchanged.  Type `:help chemistry` or see the
[chemistry guide].

## Measurements and Mechanics

Use `:si convert 1 km to m`, `:si add 25 cm to 1 m`, or `:si subtract 25 cm from 1 m`.  The
receiving quantity sets the result unit.  Use `:physics check F = m*a` to check scalar and vector
types as well as dimensions.  See `:help si`, `:help physics`, the [SI guide], and
[mechanics guide].

## Explicit Negation

Enter `No square is a circle.` and `Tile is a square.` Then ask `Is Tile a circle?` and use `Why?`
to inspect the evidence for DISPROVED.  Try `:ask not Tile is_a Circle` and
`:select ?x where ¬?x is_a Circle`.  Only objects with negative evidence match.  Denying a
particular property value leaves other values open.  See `:help negation`.

## Revising Assumptions

After approving a proposal, run these commands in order.

```text
:assumptions
:impact 1
:retract 1
:changes
:beliefs
:undo
```

The approval number selects a proposal.  Use the persistent number printed by `:assumptions` for
preview and retraction.  Only marked single-line facts and rules can be retracted this way.  MODEL
reserves removed numbers in source comments.  Save the revised source with `:save revised.model` to
keep it.

The [revision example] gives two squares a shared route to being rhombi.  Tile also qualifies
through a separate rule.  Removing the shared rule leaves Tile provable and removes support for
Block and its downstream classification as a kite.  UNKNOWN means the remaining premises do not
establish the claim.

MODEL recomputes ground consequences and rechecks proof goals and previous yes/no questions.
`:impact` previews the result without editing.  `:changes` repeats the most recent committed
difference.  `:beliefs` lists current facts, derivations, and claims.  Watched questions live in the
session and reset on `:new` or `:load`.

A rejected contradiction leaves the active ontology intact.  Use `:conflicts` to review the
diagnostic and any single assumption that can be removed to allow the edit.  Check the proposed
removal with `:impact N`, then retract and retry the edit if appropriate.  MODEL uses declared
constraints such as disjoint classes.  Different class names alone do not establish a contradiction.


## Native Syntax

Run `uv run model repl` from the extracted project or `model repl` after installing the CLI.  At the
`model>` prompt, enter one line at a time.

```text
Tile is_a Square
:rule square_rectangle: ?x is_a Square ⇒ ?x is_a Rectangle
:ask Tile is_a Rectangle
:select ?shape where ?shape is_a Rectangle
```

The first answer is PROVED, with the initial fact and rule application.  The query returns Tile.
Type `:show` to see the generated native ontology.  The question and query leave it unchanged.  Try
`:undo` and repeat the question.  The answer becomes UNKNOWN because the rule has been removed.

To try the complete example with two rules and a guided proof, start a fresh process in a POSIX
shell.

```sh
uv run model repl < examples/repl/geometry.repl
```

## Enter a Block

Use `:begin` to add complete native sections.  Preserve the two-space indentation.  The prompt
changes to `... ` until `:end` or `:cancel`.  In a fresh session, enter the following.

```text
:begin
is_a:
  Square: Rectangle
  Rectangle: Quadrilateral
instances:
  Tile: Square
proofs:
  - Tile is_a Quadrilateral
:end
:prove
:graph shapes.html
:save shapes.model
```

The shell validates the complete candidate before accepting any part of an edit.  For example, an
invalid second fact leaves the first fact in the same block uncommitted.  Undo restores the
preceding accepted source and its file location.  To enter a complete ontology with its own header
and version, use `:replace` through `:end`.

A block is one edit.  Until validation succeeds, the session keeps its previous source.  Canceling a
draft and undoing an accepted edit reach the same source by different paths.

```mermaid
stateDiagram-v2
    state "Previous source" as Previous
    state "Draft block" as Draft
    state "Validate whole block" as Check
    state "Updated source" as Accepted
    [*] --> Previous
    Previous --> Draft: begin
    Draft --> Draft: add a line
    Draft --> Previous: cancel
    Draft --> Check: end block
    Check --> Previous: rejected
    Check --> Accepted: accepted
    Accepted --> Previous: undo
```

## Work with an Existing Ontology

Start `model repl examples/construct/geometry.model`.  Type `:proof` to switch to the guided
`proof>` prompt.  Use `choices`, `apply as_rhombus`, `hint`, `next`, and `goals`.  Inside proof
mode, `:help` lists proof commands and `:help apply` explains a single action.  Use
`save draft.modelsession` before leaving to keep the draft.  Type `:back` or `quit` to discard the
in-memory proof session and return to the unchanged ontology.  The command `:quit` exits the entire
shell.  See [proof construction] for resume and replay.

| Input at model> | Effect |
| --- | --- |
| Ground atom, or :fact ATOM | Append an assertion to facts. |
| :rule NAME: BODY ⇒ HEAD | Append a named rule. Use ∧ for multiple premises. |
| :ask ATOM | Check a temporary ground claim. UNKNOWN means the premises do not settle the question. |
| :why, Why? | Show the explanation for the preceding yes/no answer. |
| :infer OPERATION | Prove, evaluate, or select using the current ontology. Read the evidence in the result. |
| :select ?x, ?y where BODY | Run one temporary native query. |
| :begin, :replace, :end, :cancel | Extend sections, start a replacement, commit a block, or discard it. |
| :check, :run, :prove | Validate the ontology, execute its commands, or check its proof obligations. |
| :show, :undo | Print the current source or restore the previous accepted version. |
| :new, :load FILE, :reload | Start a scratch ontology, load a file, or reread the last loaded path. |
| :save FILE.model, :graph FILE.html | Write a new source copy or a standalone graph. Existing files are protected. |
| :proof | Start a fresh signed Horn proof session. |
| :help [TOPIC], :quit | List commands or leave without automatic saving. |

## Design and Limits

- In a scratch session you can introduce predicates without declaring them first.
  Loaded files keep their headers, checks, and import rules.  Incremental editing targets
  hierarchical native sections.  Use a full replacement for table syntax, headers, and
  structural changes.  Shortcuts must be valid for the loaded file.
- The source text is authoritative.  Edits are parsed, linked, and checked before commit.  Temporary
  requests compile against the current source and execute only the requested command.  Saving writes
  a checked copy and leaves the original import base unchanged.  Keep copies alongside their
  dependencies.
- Session history lives in memory.  Ctrl+C cancels a block.  End of input exits.  A redirected
  command stream returns 2 for rejected edits, unknown commands, or an unfinished block or
  unresolved clarification at end of input.  An UNKNOWN answer is a valid result.
- `:infer` reports request errors on standard error and continues the session.  Its diagnostic or
  proof verdict alone does not change the session exit code.  Use `model infer` directly when a
  script needs the request's exit code.
- A .repl file is a stream of shell commands, including potential file operations.  Review scripts
  before running them.  A .model file stores an ontology.  To embed a session in Python, create
  `modellang_core.Repl()` and pass one line per `feed(line)` call.  Output goes to stdout, invalid
  edits raise exceptions, and `:quit` returns False.

[cell workspace]: ../../examples/language/cells/workspace.model
[context.repl]: ../../examples/repl/context.repl
[conversation script]: ../../examples/repl/conversation.repl
[fuzzy session]: ../../examples/repl/fuzzy.repl
[sample session]: ../../examples/repl/information.repl
[reasoning session]: ../../examples/repl/reasoning.repl
[revision example]: ../../examples/repl/revision.repl
[Interactive learning]: ../discovery/learning.md
[knowledge and belief guide]: ../logic/agents.md
[inclusive cut]: ../logic/fuzzy.md
[Category theory]: ../math/category.md
[Causal inference]: ../math/causal.md
[group Boolean events]: ../math/information.md#group-boolean-events
[advanced English]: ../natural-language/advanced.md
[Unified reasoning]: ../reasoning/README.md
[astronomy guide]: ../science/astronomy.md
[biology guide]: ../science/biology.md
[chemistry guide]: ../science/chemistry.md
[geology guide]: ../science/geology.md
[guide]: ../science/meteorology.md
[mechanics guide]: ../science/physics.md
[SI guide]: ../science/si.md
[search guide]: ../tech/computer-science.md
[proof construction]: construction.md
