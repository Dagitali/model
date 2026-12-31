<!--
benchmarks.md
model/docs/api

Copyright © 2026 Dagitali LLC.  All rights reserved.

Performance measurements.

Maintainer Notes
- Preserve workload and environment details when comparing runs.
-->

# SDK Performance Baseline

- [Results](#results)
- [Regression Investigation](#regression-investigation)
- [Measurement Method](#measurement-method)
- [Reproduce the Measurements](#reproduce-the-measurements)
- [Limits](#limits)

## Results

The baseline is the v0.1.1 tag (`ba60246`).  The candidate is the development snapshot `c38199b`.
Both wheels identify as 0.1.1.  The [recorded comparison] includes full commits, input and runner
SHA-256 hashes, dependency versions, and every sample.  Both builds ran on the same macOS 27.3 arm64
host with CPython 3.13.15 and `PYTHONHASHSEED=0`.

Each column reports the median of ten process medians.  Positive time changes mean slower execution.
Memory columns show peak Python allocations in bytes.

| Workload | Base ms | Candidate ms | Time change | Base bytes | Candidate bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| parse | 0.05494 | 0.05435 | -1.06% | 15706 | 15650 |
| imports | 1.09121 | 1.11517 | +2.20% | 210301 | 210573 |
| verify | 0.01960 | 0.01946 | -0.74% | 3190 | 3190 |
| logic | 0.22806 | 0.23731 | +4.06% | 23106 | 22914 |
| selection | 0.11869 | 0.12019 | +1.26% | 18806 | 18806 |
| modal | 18.05479 | 18.12862 | +0.41% | 104887 | 104831 |
| fuzzy | 3.08908 | 3.11512 | +0.84% | 59396 | 59460 |
| causal | 1.99771 | 1.98869 | -0.45% | 59220 | 59148 |
| information | 2.44908 | 2.45977 | +0.44% | 60273 | 60177 |
| combined | 7.60669 | 7.95827 | +4.62% | 47775 | 47866.5 |

## Regression Investigation

The [runner] flags an increase when every candidate process median exceeds every baseline process
median.  This conservative screen can miss smaller shifts.  Inspect individual runs and repeat
flagged comparisons in reverse order before attributing a change to the code.

- Combined inference took 8.24% longer in the first five pairs.  Five additional pairs brought the
  difference to 4.62%.  The ranges overlapped (7.13–8.64 ms and 7.34–10.30 ms).  Separate profiles
  of 60 calls per build showed the same 900 tracked solver assertions and 1,380 solver checks.  No
  timing increase met the screen across all ten pairs.
- Import resolution used 272 more peak bytes (+0.13%) and fuzzy evaluation used 64 more (+0.11%) in
  every pair.  Separate allocation snapshots reproduced both deltas.  For imports, allocations
  attributed to `modules.py` grew by 320 bytes, partly offset elsewhere.  For fuzzy evaluation,
  `probability.py` grew by 456 bytes with offsets in other modules including `fuzzy.py` and Z3.
  These snapshots identify changes in live allocations after each call.  They do not establish a
  single cause for the peak or demonstrate growth across requests.

## Measurement Method

Each process warms each operation once and times 15 calls with `perf_counter_ns`.  Three additional
calls each start a fresh `tracemalloc` trace after garbage collection.  The runner checks each
answer outside the measurement.  Process startup and reading the primary input are excluded.

- `parse` parses `negation.model` without imports.
- `imports` parses `math/category.model` with its path, including reading and linking the wheel's
  `std.category`.  The check requires an imported declaration and the linked program counts.  This
  is the full cost of parsing with imports.
- `verify` replays the decoded `proofs/squares.modelproof` with the standalone kernel, including
  checksum and derivation checks.
- The seven SDK cases call `v1.infer` with the recorded operation, expression, and source.  They
  include parsing, validation, reasoning, and evidence construction.

## Reproduce the Measurements

Use two clean environments with the same interpreter and locked runtime dependencies.  Install one
non-editable wheel in each.  Set `BASE_PY` and `CANDIDATE_PY` to their Python executables and
`BASE_REV` and `CANDIDATE_REV` to the full source commits used to build those wheels.  The runner
relies on the caller for revision provenance.  Keep the checkout, host, and power settings fixed.
Run this Bash example from the repository root.

```bash
set -eu
export PYTHONHASHSEED=0
out=$(mktemp -d)
pairs=()
for i in {1..10}; do
    order=(base candidate)
    if (( i % 2 == 0 )); then order=(candidate base); fi
    for side in "${order[@]}"; do
        py=$BASE_PY
        rev=$BASE_REV
        if [[ $side == candidate ]]; then
            py=$CANDIDATE_PY
            rev=$CANDIDATE_REV
        fi
        "$py" -P tools/benchmark_sdk.py --revision "$rev" --repeats 15 > "$out/$side-$i.json"
    done
    pairs+=(--pair "$out/base-$i.json" "$out/candidate-$i.json")
done
"$BASE_PY" -P tools/benchmark_sdk.py "${pairs[@]}" > "$out/comparison.json"
echo "$out/comparison.json"
```

## Limits

Peak traced allocations exclude untracked native solver memory and process overhead.  These small
examples cannot establish production throughput or statistical significance.  Use
`model db benchmark --nodes 12 --repeat 3` for the separate database workload.

[recorded comparison]: ../../spec/benchmark-sdk.json
[runner]: ../../tools/benchmark_sdk.py
