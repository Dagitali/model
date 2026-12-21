"""
Measure validated in-process SDK operations. Use an installed MODEL wheel.
"""

import argparse
import json
import platform
import statistics
import time
from importlib.metadata import version
from pathlib import Path

from modellang_core import v1

ROOT = Path(__file__).resolve().parents[1]


def measure(
    repeats,
):
    tests = [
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=15)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('positive repeats required')
    print(json.dumps(measure(args.repeats), indent=2))
