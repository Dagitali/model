<!--
RELEASE.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Candidate scope, validation evidence, and known limitations.

Maintainer Notes
- Record evidence for the specific build under review.
-->

# MODEL 1.0.0-rc.1 Candidate Report

RC1 records the [adopted 1.x contract] for the existing MODEL dialects. Stable 1.0.0 remains planned. See the [manual], [language specification], [compatibility policy] and [benchmarks].

- [Findings and Corrections](#findings-and-corrections)
- [How to Reproduce the Checks](#how-to-reproduce-the-checks)
- [Audit Results and Limits](#audit-results-and-limits)
- [Validation History](#validation-history)
- [Rechecking the Candidate](#rechecking-the-candidate)

## Findings and Corrections

| Area | Finding | RC1 correction |
| --- | --- | --- |
| Grammar | URI bindings and values shared a duplicate production name. Three domain productions had no definition. | Distinct URI bindings, explicit SI and mechanics productions, and a context-bound chemistry production. |
| Fuzzy logic | The grammar omitted degree evaluations and did not connect fuzzy comparisons to proof bullets. | Both forms are reachable. Either operand of a grade comparison may be a degree. |
| Probability | A proof with its only probability call on the continuation line missed the probability engine. | Classify the logical line as a whole. Regression tests check both proved and refuted cases. |
| Syntax | The general single-line and unquoted-token rules did not describe proof continuations and citation strings. | The reference specifies those exceptions. |
| Distribution | Release checks assumed a single numeric version across package systems. | Candidate ordering, tag checks, separate artifact versions and a local installation self-test. |

## How to Reproduce the Checks

Install the wheel into a fresh environment.  Run these commands in the extracted MODEL directory
using that environment.  The full developer suite also uses optional external tools described in
[development].

```sh
model self-test --json
python tools/conformance.py
python -m unittest
python tools/benchmark_rc.py --repeats 15
python tools/verify_release.py v1.0.0-rc.1
```

The ZIP includes SHA256SUMS for the four distribution files.  On macOS, run
`shasum -a 256 -c SHA256SUMS` from the extracted MODEL directory.  These hashes detect file changes.
They do not authenticate the publisher.

## Audit Results and Limits

The structural grammar check traverses 285 reachable productions, checking references, unique names
and balanced delimiters.  It does not certify grammar completeness or absence of ambiguity.  The
[portable cases] specify request parameters and required result fields or diagnostic codes, covering
dialect headers, malformed input and semantic distinctions.  [SDK cases] exercise the v1 contract.

The [compatibility baseline] captures the 0.50.0 wheel's validation summary, proof exit code and
verdict counts for each of 100 examples.  RC1 matched all 100.  The output included 334 PROVED, 3
REFUTED, 5 UNKNOWN and 1 VERIFIED.  Sixteen files had no proof obligations.  Only checking for a
successful process exit would lose these distinctions.  Matching counts cannot ensure every
individual proof has identical content.

## Validation History

The local trial covered macOS arm64 with CPython 3.13.15.  The [initial GitHub matrix] passed all
nine combinations of Linux, macOS and Windows with Python 3.10, 3.13 and 3.14.  The first desktop
job did not produce its completion marker.  A [macOS desktop run] passed in VS Code 1.151.1 using
the extension extracted from the VSIX.  That test checks the proof lens, definitions, references,
hover, completion, rename and live diagnostics.

These checks cover the linked revisions.  Verify the complete workflow on the intended release
commit before promotion.  The GitHub project remains private during candidate testing.  No registry
publication or visibility change runs as part of candidate validation.

## Rechecking the Candidate

Follow the [release checklist] against the exact proposed commit.  Keep the commit ID, workflow run,
compatibility results and artifact digests with the review.  For a partial upload or digest
mismatch, follow the [delivery runbook].

[benchmarks]: BENCHMARKS.md
[adopted 1.x contract]: COMPATIBILITY.md
[compatibility policy]: COMPATIBILITY.md
[development]: DEVELOPMENT.md
[manual]: MANUAL.md
[release checklist]: docs/releases/README.md
[delivery runbook]: docs/runbooks/README.md
[initial GitHub matrix]: https://github.com/Dagitali/model/actions/runs/50849382631
[macOS desktop run]: https://github.com/Dagitali/model/actions/runs/50849937684/job/156943969836
[language specification]: spec/SPEC.md
[compatibility baseline]: spec/compatibility-0.50.json
[portable cases]: spec/conformance.json
[SDK cases]: spec/sdk-v1-cases.json
