<!--
MANUAL.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

User guidance for writing, running, and inspecting ontologies.

Maintainer Notes
- Verify command examples against the CLI and linked sample files.
-->

# MODEL User Manual

MODEL records premises and asks what follows from them.  Begin with a small file whose results you
can predict.  A successful proof establishes a conclusion relative to the recorded premises.

- [Install MODEL](#install-model)
- [Build a Small Ontology](#build-a-small-ontology)
- [Explore Without Editing](#explore-without-editing)
- [Inspect Reasoning Offline](#inspect-reasoning-offline)
- [Review Diagnostic Repairs](#review-diagnostic-repairs)
- [Translate Controlled English](#translate-controlled-english)
- [Choose a Reference](#choose-a-reference)

## Install MODEL

Use Python 3.13 or later.  The first installation needs access to the dependencies or a populated
package cache.  Choose one installation method.

| Source | Command |
| --- | --- |
| Stable release on PyPI, once published | `python -m pip install modellang-core` in a virtual environment |
| Isolated CLI from PyPI, once published | `uv tool install modellang-core` |
| Local checkout or extracted source archive | `python -m pip install .` from the project root in a virtual environment |
| Downloaded wheel | Use the wheel command in the matching [release note][release archive]. |

For an isolated CLI from a checkout or extracted source ZIP, run these commands at its root.

```sh
uv tool install .
model --version
model self-test
```

With any method, check that `model --version` reports the expected version and `model self-test`
prints `PASS`.  For Python SDK examples, install the package in the environment that runs your
Python code.  A tool installed with `uv tool install` has its own isolated environment.

To install from source with pip, create a fresh environment.  On macOS or Linux, run these
commands from the project root.

```sh
python3 -m venv .model-env
. .model-env/bin/activate
python -m pip install .
model self-test --json
```

On Windows use `py -m venv .model-env` and run `.model-env\Scripts\python.exe -m pip install .`.
Use `.model-env\Scripts\model.exe` for the commands below.  The self-test checks dependency loading,
standard library reasoning, SI dimensions, and symbolic probability.  If the shell finds an earlier
executable, check `command -v model` or `Get-Command model` and the active environment.

## Build a Small Ontology

Save this UTF-8 text as `tiles.model`.  Use two spaces per indentation level.  The file declares an
individual tile, a rule about squares, and a rule about rectangles.  The question about the tile
follows from both rules.

```model
ontology: Tiles
version: 1
declarations: implicit
facts:
  - Tile is_a Square
rules:
  inclusion:
    given: ?x is_a Square
    infer: ?x is_a Rectangle
  sides:
    given: ?x is_a Rectangle
    infer: ?x has_a sides 4
proofs:
  - Tile has_a sides 4
queries:
  rectangles:
    select: ?x
    where: ?x is_a Rectangle
```

```sh
model check tiles.model
model prove tiles.model
model run tiles.model
model infer prove tiles.model 'Tile is_a Rectangle'
model infer select tiles.model '?x where ?x is_a Rectangle' --json
```

`check` validates the definitions and consistency.  `prove` checks the saved obligations.  `run`
also evaluates the query.  The projected result has one row containing `Tile`.  In `infer`, quote an
expression as one argument in the shell so wildcard and operator characters remain intact.

## Explore Without Editing

Run `model` without arguments.  Enter these commands directly at the prompt.

```text
:help
:load tiles.model
:ask Tile is_a Rectangle
:why
:ask Tile is_a Circle
:select ?x where ?x is_a Rectangle
:help infer
:quit
```

The question about a circle returns UNKNOWN.  To record an explicit negative, add
`- ¬Tile is_a Circle` under `facts` with the same indentation as the first fact.  Reload the file.
The positive claim now returns DISPROVED.  Adding the positive claim as a fact too would introduce a
contradiction.

## Inspect Reasoning Offline

MODEL puts the idea of a **self-describing language** into practice with built-in executable guides.
Run `model guide logic` to see how implication works, then `model guide logic --run` to check both
examples.  The guides work without a network connection or a source checkout.

Run the commands that use `examples/` from the repository root.

```sh
model guide --json
model guide trace
model guide logic
model guide implication --json
model guide --run
model guide logic --run --json
model signature implies --json
model operators implication
model capabilities --json
model grammar --header 1
model map examples/standard.model
model show examples/standard.model geo.Square
model find examples/language/mice.model mice
model references examples/standard.model geo.Square
model type 'm*m'
model dependencies examples/geometry.model goal_1
model schema
model describe examples/logic/affirming-the-consequent.model
model check examples/logic/affirming-the-consequent.model --json
model explain examples/logic/affirming-the-consequent.model --json
model counterexample examples/logic/affirming-the-consequent.model
model trace examples/logic/modus-tollens.model --max-rows 2
model lint examples/geometry.model --toon
```

Use `model guide TOPIC` for logic, mathematics, ontology, contracts, proofs, inference, or
diagnostics.  Each topic includes a passing and a failing input for `model check - --json`.  Pipe
just the source into the command.  The guide also publishes both inputs and their expected statuses
and exit codes under `examples` in JSON.  Checking validates the input without proving it.

Run all fourteen examples with `model guide --run`, or select one language topic.  Each negative
example passes when the checker rejects it as expected.  A mismatch exits with 1.  An unsupported
topic or command-only topic with `--run` exits with 2.  JSON reports include the expected and actual
results, the match flag, and any diagnostic.  Use `model guide implication` as a shortcut for the
logic topic.  The contracts topic covers current predicate signatures.

Implication (`⇒`) takes two Booleans and returns a Boolean.  The logic engine accepts `implies`,
`→`, `->`, and `=>`.  Use `model capabilities` to list routing choices and the default truth-table
row limit.  No network access is required.

Without a file, `map`, `show`, and `find` use the bundled standard library.  With a file, inspect
the entry module and its direct imports.  Qualify ambiguous names with an import alias or namespace.
Use `signature FILE NAME` for predicates and finite functions and `type FILE EXPR` for formulas or
evaluable math expressions.  Without a file, these commands inspect Boolean operators and SI units
respectively.  The dependencies command reports certificate inputs and indexed steps for supported
proof requests.  Each claim lists the premises and rules used under `support`.  An optional claim
name selects one derivation within the shared premise and rule inventory.

`model grammar` exports the reference EBNF for a supported source header.  `model schema` is a
separate JSON Schema export.  The schema describes the shared fields of the checked JSON
representation.  Domain extensions are permitted.  Source syntax remains governed by the language
specification.  A successful check validates premises without proving the conclusion.  For example,
Q and P → Q are both true when P is false and Q is true.  The counterexample report marks the
converse `INVALID` and gives that assignment under fully qualified names.  A `VALID` result counts
assignments satisfying the premises.  Trace also includes the explanation steps.

The default limit is 1,024 assignments per propositional conclusion.  The last trace above needs
four assignments and reports `INCONCLUSIVE` at two.  Read each result even when the process exits
with zero.  Both `trace` and `counterexample` omit `results` when the limit is exceeded.  At that
limit, `explain --json` returns `ERROR` and exits with 2.

Unsupported input and source errors exit with 2.  The JSON error object for `check`, `describe`,
`explain`, `trace`, `counterexample`, and `verify` includes `status` and `diagnostics`.  Usage
errors go to standard error.  Lint returns an array with `--json` or tables with `--toon`.
Diagnostics may include source text.

For signed Horn proofs, trace emits a certificate on standard output.  Replay it against the
original file to check both the steps and their connection to the source.

```sh
model trace examples/geometry.model | model verify - --against examples/geometry.model --json
```

## Review Diagnostic Repairs

Save this example as `mouse.model` in a temporary directory.

```model
ontology: Demo
version: 1
classes:
  - Mouse
instances:
  Jerry: Mouse
```

Change only the last line to `  Jerry: Moue`, keeping the two leading spaces.  Then run these
commands in the same directory.

```sh
model diagnose mouse.model --json
model explain-error E102
model fix mouse.model --dry-run
```

`diagnose` checks the program and its premises.  It exits with 0 for a clean source, 1 for warnings,
or 2 for an error.  In the JSON result, the error on line 6 has `code` set to `E001` and
`reason_code` set to `E102`.  Pass the latter to `model explain-error`.  The preview suggests
replacing `Moue` with `Mouse`.  In a POSIX shell, set `REV` to the revision from the reviewed
preview, then run the following command.

```sh
model fix mouse.model --choice Mouse --revision "$REV"
```

A bare `model fix FILE` previews changes.  A successful preview can still contain an error with no
proposed edit.  With `--json`, inspect `diagnostics` and `diff` before deciding what to apply.  The
`applied` flag tells you whether the command wrote a change.

If two imports aliased as `bio` and `sheet` both declare `Cell`, preview the alternatives with
`--choice bio.Cell --dry-run` and `--choice sheet.Cell --dry-run`.  Use the exact alias from the
candidate and review its definition.  Changing the entry file invalidates the preview.  Its revision
covers only that file, so review imported changes separately.

`model fix FILE --safe --dry-run` previews trailing space and tab removal.  Omit `--dry-run` to
apply it.  Supply `--revision` to require the previewed bytes.  Safe mode reparses and compares the
resolved program before writing.  It never chooses a spelling, removes an import, or adds a premise
to make a proof succeed.  Explicit choices must also pass validation.  Standard input (`-`) supports
inspection and previews only.  Use `--json` for structured results.

To see how MODEL would render Boolean operators as symbols, run this preview from the repository
root.  Look for `P and Q` becoming `P ∧ Q` in the diff.

```sh
model fix examples/logic/propositions.model --format --operators --dry-run
```

Use `--format` for declaration spacing and `--operators` for Boolean connectives in named,
single-line axioms, lemmas, and theorems.  Each option is independent.  Replace `--dry-run` with
`--safe` to write the changes after comparing the resolved programs.  Comments and line endings are
preserved.  Review spelling changes separately with `--choice`.  Changes to the content of a
premise, assumption, or theorem always require human review.

CLI source diagnostics keep their original `code`, line, and column.  Use `reason_code` for a more
specific explanation.  The half-open `range` counts lines and Unicode code points from 1.  Each
candidate has `original` and `replacement` text for that range.  The `revision` is the SHA-256
digest of the UTF-8 source.  `review_policy` is `safe`, `review`, or `choice`.  A finding can have
no proposed edit.  The SDK v1 error contract is unchanged.

| Reason | Meaning |
| --- | --- |
| `E001` | Other source or validation error |
| `E101` | Unknown section |
| `E102` | Missing declaration or unexpected declaration kind |
| `E103` | Reference needs qualification |
| `E104` | Incorrect argument count |
| `W001`–`W004` | Trailing whitespace, unused alias, self-inclusion, or repeated fact, respectively |

## Translate Controlled English

From a checkout or extracted source archive, run
`model translate examples/language/shapes.en.txt --lang en --to es`.  Inspect the vocabulary and the
statements before treating a translation as knowledge.  See [controlled language] and
[document review] for disambiguation and citations.

## Choose a Reference

| Task | Reference |
| --- | --- |
| Search bundled terms without importing them | [Standard dictionary lookup] |
| Trace proofs and compare ontology versions | [Graph explorer] |
| Import CSV, JSON, SQL, or SPARQL results with row citations | [Structured results] |
| Exchange RDF graphs and check for lost information | [Vocabulary mappings] |
| Write rules, compact tables, or typed modules | [Native grammar] and [modules] |
| Read or write statements that end with a period | [Period-terminated statements] |
| Understand syntax, scope, precedence, and results | [Language reference] and [EBNF] |
| Explain a deduction or find a counterexample | [Propositional logic] |
| Check a quantified claim or inspect a countermodel | [First-order claims] |
| Query what an agent knows or believes | [Knowledge and belief] |
| Translate necessity, possibility, and conditional statements | [Modal English] |
| Calculate conditional probabilities across weighted worlds | [Probability] |
| Compare numeric, modal, and logical claims | [Unified reasoning] |
| Check containment, adjacency, or intersection | [Spatial rules] |
| Explore measurements or a scientific ontology | [SI] and [science examples] |
| Inspect proofs or exchange with Lean | [Proofs] and [Lean] |
| Automate queries or use VS Code | [SDK] and [editor] |
| Move an existing project | [Compatibility and migration] |

To render an ontology in Spanish, run `model decode FILE --lang es`.  The decoder reads vocabulary
from the ontology.  Use `--vocab` when encoding text with a separate vocabulary file.

For help use `model --help`, `model prove --help`, or `:help` inside the REPL.  When a command
fails, inspect the reported source line first.  Check indentation, header version, spelling,
variable bindings, and import paths.  Use a file for imports so the resolver has a base directory.

[Compatibility and migration]: COMPATIBILITY.md
[SDK]: SDK.md
[document review]: docs/documents/README.md
[editor]: docs/editor/README.md
[Graph explorer]: docs/interactive/explorer.md
[Structured results]: docs/interop/README.md#structured-results
[Vocabulary mappings]: docs/interop/README.md#vocabulary-mappings-and-losses
[Lean]: docs/interop/lean.md
[Native grammar]: docs/language/README.md
[Period-terminated statements]: docs/language/legacy.md
[modules]: docs/language/modules.md
[Propositional logic]: docs/logic/README.md#explaining-arguments
[First-order claims]: docs/logic/README.md#fixed-arity-predicates
[Knowledge and belief]: docs/logic/agents.md
[Modal English]: docs/logic/modal.md#controlled-english
[Proofs]: docs/logic/proofs.md
[Spatial rules]: docs/logic/temporal.md#spatial-rules
[Probability]: docs/math/probability.md#which-worlds-count
[controlled language]: docs/natural-language/README.md
[Standard dictionary lookup]: docs/natural-language/README.md#search-the-standard-library
[Unified reasoning]: docs/reasoning/README.md
[release archive]: docs/releases/README.md
[science examples]: docs/science/README.md
[SI]: docs/science/si.md
[Language reference]: spec/SPEC.md
[EBNF]: spec/model.ebnf
