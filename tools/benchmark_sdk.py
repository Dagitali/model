"""
:mod:`tools.benchmark_sdk` module.

Measure validated SDK operations in the current process.

Notes
-----
Run the benchmark against an installed MODEL wheel.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import time
from importlib.metadata import version
from pathlib import Path
from typing import Any, Literal

from modellang_core import v1
from modellang_core.contracts import Operation

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]


# !SECTION


# SECTION: FUNCTIONS


def measure(
    repeats: int,
) -> dict[str, Any]:
    """
    Measure SDK operations and collect validated timing results.

    Parameters
    ----------
    repeats : int
        Number of benchmark repetitions.

    Returns
    -------
    dict
        Package metadata, execution settings and measured timings.

    Raises
    ------
    RuntimeError
        If an operation returns an unexpected result.
    """
    tests: list[
        tuple[str, str, Operation, str, Literal['status', 'value', 'rows'], object]
    ] = [
        (
            'logic',
            'negation',
            'prove',
            'Tile is_a NonCircularSquare',
            'status',
            'PROVED',
        ),
        (
            'selection',
            'negation',
            'select',
            '?x where ?x is_a Square',
            'rows',
            [['Tile']],
        ),
        ('modal', 'modal/agents', 'prove', 'Alice knows Raining', 'status', 'PROVED'),
        ('fuzzy', 'math/fuzzy', 'evaluate', 'degree(Warm, 24)', 'value', '3/5'),
        (
            'causal',
            'probability/causal',
            'evaluate',
            'effect(Shop, Promotion on Sale)',
            'value',
            '1/5',
        ),
        (
            'information',
            'probability/information',
            'evaluate',
            'entropy(Y)',
            'value',
            '3/2',
        ),
        (
            'combined',
            'reasoning',
            'prove',
            'entropy(Sunny) = 2 * probability(Sunny)',
            'status',
            'PROVED',
        ),
    ]
    results = {}
    for label, name, op, expr, key, want in tests:
        source = (ROOT / 'examples' / (name + '.model')).read_text(encoding='utf8')
        samples = []
        for i in range(repeats + 1):
            start = time.perf_counter_ns()
            result = v1.infer(op, expr, source=source)
            elapsed = (time.perf_counter_ns() - start) / 1e6
            if result[key] != want:
                raise RuntimeError(f'{label} returned {result[key]}')
            if i:
                samples.append(elapsed)
        results[label] = {
            'median_ms': statistics.median(samples),
            'samples_ms': samples,
        }
    return dict(
        package=version('modellang-core'),
        python=platform.python_version(),
        system=platform.system(),
        machine=platform.machine(),
        repeats=repeats,
        results=results,
    )


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description=(
            'Measure validated in-process SDK operations. Use an installed MODEL wheel.'
        ),
    )
    parser.add_argument('--repeats', type=int, default=15)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('positive repeats required')
    print(json.dumps(measure(args.repeats), indent=2))


# !SECTION
