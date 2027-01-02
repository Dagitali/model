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
- [Audience Benchmark](#audience-benchmark)
  - [Initial Observations](#initial-observations)
  - [Running a Trial](#running-a-trial)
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

## Audience Benchmark

Run this pilot separately from the SDK timings above.  It measures whether people and agents can
select a command and whether a fresh CLI process returns the required evidence.  A successful
process alone does not earn credit.  For example, the bounded trace must return `INCONCLUSIVE`
without any completed results, while the deliberately ambiguous lookup must reject the name.

The [audience runner] embeds the same inputs and prompts for both audiences.  The common tasks cover
validation, a counterexample, a two-row budget, and a malformed source.  The text tasks cover help,
validation, and explanation.  Discovery adds an implication signature, available engines, an
ambiguous name, and a qualified lookup.  Run discovery only on versions supporting it.

### Initial Observations

The [pilot records] retain anonymous outcomes.  The baseline wheel came from revision
`113e197233ddf0958ad388f2176e7ee5d2bf18c1`, before the introspection feature.  The candidate was a
local v0.11.0 build based on `585ea42`.  Both ran offline on macOS arm64 with CPython 3.13.15.

| Audience or control | Wheel | Task set | Completed / assigned | Corrections |
| --- | --- | --- | ---: | ---: |
| Human, unaided recall | 0.10.0 | Validation only | 0 / 1 | No command submitted |
| AI agent, prior exposure | 0.10.0 | Common | 4 / 4 | 0 |
| AI agent, prior exposure | 0.11.0 | Discovery | 4 / 4 | 0 |
| Scripted text control | 0.10.0 | Text | 3 / 3 | Fixed commands |
| Scripted JSON control | 0.10.0 | Common | 4 / 4 | Fixed commands |
| Scripted control | 0.11.0 | All | 11 / 11 | Fixed commands |

The single human response was an abstention recorded as `skip` before showing the answer.  There was
no human execution time or incorrect command.  That recall gap prompted the addition of adjacent
check and prove examples in the opening help screen.  The agent that implemented the runner knew the
tasks and scoring rules.  These are feasibility checks with different exposure and task counts.
They cannot rank audiences or establish an improvement between versions.  The scripted controls
measure software behavior only.

The participant reports retain the pilot runner hash.  The distributed runner subsequently added
explicit UTF-8 subprocess output, a type annotation, and an exact-line check for the text verdict.
The scripted records use the final runner on both wheels.  Keep the runner version fixed within each
comparison.

### Running a Trial

Build each revision separately and install its wheel and locked dependencies in a clean virtual
environment.  Invoke the same copy of the runner with each environment's Python outside the source
tree.  The script uses isolated Python processes, temporary files, and no remote model calls.  In
the following examples, set `PY` to the installed environment's Python and `RUNNER` to the absolute
path of `tools/benchmark_audiences.py` from the candidate checkout.

```sh
"$PY" -I "$RUNNER" --mode scripted --suite common > control.json
"$PY" -I "$RUNNER" --mode human --suite common --condition unaided > human.json
"$PY" -I "$RUNNER" --mode agent --suite common --condition guided > agent.json
```

Use `--suite text`, `--suite discovery`, or `--task validate` for a narrower trial.  For a guided
trial, let the participant read the installed guide before answering.  For an unaided trial,
withhold hints, answers, and previous trials.  Record prior exposure explicitly.  Present the same
prompts in both groups.  The operator supplies an agent's replies through standard input.

Enter one command per line, including `model`, or enter `skip`.  Prompts and feedback go to standard
error.  The runner accepts a fixed set of read-only command forms.  It never passes replies to a
shell.  An answer outside that set is a protocol rejection and may still be valid MODEL syntax.
Review those cases before interpreting the scores.

The report retains up to three attempts per task and counts each resubmission as one correction.  A
skipped task remains in the assigned count.  Inspect the attempt list to distinguish silence from a
failed command.  Process time includes interpreter startup and excludes answer composition.
Terminal elapsed time includes operator delay.  Piped replies have no participant timing.  A fresh
process does not guarantee a cold filesystem cache.  The runner does not estimate token counts.

For a follow-up, assign independent participants to equivalent tasks with and without the guide.
Keep model versions, tokenizers, settings, and task order with the run metadata.  Review
first-attempt success, correction counts, abstentions, and failed proof acceptance separately.

## Limits

Peak traced allocations exclude untracked native solver memory and process overhead.  These small
examples cannot establish production throughput or statistical significance.  Use
`model db benchmark --nodes 12 --repeat 3` for the separate database workload.

[pilot records]: ../../spec/benchmark-audiences.json
[recorded comparison]: ../../spec/benchmark-sdk.json
[audience runner]: ../../tools/benchmark_audiences.py
[runner]: ../../tools/benchmark_sdk.py
