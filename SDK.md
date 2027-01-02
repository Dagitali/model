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
and output.  The SDK protocol uses version 1 independently of the installed package version and
MODEL source headers.

- [Install from the Extracted Project](#install-from-the-extracted-project)
- [Ask the Same Question in Two Languages](#ask-the-same-question-in-two-languages)
- [Check an Order Release](#check-an-order-release)
  - [Run the SDK in a Container](#run-the-sdk-in-a-container)
- [Unified Reasoning](#unified-reasoning)
- [Interface Guarantees](#interface-guarantees)
- [Local Protocol](#local-protocol)
- [Bounded Reasoning Services](#bounded-reasoning-services)
  - [Local REST](#local-rest)
  - [MCP Over Standard Streams](#mcp-over-standard-streams)
- [Check Interoperability](#check-interoperability)

## Install from the Extracted Project

From the root of a checkout or extracted source ZIP, activate a Python 3.13 or newer virtual
environment.  The last command is for JavaScript users and requires Node.js 18 or newer.

```sh
python -m pip install .
model --version
npm install ./sdk/node
```

For packaged clients, put the Python wheel and Node.js archive from one [GitHub release] in an empty
`dist/` directory.  You can also extract the `MODEL-distributions` CI artifact or
[build the distributions] locally.  In a POSIX shell, run these commands from the project root with
exactly one matching file per pattern.

```sh
python -m pip install ./dist/modellang_core-*.whl
npm install ./dist/dagitali-model-*.tgz
model --version
```

For explicit filenames or shells without wildcard expansion, use the matching entry in the
[release archive].

The Node.js client launches the local `model` executable.  Keep the Python environment active or
specify the executable path in the client constructor.  Run the examples from the source tree.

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
the entry file.  Relative paths use the MODEL process working directory.  In Node.js, set
`new Client({cwd: projectRoot})` to resolve paths from a different directory.  Data files use UTF-8.

## Check an Order Release

The [order policy] contains only fictional orders.  A paid order that passed inspection is a release
candidate.  A blocked order is explicitly excluded.  Both clients read the same UTF-8 file beside
the script and call `infer` with the logic engine.  The [Python example] runs in process.  The
[Node.js example] sends three inline requests in one local batch.

After installing both clients, run the examples from the source root.  Compare the parsed JSON so
differences in whitespace and Unicode escaping do not affect the check.

```sh
python examples/enterprise/orders.py > python-orders.json
node examples/enterprise/orders.mjs > node-orders.json
python -c 'import json, sys; sys.exit(json.load(open("python-orders.json")) != json.load(open("node-orders.json")))'
```

| Order | Status | Evidence |
| --- | --- | --- |
| Alpha | `PROVED` | Payment and inspection facts satisfy the `release` rule. |
| Beta | `UNKNOWN` | Payment is recorded. Neither inspection nor a block is established. |
| Gamma | `DISPROVED` | The `block` rule establishes the opposite of the claim. |

The comparison exits with zero when the complete arrays match, including `evidence`.  Inspect
`evidence[0].explanation` to trace the result.  Use `status` for branching.  Explanations can change
between releases.  Route missing evidence, conflicting premises, and failed requests to review.
These scripts report eligibility and never release an order.

Keep real identifiers and the mapping to internal records outside the ontology.  Send only the
predicates required for the decision.  Explanations and errors can repeat input values.  Restrict
access to evidence and keep raw requests, responses, and credentials out of application logs.

### Run the SDK in a Container

The [Dockerfile] packages the Python CLI.  Node.js runs on the host and exchanges JSON Lines with
`model sdk` over standard streams.  This example uses a trusted local Docker engine, the source
tree, and one verified wheel in `dist/` from the same release as the Node.js client.

```sh
uv lock --check
context=$(mktemp -d)
uv export --frozen --no-default-groups --no-emit-project --no-annotate > "$context/runtime.txt"
cp examples/enterprise/Dockerfile dist/modellang_core-*.whl "$context/"
docker build --tag model-orders:local "$context"
node examples/enterprise/orders.mjs --container > container-orders.json
python -c 'import json, sys; sys.exit(json.load(open("python-orders.json")) != json.load(open("container-orders.json")))'
```

Use uv, Docker BuildKit, and the matching source release.  Only the reviewed wheel, Dockerfile, and
hashed runtime export enter the [build context].  The digest-pinned Python 3.13 Trixie base supports
the locked Z3 wheel on Linux ARM64 and AMD64.  BuildKit mounts the inputs temporarily.  Pip checks
the hashes of all third-party runtime wheels, then installs the reviewed MODEL wheel offline.  The
final image omits pip and its bootstrap bundle.  Verify the MODEL wheel against its release checksum
before building.

The runtime uses a non-root user, a read-only
filesystem, no network, and explicit memory, CPU, and process limits.  The [container options]
publish no ports and mount no host files.  The client supplies `sdk` after the image name and keeps
stdin open with `-i`.  A local container exits after the batch.

Keep Docker access with the trusted operator.  Do not accept a caller-supplied image, command, or
path.  The JSON Lines interface also accepts file requests.  For inline-only access with deadlines
and cancellation, see [Bounded Reasoning Services](#bounded-reasoning-services).

## Unified Reasoning

`v1.infer("prove", "Sunny", file="examples/reasoning.model", world="Clear")` and
`model.infer("prove", "Sunny", {file: "examples/reasoning.model", world: "Clear"})` return the same
structured result.  A verdict applies to the requested expression and its selected engine.  For
example, using `examples/logic/profiles.model`, the comparison `probability(Sunny) = 1` is `PROVED`,
the classical question `Sunny` is `UNKNOWN`, and `necessarily Sunny` is `REFUTED`.  See
[Unified reasoning] for the operation contract.

## Interface Guarantees

| Operation | Additional parameter | Successful result |
| --- | --- | --- |
| `infer` | `operation` and `expression`, optional `engine` and `world` | `ontology`, `operation`, `expression`, `engines`, `method`, `status`, `evidence`, and operation-specific fields |
| `check` | None | `ontology`, `valid: true`, counts of compiled `facts` and `rules` |
| `ask` | `goal`, one ground atom, propositional formula, or closed first-order formula | `ontology`, `status`, `explanation` |
| `select` | `query`, projected variables followed by `where` and a condition | `ontology`, `columns`, `rows` |

Checking validates the declarations and premise consistency.  Use `model prove FILE` to discharge
the proof obligations written in the file.  Supply each goal or query on a single line without
comments.  The temporary command affects only its request.

For example, `v1.ask("P and Q", file="examples/logic/affirming-the-consequent.model")` returns
`UNKNOWN` in its `status` field.  The axioms establish `Q` and `P → Q`, but leave `P` open.
The same question in `examples/logic/propositions.model` is `PROVED` because `P` is an axiom.

For a predicate with three arguments, try
`v1.ask("Between(C, B, A)", file="examples/logic/between.model")`.  The result is `PROVED`.

To ask whether exactly one mouse is small, use
`v1.ask("exists! ?x: Mouse. Small(?x)", file="examples/logic/quantifiers.model")`.

For a first-order countermodel, ask
`v1.ask("∀ ?x: Small. Mouse(?x)", file="examples/logic/counterexamples.model")`.  The status is
`UNKNOWN`.  The `explanation` field can show an individual that is small and fails to be a mouse in
one interpretation.  Use the status field for program decisions.  Witness labels and supporting
premises may vary.

For `ask`, `PROVED` means the goal follows, `DISPROVED` means its opposite follows, and `UNKNOWN`
means neither follows.  The solver returns `INCONCLUSIVE` when it cannot decide.  All four are
successful responses.  Query rows contain string tokens in projection order, with duplicates removed
and rows sorted lexicographically.  Qualified names retain their namespace.

Python callers can also import `parse`, `close`, `verify`, `serialize`, and `dump_ir` from
`modellang_core.v1`.  These expose the existing engine functions and Python-specific objects.  The
current package also exports these functions at its root.  The portable contract covers four
operations — `check`, `ask`, `select`, and `infer`.  Use result fields and error codes in programs.
Explanations, diagnostic text, and internal Python object layouts may evolve.  Incompatible changes
to the portable interface require a new API version.

## Local Protocol

Run `model sdk`.  Write one UTF-8 JSON object per line and read one response per line in order.
Flush after each request for interactive use.  EOF ends the process.  Requests are independent.
There is no listening socket.  Run this interface only with trusted inputs and paths.  It uses the
operating system permissions of the local process and can read files and their imports.

```sh
printf '%s\n' '{"version":1,"id":"q1","method":"check","params":{"source":"ontology: Tiny\nversion: 1\ndeclarations: implicit\nfacts:\n  - A is_a Point\n"}}' | model sdk
```

```json
{"version":1,"id":"q1","result":{"ontology":"Tiny","valid":true,"facts":1,"rules":0}}
```

The [JSON Schema] describes request and response structure.  The runtime also checks MODEL syntax,
engine compatibility, and the available reasoning context.  For example, `select` always uses
`logic`, and `world` applies only to modal proofs.  A world name starts with an ASCII letter or
underscore and continues with ASCII letters, digits, or underscores.

Each request must contain exactly `version` (integer 1), `id` (nonempty string), `method`, and
`params`.  In `params`, include `file` or `source` and the parameters for that method.  Duplicate
JSON keys, invalid UTF-8, and nonfinite numbers are rejected.  A response carries version 1, the
request ID, and exactly one of `result` or `error`.  An unreadable or missing ID is returned as
null.

```json
{"version":1,"id":"q2","error":{"code":"UNKNOWN_METHOD","message":"expected check, ask, select or infer"}}
```

| Code | Meaning |
| --- | --- |
| `INVALID_JSON` | The input line could not be decoded |
| `INVALID_REQUEST` | The envelope or ID is invalid |
| `UNSUPPORTED_VERSION` | The requested API version is unavailable |
| `UNKNOWN_METHOD` | The operation is unavailable |
| `INVALID_PARAMS` | A field is missing, extra, or invalid |
| `ENGINE_MISMATCH` | Incompatible engine, operation, or world selection, nested numeric calls, or a numeric comparison used as a logical premise |
| `MISSING_CONTEXT` | The ontology lacks a required reasoning context |
| `FILE_ERROR` | The entry file could not be read |
| `MODEL_ERROR` | Parsing, validation, or evaluation failed. Inspect `path`, `line`, and `column` for a diagnostic location |
| `INTERNAL_ERROR` | The engine encountered an unexpected failure |

Lines and columns start at one.  For inline source, `path` is `<stdin>`.  A diagnostic in an
imported file identifies that file.  A temporary query can refer to a line added in memory.
Per-request failures leave the stream open.  A normal EOF returns exit code 0 even after errors.
Invalid command options exit with code 2.

Python raises `v1.SDKError` and Node.js raises `SDKError` for individual request failures.  Inspect
`code` and `details`.  Node.js adds `TRANSPORT_ERROR` and `PROTOCOL_ERROR` for process and response
failures.  The [Node.js client] is synchronous.  Use `batch` to amortize startup and receive
individual response envelopes.

```js
const replies = model.batch([
  {method: "check", params: input},
  {method: "ask", params: {...input, goal: "Tile is_a Circle"}}
]);
```

The Node.js client starts one process per batch and returns replies after the process exits.  The
diagram shows how a streaming client can keep `model sdk` open while reading the Tiny reply.  Each
request supplies its own input and an ID that identifies the corresponding response.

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

## Bounded Reasoning Services

Use an installed or editable copy of MODEL.  Both transports expose only `check`, `ask`, `select`,
and `infer` with the arguments in [Interface Guarantees](#interface-guarantees).  Supply inline
`source` on every call.  Files, imports, shell commands, and changes to stored ontologies are
unavailable.  Plain `model sdk` retains its trusted JSON Lines interface.

Each server admits two concurrent calls.  Each call runs in a disposable interpreter with a
10-second deadline including startup.  Both the incoming message (HTTP body or MCP line) and the
encoded SDK request must fit in 65,536 UTF-8 bytes.  The serialized SDK result or error is limited
to 1 MiB before transport wrapping.  A busy server rejects excess work.  Cancellation and
`DEADLINE_EXCEEDED` stop the worker and establish no verdict.  A completed inference can still
report an inconclusive result.  Apply OS memory limits for expensive or unfamiliar inputs.

### Local REST

Generate a random secret for each session.  Keep the server on loopback and share its token only
with trusted local clients.  This POSIX shell example starts the server in the background.  Wait for
startup before sending the request.

```sh
export MODEL_SERVICE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
model sdk --rest 8765 &
server_pid=$!
```

```sh
printf 'Authorization: Bearer %s\n' "$MODEL_SERVICE_TOKEN" | curl -sS --header @- \
  --header 'Content-Type: application/json' --header 'X-Request-Id: q1' \
  --data '{"source":"ontology: Sample\nclasses:\n  - Shape\n"}' \
  http://127.0.0.1:8765/v1/check
kill "$server_pid"
unset MODEL_SERVICE_TOKEN
```

POST the arguments as a JSON object to `/v1/check`, `/v1/ask`, `/v1/select`, or `/v1/infer`.  Use a
unique active `X-Request-Id` of 1–64 ASCII letters, digits, underscores, or hyphens.  The response
uses the SDK envelope.  Send an authenticated `DELETE /v1/requests/q1` on another connection to
cancel an active call (202 accepted, 404 absent).  Any holder of the token can cancel a call on this
server.  Requests require the numeric loopback host and port, a bearer token, and no browser Origin
header.  POST requires a Content-Length and uncompressed JSON.  Access failures return 403,
oversized requests 413, busy workers 429, and deadlines 504.

### MCP Over Standard Streams

Configure a local MCP client to launch the installed executable with private pipes.

```json
{"mcpServers":{"model":{"command":"model","args":["sdk","--mcp"]}}}
```

The parent process controls access.  The server negotiates MCP `2025-11-25` using `initialize` and
`notifications/initialized`.  Use `tools/list` to inspect input schemas.  After initialization, a
`tools/call` request looks like this.

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"check","arguments":{"source":"ontology: Sample\nclasses:\n  - Shape\n"}}}
```

Read `structuredContent.result` or `structuredContent.error` in the tool result.  Match replies by
request ID because concurrent calls can finish out of order.  Send `notifications/cancelled` with
`params.requestId` equal to the active call ID to stop work without a tool response.

## Check Interoperability

From a checkout or extracted source distribution, use uv to install the test group and put the local
`model` command on PATH for the Node.js client.  The runtime installation alone does not include
pytest or the JSON Schema validator.

```sh
uv run --group test python -m pytest tests/unit/sdk tests/integration/sdk
uv run --no-sync node sdk/node/test.mjs
```

Both clients use [the same cases].  The suite includes explicit negation, unknown claims, empty
results, qualified imports, invalid files, and inconsistent premises.  The Python tests validate
wire envelopes against the schema and check malformed lines, request isolation, and version
rejection.  The Node.js tests check process failures and batch framing.  See [graph exchange] for
RDF workflows.

[build the distributions]: DEVELOPMENT.md#build-the-distributions
[typed Python API]: docs/api/README.md
[graph exchange]: docs/interop/README.md
[Unified reasoning]: docs/reasoning/README.md
[release archive]: docs/releases/README.md
[Dockerfile]: examples/enterprise/Dockerfile
[Node.js example]: examples/enterprise/orders.mjs
[order policy]: examples/enterprise/orders.model
[Python example]: examples/enterprise/orders.py
[example file]: examples/negation.model
[build context]: https://docs.docker.com/build/concepts/context/
[container options]: https://docs.docker.com/reference/cli/docker/container/run/
[GitHub release]: https://github.com/Dagitali/model/releases
[Node.js client]: sdk/node/README.md
[the same cases]: spec/sdk-v1-cases.json
[JSON Schema]: spec/sdk-v1.json
