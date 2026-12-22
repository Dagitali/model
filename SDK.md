<!--
SDK.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

SDK v1 operations and examples for supported clients.

Maintainer Notes
- Keep Python, Node.js, and JSON Lines examples consistent.
-->

# MODEL SDK v1

See the [typed Python API] for result fields and client examples.

Use Python in process or call the same engine from Node.js and other languages over standard input
and output.  The SDK version is 1.  The package version is 1.0.0-rc.1.  Existing MODEL files retain
their own dialect headers.

- [Install from the Extracted Project](#install-from-the-extracted-project)
- [Ask the Same Question in Two Languages](#ask-the-same-question-in-two-languages)
- [Unified Reasoning](#unified-reasoning)
- [Interface Guarantees](#interface-guarantees)
- [Local Protocol](#local-protocol)
- [Check Interoperability](#check-interoperability)

## Install from the Extracted Project

From the MODEL directory, use a virtual environment with Python 3.10 or newer.  Install the Python
wheel and, for JavaScript, install the Node.js client using Node.js 18 or newer.

```sh
python -m pip install dist/modellang_core-1.0.0rc1-py3-none-any.whl
model --version
npm install ./sdk/node
```

The Node.js package is also bundled as `dist/dagitali-model-1.0.0-rc.1.tgz`.  It launches the local
`model` executable.  Keep the Python environment active, or specify the executable path in the
client constructor.

## Ask the Same Question in Two Languages

The [example file] says that Tile is a square and includes a rule excluding circles.  Both calls
return `DISPROVED` for the proposed circle and a human-readable explanation.

```python
from modellang_core import v1

path = "examples/negation.model"
print(v1.check(file=path))
answer = v1.ask("Tile is_a Circle", file=path)
print(answer["status"], answer["explanation"])
print(v1.select("?x where ¬?x is_a Circle", file=path)["rows"])
```

```js
import { Client } from "@dagitali/model/v1";

const model = new Client();
const input = {file: "examples/negation.model"};
console.log(model.check(input));
const answer = model.ask("Tile is_a Circle", input);
console.log(answer.status, answer.explanation);
console.log(model.select("?x where ¬?x is_a Circle", input).rows);
```

For an in-memory model, use `v1.check(source=text)` or `model.check({source: text})`.  Exactly one
input is required.  Use `file` for imports so that the engine can resolve dependencies relative to
the entry file.  File paths are resolved from the process working directory.  Data files use UTF-8.

## Unified Reasoning

`v1.infer("prove", "Sunny", file="examples/reasoning.model", world="Clear")` and
`model.infer("prove", "Sunny", {file: "examples/reasoning.model", world: "Clear"})` return the same
structured result.  See [Unified reasoning] for the operation contract.

## Interface Guarantees

| Operation | Additional parameter | Successful result |
| --- | --- | --- |
| `infer` | `operation` and `expression`, optional `engine` and `world` | `ontology`, `operation`, `expression`, `engines`, `method`, `status`, `evidence` and operation-specific fields |
| `check` | None | `ontology`, `valid: true`, counts of compiled `facts` and `rules` |
| `ask` | `goal`, one ground atom | `ontology`, `status`, `explanation` |
| `select` | `query`, projected variables followed by `where` and a condition | `ontology`, `columns`, `rows` |

Checking validates the declarations and premise consistency.  Use `model prove FILE` to discharge
the proof obligations written in the file.  Questions and queries follow REPL syntax.  Supply a
single line without comments.  The temporary command affects only its request.

Use `PROVED` for an entailed goal, `DISPROVED` for an entailed opposite, `UNKNOWN` when neither
follows, and `INCONCLUSIVE` when the solver cannot decide.  These are successful answers.  Query
rows contain string tokens in projection order, with duplicates removed and rows sorted
lexicographically.  Qualified names retain their namespace.

Python callers can also import `parse`, `close`, `verify`, `serialize` and `dump_ir` from
`modellang_core.v1`.  These expose the existing engine functions and Python-specific objects.
Existing root imports continue to work.  The portable contract covers the three structured
operations.  Use result fields and error codes in programs.  Explanations, diagnostic text and
internal Python object layouts may evolve.  Incompatible changes to the portable interface require a
new API version.

## Local Protocol

Run `model sdk`.  Write one UTF-8 JSON object per line and read one response per line in order.
Flush after each request for interactive use.  EOF ends the process.  Requests are independent.
There is no listening socket.  Run this interface only with trusted inputs and paths.  It uses the
operating system permissions of the local process and can read files and their imports.

```sh
printf '%s\n' '{"version":1,"id":"q1","method":"check","params":{"source":"ontology: Tiny\nversion: 0.2\nfacts:\n  - A is_a Point\n"}}' | model sdk
```

```json
{"version":1,"id":"q1","result":{"ontology":"Tiny","valid":true,"facts":1,"rules":0}}
```

The [JSON Schema] covers both envelopes.  Each request must contain exactly `version` (integer 1),
`id` (nonempty string), `method` and `params`.  In `params`, include `file` or `source` and the
parameters for that method.  Duplicate JSON keys, invalid UTF-8 and nonfinite numbers are rejected.
A response carries version 1, the request ID and exactly one of `result` or `error`.  An unreadable
or missing ID is returned as null.

```json
{"version":1,"id":"q2","error":{"code":"UNKNOWN_METHOD","message":"expected check, ask, select or infer"}}
```

| Code | Meaning |
| --- | --- |
| `INVALID_JSON` | The input line could not be decoded |
| `INVALID_REQUEST` | The envelope or ID is invalid |
| `UNSUPPORTED_VERSION` | The requested API version is unavailable |
| `UNKNOWN_METHOD` | The operation is unavailable |
| `INVALID_PARAMS` | A field is missing, extra or invalid |
| `ENGINE_MISMATCH` | Incompatible engine, operation or world selection |
| `MISSING_CONTEXT` | The ontology lacks a required reasoning context |
| `FILE_ERROR` | The entry file could not be read |
| `MODEL_ERROR` | Parsing, validation or evaluation failed. Inspect `path`, `line` and `column` for a diagnostic location |
| `INTERNAL_ERROR` | The engine encountered an unexpected failure |

Positions start at one.  A temporary query can refer to a line added to the model in memory.
Per-request failures leave the stream open.  A normal EOF returns exit code 0 even after errors.
Invalid command options exit with code 2.

Python raises `v1.SDKError` and Node.js raises `SDKError` for individual request failures.  Inspect
`code` and `details`.  Node.js adds `TRANSPORT_ERROR` and `PROTOCOL_ERROR` for process and response
failures.  The [Node.js client] is synchronous.  Use `batch` to amortize startup
and receive individual response envelopes.

```js
const replies = model.batch([
  {method: "check", params: input},
  {method: "ask", params: {...input, goal: "Tile is_a Circle"}}
]);
```

For the Tiny example above, the client keeps the process open while it reads the reply.  The request
ID pairs the response with its caller.  Each subsequent request must supply its own input.

```mermaid
sequenceDiagram
    participant C as Local client
    participant P as model sdk
    participant A as Python SDK v1
    C->>P: Write and flush check request q1 with Tiny source
    P->>A: Check the supplied source
    A-->>P: Valid ontology, one fact, zero rules
    P-->>C: One JSON line with id q1 and result
    C->>P: Close standard input
    Note over P: Exit on EOF
```

## Check Interoperability

Run these commands from the project directory with the installed command on PATH.

```sh
python -m unittest tests.test_sdk
node sdk/node/test.mjs
```

Both clients use [the same cases].  The suite includes explicit negation,
unknown claims, empty results, qualified imports, invalid files and inconsistent premises.  The
Python tests also check malformed lines, request isolation and version rejection.  The Node.js tests
check process failures and batch framing.  See [graph exchange] for RDF
workflows.

[graph exchange]: INTEROPERABILITY.md
[Unified reasoning]: REASONING.md
[typed Python API]: docs/api/README.md
[example file]: examples/negation.model
[Node.js client]: sdk/node/README.md
[the same cases]: spec/sdk-v1-cases.json
[JSON Schema]: spec/sdk-v1.json
