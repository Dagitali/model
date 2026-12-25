"""
:mod:`modellang_core.computer_science` module.

Replay finite integer searches and expose their contract checks as facts.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, Self

from .commands import run_report
from .kernel import require
from .logic import ID, Program
from .syntax import Node

if TYPE_CHECKING:
    from .modules import Module

# SECTION: CONSTANTS


STANDARD = Path(__file__).resolve().parent / 'stdlib' / 'computer_science.model'
INTEGER = r'[+-]?[0-9]+'


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def integers(
    text: str,
) -> tuple[int, ...]:
    """
    Read a sequence of integers in input order.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    tuple
        Integer elements in array order.
    """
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


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Run:
    """
    Record a finite search, its trace and its verified outcome.

    Attributes
    ----------
    algorithm : str
        Search algorithm used for this run.
    array : str
        Name of the input array.
    target : int
        Integer sought in the array.
    steps : tuple
        Recorded search operations in execution order.
    result : int or None
        Matching index, or None when the search found no match.
    bound : int
        Upper bound on the number of search steps.
    supplied : bool
        Whether the source supplied a trace to verify.
    """

    algorithm: str
    array: str
    target: int
    steps: tuple
    result: int | None
    bound: int
    supplied: bool

    def summary(self: Self) -> str:
        """
        Summarize the algorithm, target and outcome.

        Returns
        -------
        str
            Algorithm, target and search outcome.
        """
        outcome = 'absent' if self.result is None else f'index {self.result}'
        return f'{self.algorithm} for {self.target} in {self.array} — {outcome} · {len(self.steps)}/{self.bound} probes · {'checked' if self.supplied else 'generated'} trace'

    def trace(self: Self) -> str:
        """
        Render the sequence of search steps.

        Returns
        -------
        str
            One formatted entry per step.
        """
        lines = [self.summary()]
        for i, (lo, hi, mid, value) in enumerate(self.steps, 1):
            op = '=' if value == self.target else '<' if value < self.target else '>'
            lines.append(
                f'{i}. [{lo}, {hi}) · {self.array}[{mid}] = {value} {op} {self.target}',
            )
        return '\n'.join(lines)


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def search(
    values: Sequence[int],
    target: int,
    algorithm: str,
    array: str,
    trace: tuple[int, ...] | None = None,
    expect: str | None = None,
) -> Run:
    """
    Replay the search and verify its expected trace and outcome.

    Parameters
    ----------
    values : sequence
        Integer array in the supplied order.
    target : int
        Value sought in the input array.
    algorithm : str
        Name of the search procedure.
    array : str
        Identifier of the array being searched.
    trace : object, optional
        Intermediate steps used to explain or check the result.
    expect : object, optional
        Expected search outcome.

    Returns
    -------
    Run
        Verified trace, result and step bound.
    """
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
    module: Module,
    block: Node,
) -> dict[str, Run]:
    """
    Compile named searches and their contract facts.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    block : Node
        Source declaration that supports the generated facts.

    Returns
    -------
    dict
        Search records keyed by their declaration names.
    """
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
        sorted_input = all(a <= b for a, b in pairwise(values))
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
    args: list[str],
    program: Program,
) -> str:
    """
    Display a search summary or a step trace.

    Parameters
    ----------
    args : sequence
        Operands in the order supplied by the caller.
    program : Program
        Parsed ontology, facts, rules and commands.

    Returns
    -------
    str
        Requested trace or summary text.
    """
    runs = getattr(program[1], 'search_runs', {})
    require(runs, 'load a file with computer_science searches')
    if args == ['report']:
        return '\n'.join(k + ' — ' + v.summary() for k, v in runs.items())
    require(len(args) == 2 and args[0] == 'trace', 'expected report or trace NAME')
    require(args[1] in runs, 'unknown search ' + args[1])
    return runs[args[1]].trace()


def command(
    argv: list[str],
) -> int:
    """
    Run the computer_science command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    from .validation import checked_file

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
    return run_report(
        parser,
        argv,
        lambda args: evaluate(
            ['trace', args.name] if args.op == 'trace' else ['report'],
            checked_file(args.file),
        ),
    )


# !SECTION
