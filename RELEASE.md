# MODEL 1.0.0-rc.1 candidate report

RC1 proposes a stable implementation contract for the existing MODEL dialects. Stable 1.0.0 remains planned. See the [manual](MANUAL.md), [language specification](spec/SPEC.md), [compatibility policy](COMPATIBILITY.md) and [benchmarks](BENCHMARKS.md).

## Findings and corrections

| Area | Finding | RC1 correction |
|---|---|---|
| Grammar | URI bindings and values shared a duplicate production name. Three domain productions had no definition. | Distinct URI bindings, explicit SI and mechanics productions, and a context-bound chemistry production. |
| Fuzzy logic | The grammar omitted degree evaluations and did not connect fuzzy comparisons to proof bullets. | Both forms are reachable. Either operand of a grade comparison may be a degree. |
| Probability | A proof with its only probability call on the continuation line missed the probability engine. | Classify the logical line as a whole. Regression tests check both proved and refuted cases. |
| Syntax | The general single-line and unquoted-token rules did not describe proof continuations and citation strings. | The reference specifies those exceptions. |
| Distribution | Release checks assumed a single numeric version across package systems. | Candidate ordering, tag checks, separate artifact versions and a local installation self-test. |

## How to reproduce the checks

Install the wheel into a fresh environment. Run these commands in the extracted MODEL directory using that environment. The full developer suite also uses optional external tools described in [development](DEVELOPMENT.md).

```sh
model self-test --json
python tools/conformance.py
python -m unittest
python tools/benchmark_rc.py --repeats 15
python tools/verify_release.py v1.0.0-rc.1
```

The ZIP includes SHA256SUMS for the four distribution files. On macOS, run `shasum -a 256 -c SHA256SUMS` from the extracted MODEL directory. These hashes detect file changes. They do not authenticate the publisher.

## Audit results and limits

The structural grammar check traverses 285 reachable productions, checking references, unique names and balanced delimiters. It does not certify grammar completeness or absence of ambiguity. The [portable cases](spec/conformance.json) specify request parameters and required result fields or diagnostic codes, covering dialect headers, malformed input and semantic distinctions. [SDK cases](spec/sdk-v1-cases.json) exercise the v1 contract.

The [compatibility baseline](spec/compatibility-0.50.json) captures the 0.50.0 wheel's validation summary, proof exit code and verdict counts for each of 100 examples. RC1 matched all 100. The output included 334 PROVED, 3 REFUTED, 5 UNKNOWN and 1 VERIFIED. Sixteen files had no proof obligations. Only checking for a successful process exit would lose these distinctions. Matching counts cannot ensure every individual proof has identical content.

The local trial covers macOS arm64 with CPython 3.13.15. Before stable promotion, review the full Linux, macOS and Windows CI matrix for Python 3.10, 3.13 and 3.14, verify the editor in a desktop extension host, resolve any blocking regressions and review the final compatibility policy. This candidate makes no public release or registry changes.
