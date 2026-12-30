<!--
computer-science.md
model/docs/tech

Copyright © 2026 Dagitali LLC.  All rights reserved.

Search traces and their verification.

Maintainer Notes
- Keep trace steps consistent with the example search order.
-->

# Checking Search Traces

- [Trace a Binary Search](#trace-a-binary-search)
- [Inspect the Search](#inspect-the-search)
- [Write a Contract](#write-a-contract)
- [What the Proof Covers](#what-the-proof-covers)

## Trace a Binary Search

How can two probes find 13 in seven values?  Start with the entire array and inspect index 3.  The
value there is 7.  Since the array is nondecreasing, every index through 3 can be discarded.  The
remaining interval starts at 4 and ends before 7.  Its midpoint is 5, where the value is 13.

```model
ontology: SearchExample
version: 1
imports:
  cs: std.computer_science
computer_science:
  arrays:
    Primes: [2, 3, 5, 7, 11, 13, 17]
  searches:
    Lookup:
      find: 13 in Primes using BinarySearch
      trace: [3, 5]
      expect: index 5
prove:
  - Lookup is_a cs.VerifiedRun
  - Lookup has_a cs.result_index 5
  - Lookup has_a cs.probes 2
  - Lookup has_a cs.probe_limit 3
```

## Inspect the Search

Python callers can import `search` from `modellang_core.tech.computer_science`.  The command remains
`model computer-science`, and MODEL files still import `std.computer_science`.

Use the [complete example] from the extracted project root.

```sh
model computer-science --help
model computer-science report examples/sciences/computer_science.model
model computer-science trace examples/sciences/computer_science.model Lookup
model prove examples/sciences/computer_science.model
```

Type `model` to open the REPL.  Enter `:help computer-science` or try these commands.

```text
:load examples/sciences/computer_science.model
:computer-science trace Missing
:ask Missing is_a cs.Absent
:ask Missing is_a cs.VerifiedRun
```

The missing target is 4.  Each row shows the interval immediately before the probe.  The upper
endpoint is excluded.

| Interval | Index | Value | Next interval |
| --- | ---: | ---: | --- |
| [0, 7) | 3 | 7 | [0, 3) |
| [0, 3) | 1 | 3 | [2, 3) |
| [2, 3) | 2 | 5 | [2, 2) |

The last interval is empty.  MODEL also checks absence against the original array.

## Write a Contract

Declare each array once.  Values can be negative or repeated.  An empty array uses `[]`.  Each
search names a target, an array, and an algorithm.

- `find` is required.  Binary search checks for the first adjacent inversion before probing.  Linear
  search accepts any order.
- `trace` lists zero-based indices.  Omitting it requests a generated trace.  Supplying `[]` asserts
  that no probes occur.  MODEL rejects a wrong, missing, or extra probe.  To see the diagnostic,
  change `[3, 5]` to `[3, 4]` in a copy of the example.
- `expect` asserts `index N` or `absent`.  When omitted, the checker still verifies that a returned
  index contains the target or that the target is absent.
- Binary search starts with `[0, n)`, probes `floor((lo + hi) / 2)`, and updates `lo` to `mid + 1`
  or `hi` to `mid`.  It stops on equality.  On duplicates this may return any matching index
  selected by the midpoint policy.  Linear search returns the leftmost match.

## What the Proof Covers

| Algorithm | Input requirement | Maximum probes | Worst-case probe growth |
| --- | --- | ---: | --- |
| BinarySearch | Nondecreasing values | ⌈log₂(n + 1)⌉ | O(log n) |
| LinearSearch | Integer array | n | O(n) |

Both use zero probes for empty input.  A probe is one inspected array position.  Sortedness
validation and the independent absence check can each scan the entire array.  The table counts
search probes only.  The checker stores a trace for display.

The [standard ontology] classifies algorithms, arrays, stacks, queues, trees, and graphs.  It
retains MergeSort and CountingSort as classification examples.  Executable trace checking covers
binary and linear search on finite integer arrays.

The compiler records `length`, `probes`, `probe_limit`, and a `result_index` for a hit.  It emits
`Found` or `Absent` and checks `ValidTrace`, `Postcondition`, and `ProbeBound`.  The ontology
derives `Precondition` from the algorithm and array facts and combines all four conditions to derive
`VerifiedRun`.

A certificate replays logical deductions from the embedded premises.  Regenerate it from the source
to rerun the numerical checks.  The claim applies to the supplied input and trace.  A universal
correctness theorem for arbitrary search implementations would require a separate proof.

[REPL session] · [Proof guide] · [Roadmap]

[Roadmap]: ../../ROADMAP.md
[REPL session]: ../../examples/repl/computer_science.repl
[complete example]: ../../examples/sciences/computer_science.model
[standard ontology]: ../../modellang_core/stdlib/computer_science.model
[Proof guide]: ../logic/proofs.md
