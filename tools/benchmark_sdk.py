"""
:mod:`tools.benchmark_sdk` module.

Measure validated SDK operations in the current process.

Notes
-----
Run the benchmark against an installed MODEL wheel.
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import platform
import statistics
import time
import tracemalloc
from collections.abc import Callable
from functools import partial
from importlib.metadata import distribution, version
from operator import itemgetter
from pathlib import Path
from typing import Any, Literal

from modellang_core import kernel, v1
from modellang_core.contracts import Operation
from modellang_core.ontology import STD

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]


# !SECTION


# SECTION: FUNCTIONS


def compare(
    pairs: list[tuple[Path, Path]],
) -> dict[str, Any]:
    """
    Compare matched processes and retain their original samples.

    Parameters
    ----------
    pairs : list of tuple
        Baseline and candidate report paths in run order.

    Returns
    -------
    dict
        Matched settings, raw measurements, and non-overlapping increases.

    Raises
    ------
    ValueError
        If runs differ in inputs, environment, or build within a group.
    """
    if len(pairs) < 2:
        raise ValueError('At least two pairs are required to estimate variation')
    report: dict[str, Any] = {}
    results: dict[str, Any] = {}
    for pair in pairs:
        for side, path in zip(('baseline', 'candidate'), pair, strict=True):
            run = json.loads(path.read_text(encoding='utf8'))
            cases = run.pop('results')
            build = {key: run.pop(key) for key in ('revision', 'package')}
            if build != report.setdefault(side, build):
                raise ValueError(f'Inconsistent {side} build in {path}')
            if not run['hash_seed'] or run['hash_seed'] == 'random':
                raise ValueError('Set a fixed PYTHONHASHSEED before measuring')
            if run != report.setdefault('settings', run) or list(cases) != list(
                results or cases,
            ):
                raise ValueError(f'Unmatched conditions in {path}')
            for label, case in cases.items():
                samples = {key: case.pop(key) for key in ('samples_ms', 'peak_bytes')}
                case.pop('median_ms')
                result = results.setdefault(
                    label,
                    {'workload': case, 'baseline': [], 'candidate': []},
                )
                if case != result['workload']:
                    raise ValueError(f'Changed workload {label} in {path}')
                result[side].append(samples)
    for result in results.values():
        for metric in ('samples_ms', 'peak_bytes'):
            base, candidate = (
                [statistics.median(sample[metric]) for sample in result[side]]
                for side in ('baseline', 'candidate')
            )
            result[metric] = {
                'baseline_medians': base,
                'candidate_medians': candidate,
                'change_percent': round(
                    100 * (statistics.median(candidate) / statistics.median(base) - 1),
                    2,
                ),
                'investigate': min(candidate) > max(base),
            }
    return report | {'results': results}


def measure(
    repeats: int,
    revision: str,
) -> dict[str, Any]:
    """
    Benchmark an installed wheel using fixed inputs and one warmup per case.

    Parameters
    ----------
    repeats : int
        Timed calls per operation.
    revision : str
        Source commit used to build the installed wheel.

    Returns
    -------
    dict
        Environment, input fingerprints, and validated samples.

    Raises
    ------
    RuntimeError
        If the checkout shadows the wheel or an answer changes.
    """
    package = distribution('modellang-core')
    installed = Path(str(package.locate_file('modellang_core/v1.py')))
    if not installed.is_file() or not installed.samefile(v1.__file__):
        raise RuntimeError('Install a non-editable MODEL wheel to benchmark it')
    inputs: dict[str, str] = {}
    results: dict[str, Any] = {}

    def read(
        path: Path,
    ) -> str:
        """
        Fingerprint the exact bytes used for this run.

        Parameters
        ----------
        path : Path
            Fixed example to load.

        Returns
        -------
        str
            UTF-8 input text.
        """
        data = path.read_bytes()
        inputs[path.relative_to(ROOT / 'examples').as_posix()] = hashlib.sha256(
            data,
        ).hexdigest()
        return data.decode('utf8')

    def record(
        label: str,
        name: str,
        call: Callable[[], Any],
        extract: Callable[[Any], object],
        expected: object,
    ) -> None:
        """
        Time calls without allocation tracing and sample memory separately.

        Parameters
        ----------
        label : str
            Unique workload name.
        name : str
            Relative example path.
        call : callable
            Prepared operation.
        extract : callable
            Select the observable result outside the measurement.
        expected : object
            Required answer for every call.
        """

        def validate(
            result: object,
        ) -> None:
            """
            Reject measurements of incorrect or incomplete operations.

            Parameters
            ----------
            result : object
                Returned value.

            Raises
            ------
            RuntimeError
                If the selected answer differs from the fixture.
            """
            if extract(result) != expected:
                raise RuntimeError(f'{label} returned {extract(result)!r}')

        validate(call())
        samples = []
        for _ in range(repeats):
            start = time.perf_counter_ns()
            result = call()
            samples.append((time.perf_counter_ns() - start) / 1e6)
            validate(result)
            del result
        peaks = []
        for _ in range(3):
            gc.collect()
            tracemalloc.start()
            try:
                result = call()
                peaks.append(tracemalloc.get_traced_memory()[1])
            finally:
                tracemalloc.stop()
            validate(result)
            del result
        results[label] = {
            'input': name,
            'median_ms': statistics.median(samples),
            'samples_ms': samples,
            'peak_bytes': peaks,
        }

    examples = ROOT / 'examples'
    source = read(examples / 'negation.model')
    record(
        'parse',
        'negation.model',
        partial(v1.parse, source),
        lambda p: (p[0], len(p[1]), len(p[2])),
        ('Shapes', 2, 2),
    )
    path = examples / 'math/category.model'
    library = STD / 'category.model'
    inputs['stdlib/category.model'] = hashlib.sha256(library.read_bytes()).hexdigest()
    record(
        'imports',
        'math/category.model',
        partial(v1.parse, read(path), path),
        lambda p: (
            p[0],
            len(p[1]),
            len(p[2]),
            ('isa', 'StdCategory.TotalComposition', 'StdCategory.Law') in p[1],
        ),
        ('Diagrams', 184, 6, True),
    )
    proof = 'proofs/squares.modelproof'
    document = json.loads(read(examples / proof))
    record(
        'verify',
        proof,
        partial(kernel.replay, document),
        lambda payload: [claim['name'] for claim in payload['claims']],
        ['Shapes.square_is_quadrilateral'],
    )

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
    for label, name, op, expr, key, want in tests:
        filename = name + '.model'
        source = read(examples / filename)
        record(
            label,
            filename,
            partial(v1.infer, op, expr, source=source),
            itemgetter(key),
            want,
        )
        results[label].update(operation=op, expression=expr)
    return dict(
        package=package.version,
        revision=revision,
        python=platform.python_version(),
        implementation=platform.python_implementation(),
        platform=platform.platform(),
        system=platform.system(),
        machine=platform.machine(),
        hash_seed=os.getenv('PYTHONHASHSEED'),
        dependencies={
            name: version(name)
            for name in ('z3-solver', 'sympy', 'rdflib', 'mpmath', 'pyparsing')
        },
        runner=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        inputs=inputs,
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
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--revision', help='Source commit of the installed wheel')
    mode.add_argument(
        '--pair',
        action='append',
        nargs=2,
        type=Path,
        metavar=('BASE', 'CANDIDATE'),
    )
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('positive repeats required')
    try:
        report = (
            compare(args.pair) if args.pair else measure(args.repeats, args.revision)
        )
    except (ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


# !SECTION
