<!--
README.md
model/sdk/node

Copyright © 2026 Dagitali LLC.  All rights reserved.

Node.js client usage and the MODEL SDK transport.

Maintainer Notes
- Keep examples aligned with the published package entry point and SDK v1.
-->

# `@dagitali/model`

Synchronous Node.js client for the local MODEL v1 protocol.  Requires Node.js 18+ and a MODEL
executable supporting `model sdk` on PATH.  Install the bundled Python wheel first.  This package
has no npm dependencies.

```js
import { Client } from "@dagitali/model/v1";
const model = new Client();
const source = "ontology: Shapes\nversion: 0.2\nfacts:\n  - Tile is_a Square\n";
console.log(model.ask("Tile is_a Square", {source}).status);
```

With MODEL 0.50.0 or later, `model.infer("prove", "Tile is_a Square", {source, engine: "logic"})`
returns a verdict with evidence.  Use `infer(operation, expression, input)` for `prove`, `select`
and `evaluate`.  The input accepts optional `engine` and `world` fields.

Use `check(input)`, `ask(goal, input)` or `select(query, input)`.  Pass either `{file}` or
`{source}` as input.  A failed request throws `SDKError` with `code` and `details`.  Use
`batch([{method, params}, ...])` for ordered response envelopes, including per-request errors, in a
single process.

`new Client({command, args, cwd, timeout})` lets you choose the executable, prefix arguments,
working directory and timeout in milliseconds.  Defaults are `model`, an empty argument list, the
current directory and 60000 ms. Each invocation appends `sdk` and blocks while the process runs.
Output is limited to 16 MiB per batch.  Use only trusted local models and paths.  See SDK.md in the
MODEL distribution for the protocol and shared tests.
