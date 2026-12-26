<!--
RELEASE.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Release scope, validation evidence, and known limitations.

Maintainer Notes
- Record evidence for the specific build under review.
-->

# MODEL 0.1.3 Release Report

MODEL v0.1.3 groups ten domain modules under `math`, `science`, and `tech`.  The
[language specification] and SDK v1 remain compatible with v0.1.2.  See the [manual] for
installation and the [compatibility policy] for changes to direct Python imports.

- [Findings and Corrections](#findings-and-corrections)
- [How to Reproduce the Checks](#how-to-reproduce-the-checks)
- [Audit Results and Limits](#audit-results-and-limits)
- [Validation History](#validation-history)
- [Rechecking the Release](#rechecking-the-release)

## Findings and Corrections

| Area | Change in v0.1.3 | Verification |
| --- | --- | --- |
| Python imports | Group domain implementations and their tests by subject. | Check the [domain map] against the installed modules and run the [domain suites]. |
| Architecture | Follow nested imports, package initializers, and re-exports. | Run `make test-meta` to detect cycles, forbidden dependencies, and missing suites. |
| Documentation | Refresh source links, diagrams, and commands. Standardize Oxford commas. | Run `make docs guardrails` and check the documented test selections. |
| Distributions | Check nested modules, typing markers, and data in both Python archives. | Run `make check-release` to exercise installed clients and replay saved certificates. |

## How to Reproduce the Checks

From the repository root, use Python 3.13 or 3.14 and the tools in [development].  Start with
an empty distribution directory.

```sh
make setup
make check
make coverage
make check-release
.venv/bin/python tools/verify_release.py v0.1.3
node sdk/node/test.mjs
node tools/client/test.cjs
```

For installed packages, run `model self-test --json`.  The delivery workflow includes the wheel,
source archive, Python runtime inventory, and `SHA256SUMS` in its artifact.  Stable releases also
include the VSIX and Node.js archive.  Download all six assets together.  On macOS, verify them with
`shasum -a 256 -c SHA256SUMS` in the downloaded artifact directory.  These hashes detect changes.
They do not authenticate the publisher.

## Audit Results and Limits

The structural grammar check traverses 285 reachable productions, checking references, unique names,
and balanced delimiters.  It does not certify grammar completeness or absence of ambiguity.  The
[portable cases] specify request parameters and required result fields or diagnostic codes, covering
source headers, malformed input, and semantic distinctions.  [SDK cases] exercise the v1 contract.

The [compatibility baseline] captures the expected validation summary, proof exit code, and verdict
counts for each of 100 examples.  The local v0.1.3 run matched all 100, with 334 PROVED, 3 REFUTED,
5 UNKNOWN, and 1 VERIFIED.  Sixteen files had no proof obligations.  Only checking for a successful
process exit would lose these distinctions.  Matching counts cannot ensure every individual proof
has identical content.

## Validation History

The v0.1.3 release tree based on `4e78c60` passed all 2,600 source tests without skips on macOS
arm64 with Python 3.13.15 and Lean 4.24.0.  Combined statement and branch coverage matched the
[pre-move baseline] at 99.23%.  The run covered 13,472 of 13,533 statements and 5,753 of 5,842
branches.  All 27 language cases and 21 SDK v1 cases passed.

The wheel and source archive each passed isolated installation and strict client type checks.  Each
installation ran 13 CLI examples and replayed three saved certificates with `python -IS`.  The
Node.js SDK passed all 21 shared cases.  The in-memory editor client passed navigation, completion,
rename, proof, and export checks against the language server.

The v0.1.2 release tree based on `fef98a7` passed all 2,538 source tests without skips on macOS
arm64 with Python 3.13.15 and Lean 4.24.0.  Coverage with branch measurement was 99%.  The wheel and
source distribution passed isolated installation and typed SDK checks.  The Node.js client passed 21
shared cases.  The editor client passed navigation, rename, proof, and export checks against the
language server using an in-memory VS Code interface.

The [benchmarks] compare v0.1.1 with an earlier development snapshot.  They do not measure the final
v0.1.3 artifacts.

The v0.1.1 release tree based on `8397eb1` passed all 2,240 source tests without skips on macOS
arm64 with Python 3.13.15 and Lean 4.24.0.  Both Python distributions passed installed-client
checks.

Verify the supported platform matrix and the VS Code desktop integration on the release commit.
Record registry uploads and GitHub releases separately.

## Rechecking the Release

Follow the [release checklist] against the exact proposed commit.  Keep the commit ID, workflow run,
compatibility results, and artifact digests with the review.  For a partial upload or digest
mismatch, follow the [delivery runbook].

[benchmarks]: BENCHMARKS.md
[compatibility policy]: COMPATIBILITY.md
[development]: DEVELOPMENT.md
[manual]: MANUAL.md
[domain map]: docs/architecture/domain-subpackages.md
[pre-move baseline]: docs/architecture/domain-subpackages.md#test-and-coverage-baseline
[release checklist]: docs/releases/README.md
[delivery runbook]: docs/runbooks/README.md
[language specification]: spec/SPEC.md
[compatibility baseline]: spec/compatibility-baseline.json
[portable cases]: spec/conformance.json
[SDK cases]: spec/sdk-v1-cases.json
[domain suites]: tests/README.md#domain-suites
