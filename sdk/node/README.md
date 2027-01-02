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

Download the Python wheel and Node.js archive from one [GitHub release].  Put both files in an empty
`dist/` directory under your Node.js project.  Activate a Python virtual environment and run these
commands from your project in a POSIX shell.

```sh
python -m pip install ./dist/modellang_core-*.whl
npm install ./dist/dagitali-model-*.tgz
model --version
```

Keep the environment active so the client can find `model` on `PATH`.  For exact filenames and
commands without wildcards, see the [release archive].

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

With the quickstart source, `model.infer("prove", "Tile is_a Square", {source, engine: "logic"})`
returns a verdict with evidence.  Use `infer(operation, expression, input)` for `prove`, `select`,
and `evaluate`.  The input accepts optional `engine` and `world` fields.

Use `check(input)`, `ask(goal, input)`, or `select(query, input)`.  Pass either `{file}` or
`{source}` as input.  A failed request throws `SDKError` with `code` and `details`.  Use
`batch([{method, params}, ...])` for ordered response envelopes, including per-request errors, in a
single process.

The [order release example] compares a single batch against the Python SDK, including evidence for
an explicit exclusion and an unresolved order.  The same example can run the CLI in a local
container.  Use synthetic records for demonstrations because explanations can repeat input facts.

## Configuration

`new Client({command, args, cwd, timeout})` lets you choose the executable, prefix arguments,
working directory, and timeout in milliseconds.  Defaults are `model`, an empty argument list, the
current directory, and 60,000 ms. Each invocation appends `sdk` and blocks while the process runs.
Output is limited to 16 MiB per batch.  Use only trusted local models and paths.  See `SDK.md` in
the MODEL distribution for the protocol and shared tests.

[order release example]: https://github.com/Dagitali/model/blob/main/SDK.md#check-an-order-release
[release archive]: https://github.com/Dagitali/model/blob/main/docs/releases/README.md
[GitHub release]: https://github.com/Dagitali/model/releases
