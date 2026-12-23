<!--
RELEASE.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Release scope, validation evidence, and known limitations.

Maintainer Notes
- Record evidence for the specific build under review.
-->

# MODEL 0.1.0 Release Report

MODEL v0.1.0 introduces the typed `modellang-core` distribution for Python 3.13 and later.
The [language specification] and SDK v1 continue to govern existing files and clients.  See the
[manual] for installation and the [compatibility policy] for migration from v0.0.0.

- [Findings and Corrections](#findings-and-corrections)
- [How to Reproduce the Checks](#how-to-reproduce-the-checks)
- [Audit Results and Limits](#audit-results-and-limits)
- [Validation History](#validation-history)
- [Rechecking the Release](#rechecking-the-release)

## Findings and Corrections

| Area | Change in v0.1.0 | Verification |
| --- | --- | --- |
| Python package | Rename the distribution to `modellang-core` and the import to `modellang_core`. | Install each archive in a clean environment and verify the CLI version and entry points. |
| SDK typing | Ship inline types and structured results. | Type-check a client against each installed distribution. |
| Windows setup | Preserve drive paths and spaces when Make invokes uv. | Check path handling and exercise environment creation and reuse. |
| Proof exports | Write certificates and sessions with LF line endings on every platform. | Compare exported bytes with the expected certificate and replay the proof. |
| Delivery | Check package identities, versions, and checksums before publication. | Validate the wheel, source archive, Node.js client, and VSIX against release metadata. |

## How to Reproduce the Checks

From the repository root, use Python 3.13 or 3.14 and the tools in [development].  Start with
an empty distribution directory.

```sh
make setup
make check
make check-release
.venv/bin/python tools/verify_release.py v0.1.0
```

For installed packages, run `model self-test --json`.  The delivery workflow includes the wheel,
source archive, Python runtime inventory and `SHA256SUMS` in its artifact.  Stable releases also
include the VSIX and Node.js archive.  Download all six assets together.  On macOS, verify them with
`shasum -a 256 -c SHA256SUMS` in the downloaded artifact directory.  These hashes detect changes.
They do not authenticate the publisher.

## Audit Results and Limits

The structural grammar check traverses 285 reachable productions, checking references, unique names
and balanced delimiters.  It does not certify grammar completeness or absence of ambiguity.  The
[portable cases] specify request parameters and required result fields or diagnostic codes, covering
source headers, malformed input and semantic distinctions.  [SDK cases] exercise the v1 contract.

The [compatibility baseline] captures the expected validation summary, proof exit code and
verdict counts for each of 100 examples.  The local v0.1.0 run matched all 100, with 334 PROVED,
3 REFUTED, 5 UNKNOWN and 1 VERIFIED.  Sixteen files had no proof obligations.  Only checking for a
successful process exit would lose these distinctions.  Matching counts cannot ensure every
individual proof has identical content.

## Validation History

The local v0.1.0 checks covered the Python wheel and source distribution in separate environments,
including the typed SDK client.  The [benchmarks] cover seven in-process SDK workloads.

Verify the supported platform matrix and the VS Code desktop integration on the release commit.
Record registry uploads and GitHub releases separately.

## Rechecking the Release

Follow the [release checklist] against the exact proposed commit.  Keep the commit ID, workflow run,
compatibility results and artifact digests with the review.  For a partial upload or digest
mismatch, follow the [delivery runbook].

[benchmarks]: BENCHMARKS.md
[compatibility policy]: COMPATIBILITY.md
[development]: DEVELOPMENT.md
[manual]: MANUAL.md
[release checklist]: docs/releases/README.md
[delivery runbook]: docs/runbooks/README.md
[language specification]: spec/SPEC.md
[compatibility baseline]: spec/compatibility-baseline.json
[portable cases]: spec/conformance.json
[SDK cases]: spec/sdk-v1-cases.json
