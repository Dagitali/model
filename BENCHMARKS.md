<!--
BENCHMARKS.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Performance measurements.

Maintainer Notes
- Preserve workload and environment details when comparing runs.
-->

# SDK Performance Baseline

- [Results](#results)
- [Measurement Method](#measurement-method)
- [Reproduce the Measurements](#reproduce-the-measurements)
- [Limits](#limits)

## Results

The table shows median elapsed milliseconds per successful in-process SDK request using the MODEL
0.1.0 wheel on macOS arm64 with CPython 3.13.15.  Lower is faster.

| Workload | Median (ms) |
| --- | ---: |
| logic | 0.215 |
| selection | 0.112 |
| modal | 16.519 |
| fuzzy | 2.953 |
| causal | 1.959 |
| information | 2.424 |
| combined | 7.444 |

## Measurement Method

The [runner] reads the source once, warms each operation once and measures 15 further calls with a
monotonic nanosecond clock.  Each call parses and validates its input, runs the engine and assembles
evidence.  The runner checks the answer after stopping the clock.  It excludes process startup, file
reading and terminal output.  See [all samples].

## Reproduce the Measurements

Run `python tools/benchmark_sdk.py --repeats 15` with the target wheel installed.  To compare
builds, keep this runner and its examples fixed and switch Python environments.  The modal case
checks an agent formula.  The combined case checks an entropy and probability comparison.  The
examples have different sizes and different embedded obligations.

## Limits

Small timing differences can reflect system load.  The examples run on one host and cannot establish
production throughput, memory use, or statistical significance.  Use
`model db benchmark --nodes 12 --repeat 3` for the separate database workload.

[all samples]: spec/benchmark-sdk.json
[runner]: tools/benchmark_sdk.py
