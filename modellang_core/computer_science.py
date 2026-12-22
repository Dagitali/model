"""Replay finite integer searches and expose their contract checks as facts."""

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from .kernel import require
from .logic import ID

STANDARD = Path(__file__).resolve().parent / 'stdlib' / 'computer_science.model'
INTEGER = r'[+-]?[0-9]+'


def integers(
    text,
):
    require(text.startswith('[') and text.endswith(']'), 'expected a bracketed list')
    body = text[1:-1].strip()
    if not body:
        return ()
    items = [s.strip() for s in body.split(',')]
    require(
        all(re.fullmatch(INTEGER, s) for s in items),
        'expected comma-separated integers',
    )
    return tuple(map(int, items))


@dataclass(frozen=True)
class Run:
    algorithm: str
    array: str
    target: int
    steps: tuple
    result: int | None
    bound: int
    supplied: bool

    def summary(self):
        outcome = 'absent' if self.result is None else f'index {self.result}'
        return f'{self.algorithm} for {self.target} in {self.array} — {outcome} · {len(self.steps)}/{self.bound} probes · {'checked' if self.supplied else 'generated'} trace'

    def trace(self):
        lines = [self.summary()]
        for i, (lo, hi, mid, value) in enumerate(self.steps, 1):
            op = '=' if value == self.target else '<' if value < self.target else '>'
            lines.append(
                f'{i}. [{lo}, {hi}) · {self.array}[{mid}] = {value} {op} {self.target}',
            )
        return '\n'.join(lines)


def search(
    values,
    target,
    algorithm,
    array,
    trace=None,
    expect=None,
):
    binary = algorithm == 'BinarySearch'
    require(binary or algorithm == 'LinearSearch', 'unknown search algorithm')
    n = len(values)
    if binary:
        for i in range(1, n):
            require(
                values[i - 1] <= values[i],
                f'BinarySearch requires nondecreasing input. {array}[{i - 1}] > {array}[{i}]',
            )
    bound = n.bit_length() if binary else n
    lo, hi = 0, n
    steps = []
    result = None
    while lo < hi:
        mid = (lo + hi) // 2 if binary else lo
        i = len(steps)
        if trace is not None:
            require(
                i < len(trace),
                f'trace ends before probe {i + 1}, expected index {mid}',
            )
            require(
                trace[i] == mid,
                f'probe {i + 1} expected index {mid}, got {trace[i]}',
            )
        value = values[mid]
        steps.append((lo, hi, mid, value))
        if value == target:
            result = mid
            break
        if binary and value > target:
            hi = mid
        else:
            lo = mid + 1
    require(
        trace is None or len(trace) == len(steps),
        f'unexpected probe {len(steps) + 1} after termination',
    )
    require(len(steps) <= bound, 'probe bound exceeded')
    require(
        target not in values if result is None else values[result] == target,
        'postcondition failed',
    )
    if expect is not None:
        require(
            re.fullmatch(r'absent|index (?:0|[1-9][0-9]*)', expect),
            'expected absent or index N',
        )
        actual = 'absent' if result is None else f'index {result}'
        require(actual == expect, f'expected {expect}, got {actual}')
    return Run(algorithm, array, target, tuple(steps), result, bound, trace is not None)


def read_block(
    module,
    block,
):
    alias = next((k for k, v in module.imports.items() if v.path == STANDARD), None)
    block.check(
        alias,
        'computer_science requires a direct import of std.computer_science',
    )
    prefix = alias + '.'
    parts = {k: n for k, _, n in block.mapping()}
    block.check(
        'arrays' in parts and parts.keys() <= {'arrays', 'searches'},
        'expected arrays and optional searches',
    )
    arrays = {}
    runs = {}
    facts = module.program[1]
    for name, text, row in parts['arrays'].mapping():
        row.check(re.fullmatch(ID, name), 'expected array name')
        try:
            values = integers(text)
        except ValueError as exc:
            row.check(False, str(exc))
        arrays[name] = values
        sorted_input = all(a <= b for a, b in zip(values, values[1:], strict=False))
        label = f'computer_science line {row.line}'
        facts['isa', name, prefix + 'Array'] = label
        facts[prefix + 'length', name, str(len(values))] = label
        facts['isa' if sorted_input else '¬isa', name, prefix + 'SortedArray'] = label
    if 'searches' not in parts:
        return runs
    for name, _, row in parts['searches'].mapping():
        row.check(
            re.fullmatch(ID, name) and name not in arrays,
            'expected distinct search name',
        )
        fields = {k: (v, n) for k, v, n in row.mapping()}
        row.check(
            'find' in fields and fields.keys() <= {'find', 'trace', 'expect'},
            'expected find and optional trace and expect',
        )
        text, source = fields['find']
        m = re.fullmatch(
            rf'({INTEGER}) in ({ID}) using (BinarySearch|LinearSearch)',
            text,
        )
        source.check(m, 'expected INTEGER in ARRAY using BinarySearch or LinearSearch')
        number, array, algorithm = m.groups()
        source.check(array in arrays, 'unknown array ' + array)
        trace = None
        if 'trace' in fields:
            try:
                trace = integers(fields['trace'][0])
            except ValueError as exc:
                fields['trace'][1].check(False, str(exc))
        expect = fields.get('expect', (None, None))[0]
        if 'expect' in fields:
            fields['expect'][1].check(expect, 'expected absent or index N')
        try:
            run = search(arrays[array], int(number), algorithm, array, trace, expect)
        except ValueError as exc:
            row.check(False, str(exc))
        runs[name] = run
        label = f'computer_science line {row.line}'
        facts[prefix + 'uses', name, prefix + algorithm] = label
        facts[prefix + 'input', name, array] = label
        facts[prefix + 'probes', name, str(len(run.steps))] = label
        facts[prefix + 'probe_limit', name, str(run.bound)] = label
        if run.result is not None:
            facts[prefix + 'result_index', name, str(run.result)] = label
        facts['isa', name, prefix + ('Absent' if run.result is None else 'Found')] = (
            label
        )
        for condition in ('ValidTrace', 'Postcondition', 'ProbeBound'):
            facts[prefix + 'satisfies', name, prefix + condition] = (
                label + ' ' + condition
            )
    return runs


def evaluate(
    args,
    program,
):
    runs = getattr(program[1], 'search_runs', {})
    require(runs, 'load a file with computer_science searches')
    if args == ['report']:
        return '\n'.join(k + ' — ' + v.summary() for k, v in runs.items())
    require(len(args) == 2 and args[0] == 'trace', 'expected report or trace NAME')
    require(args[1] in runs, 'unknown search ' + args[1])
    return runs[args[1]].trace()


def command(
    argv,
):
    from .certificates import checked

    parser = argparse.ArgumentParser(
        prog='model computer-science',
        description='Check finite binary and linear search traces.',
    )
    sub = parser.add_subparsers(dest='op', required=True)
    for op, desc in (
        ('report', 'show results and probe bounds'),
        ('trace', 'show the interval and index for every probe'),
    ):
        p = sub.add_parser(op, help=desc, description=desc)
        p.add_argument('file', type=Path)
        if op == 'trace':
            p.add_argument('name')
    try:
        args = parser.parse_args(argv)
        program = checked(args.file.read_text(encoding='utf8'), args.file)
        print(
            evaluate(
                ['trace', args.name] if args.op == 'trace' else ['report'],
                program,
            ),
        )
    except SystemExit as exc:
        return exc.code
    except (ValueError, OSError, RecursionError) as exc:
        print(f'model computer-science: {exc}', file=sys.stderr)
        return 2
    return 0
