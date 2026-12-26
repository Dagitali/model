<!--
README.md
model/sdk/node

Copyright © 2026 Dagitali LLC.  All rights reserved.

Node.js client usage and the MODEL SDK transport.

Maintainer Notes
- Keep examples aligned with the published package entry point and SDK v1.
-->

# `@dagitali/model`

Use this synchronous Node.js client to send SDK v1 requests to a local MODEL process.

- [Requirements](#requirements)
- [Installation](#installation)
- [Quickstart](#quickstart)
- [Requests and Responses](#requests-and-responses)
- [Configuration](#configuration)

## Requirements

Use Node.js 18 or later and a MODEL executable that supports `model sdk`.  The client has no npm
dependencies.

## Installation

Download the Python wheel and `dagitali-model-0.1.2.tgz` from the same [GitHub release].  Install
the wheel first and keep the environment active so `model` is on `PATH`.  From your Node.js project,
run `npm install ./dagitali-model-0.1.2.tgz`, adjusting the archive path as needed.

## Quickstart

Save this example as `ask.mjs` in your project and run `node ask.mjs`.  It prints `PROVED` because
the source declares that Tile is a square.

```js
import { Client } from "@dagitali/model/v1";
const model = new Client();
const source = "ontology: Shapes\nversion: 1\ndeclarations: implicit\nfacts:\n  - Tile is_a Square\n";
console.log(model.ask("Tile is_a Square", {source}).status);
```

## Requests and Responses

With MODEL 0.1.2, `model.infer("prove", "Tile is_a Square", {source, engine: "logic"})` returns a
verdict with evidence.  Use `infer(operation, expression, input)` for `prove`, `select`, and
`evaluate`.  The input accepts optional `engine` and `world` fields.

Use `check(input)`, `ask(goal, input)`, or `select(query, input)`.  Pass either `{file}` or
`{source}` as input.  A failed request throws `SDKError` with `code` and `details`.  Use
`batch([{method, params}, ...])` for ordered response envelopes, including per-request errors, in a
single process.

## Configuration

`new Client({command, args, cwd, timeout})` lets you choose the executable, prefix arguments,
working directory, and timeout in milliseconds.  Defaults are `model`, an empty argument list, the
current directory, and 60,000 ms. Each invocation appends `sdk` and blocks while the process runs.
Output is limited to 16 MiB per batch.  Use only trusted local models and paths.  See `SDK.md` in
the MODEL distribution for the protocol and shared tests.

[GitHub release]: https://github.com/Dagitali/model/releases/tag/v0.1.2
