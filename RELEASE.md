<!--
RELEASE.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Reproduce release checks and interpret the resulting evidence.

Maintainer Notes
- Keep measured results in the dated release note.
-->

# MODEL Release Verification

Use this guide to repeat the checks for a particular revision.  The [release checklist] links to
each note with its scope, migration advice, rollback steps, and recorded evidence.

- [How to Reproduce the Checks](#how-to-reproduce-the-checks)
- [Audit Results and Limits](#audit-results-and-limits)
- [Validation History](#validation-history)
- [Rechecking the Release](#rechecking-the-release)

## How to Reproduce the Checks

From the repository root, use Python 3.13 or 3.14 and the tools in [development].  Start with
an empty distribution directory.

```sh
make setup
make check
make coverage
make check-release
.venv/bin/python tools/verify_release.py
node sdk/node/test.mjs
node tools/client/test.cjs
```

For installed packages, run `model self-test --json`.  The delivery workflow includes the wheel,
source archive, Python runtime inventory, and `SHA256SUMS` in its artifact.  Stable releases also
include the VSIX and Node.js archive.  Download all six assets together.  On macOS, verify them with
`shasum -a 256 -c SHA256SUMS` in the downloaded artifact directory.  These hashes detect changes.
They do not authenticate the publisher.

## Audit Results and Limits

The structural grammar check traverses reachable productions, checking references, unique names,
and balanced delimiters.  It does not certify grammar completeness or absence of ambiguity.  The
[portable cases] specify request parameters and required result fields or diagnostic codes, covering
source headers, malformed input, and semantic distinctions.  [SDK cases] exercise the v1 contract.

The [compatibility baseline] captures the expected validation summary, proof exit code, and verdict
counts for each example.  Compare individual verdicts, including unknown outcomes.  A successful
process exit alone cannot establish that two runs agree.  Matching counts cannot ensure every
individual proof has identical content.

## Validation History

Read the Validation section of the matching note in the [release checklist].  Record the tested
revision, platform, tool versions, measured results, and skipped checks there.  Keep local results
separate from hosted runs and publication evidence.

## Rechecking the Release

Follow the [release checklist] against the exact proposed commit.  Keep the commit ID, workflow run,
compatibility results, and artifact digests with the review.  For a partial upload or digest
mismatch, follow the [delivery runbook].

[development]: DEVELOPMENT.md
[release checklist]: docs/releases/README.md
[delivery runbook]: docs/runbooks/README.md
[compatibility baseline]: spec/compatibility-baseline.json
[portable cases]: spec/conformance.json
[SDK cases]: spec/sdk-v1-cases.json
