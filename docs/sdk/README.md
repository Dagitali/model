<!--
README.md
model/docs/sdk

Copyright © 2027 Dagitali LLC.  All rights reserved.

SDK request handling and transport diagnostics.

Maintainer Notes
- Keep the example aligned with the shared client cases.
-->

# SDK Request Handling

Use the [SDK guide] for Python and Node.js examples and the [typed Python API] for result fields.
Python callers use `modellang_core.v1` directly.  The Node.js client sends JSON Lines requests to
`model sdk`, which dispatches them to the same Python operations.

The [bounded reasoning services] expose the same four operations with inline source only.  Use
`model sdk --rest PORT` for authenticated loopback HTTP or `model sdk --mcp` for private standard
streams.  A deadline or cancellation gives no proof verdict.

For a [business rule example], compare complete Python and Node.js results for three synthetic
orders, then repeat the batch with the Python CLI in a container.  Use the verdict in application
logic and reserve the explanation for authorized reviewers.

To check that a malformed line leaves the session usable, run this from the repository root in a
POSIX shell with the project environment active.

```sh
model sdk <<'EOF'
{
{"version":1,"id":"next","method":"check","params":{"file":"examples/negation.model"}}
EOF
```

The first response has a null ID and error code `INVALID_JSON`.  The second carries the ID `next`
and a successful validation result.  Inspect each response for an error even when the process exits
successfully.  Only accept requests from trusted callers because file inputs can read local files.

[SDK guide]: ../../SDK.md
[bounded reasoning services]: ../../SDK.md#bounded-reasoning-services
[business rule example]: ../../SDK.md#check-an-order-release
[typed Python API]: ../api/README.md
