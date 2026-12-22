<!--
BENCHMARKS.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Performance measurements for the release candidate.

Maintainer Notes
- Preserve workload and environment details when comparing runs.
-->

# Performance Baseline for RC1

- [Results](#results)
- [Measurement Method](#measurement-method)
- [Reproduce the Comparison](#reproduce-the-comparison)
- [Limits](#limits)

## Results

The table shows median elapsed milliseconds per successful in-process SDK request on macOS
arm64 with CPython 3.13.15.
Both wheels ran in separate virtual environments on the same computer with the same workload
sources.  Lower is faster.

| Workload | 0.50.0 | 1.0.0-rc.1 | Change |
| --- | ---: | ---: | ---: |
| logic | 0.220 | 0.208 | -5.8% |
| selection | 0.110 | 0.113 | +3.0% |
| modal | 17.368 | 17.929 | +3.2% |
| fuzzy | 3.227 | 3.174 | -1.6% |
| causal | 2.008 | 1.979 | -1.5% |
| information | 2.328 | 2.320 | -0.3% |
| combined | 6.917 | 7.073 | +2.3% |

## Measurement Method

The [runner] reads the source once, warms each operation once and measures 15 further calls with a
monotonic nanosecond clock.  Each call parses and validates its input, runs the engine and assembles
evidence.  The runner checks the answer after stopping the clock.  It excludes process startup, file
reading and terminal output.  See [all samples].

## Reproduce the Comparison

Run `python tools/benchmark_rc.py --repeats 15` with the target wheel installed.  To compare builds,
keep this runner and its examples fixed and switch Python environments.  The modal case checks an
agent formula.  The combined case checks an entropy and probability comparison.  The examples have
different sizes and different embedded obligations.

## Limits

All seven medians moved by less than 10% in this run.  Small timing differences can reflect system
load.  This baseline covers small examples on one host and cannot establish production throughput,
memory use or statistical significance.  Use `model db benchmark --nodes 12 --repeat 3` for the
separate database workload.

[all samples]: spec/benchmark-rc1.json
[runner]: tools/benchmark_rc.py
