"""
:mod:`modellang_core.math.information` module.

Shannon information from finite distributions or weighted Boolean events.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TYPE_CHECKING

from ..commands import run_report
from ..kernel import require
from ..numeric_syntax import MEASURES as MEASURES
from ..numeric_syntax import split
from .distributions import Distribution
from .distributions import collect as collect
from .measures import compare as compare
from .measures import entropy as entropy
from .measures import evaluate as evaluate

if TYPE_CHECKING:
    import sympy as sp  # type: ignore[import-untyped]

    from ..logic.horn import Program

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the information command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    from ..language.validation import checked_file

    parser = argparse.ArgumentParser(
        prog='model information',
        description='Compute Shannon information in bits.',
    )
    subs = parser.add_subparsers(dest='op', required=True)
    for op, usage in [
        ('report', ''),
        ('entropy', 'X'),
        ('joint-entropy', 'X and Y'),
        ('conditional-entropy', 'X given Y'),
        ('mutual-information', 'X and Y'),
        ('information-gain', 'X from Y'),
    ]:
        sub = subs.add_parser(
            op,
            help=('FILE ' + usage).strip(),
            usage=f'%(prog)s FILE {usage}'.strip(),
        )
        sub.add_argument('file', type=Path)
        if usage:
            sub.add_argument('terms', nargs='+')
    return run_report(
        parser,
        argv,
        lambda args: describe(
            checked_file(args.file),
            [args.op, *getattr(args, 'terms', [])],
        ),
    )


def describe(
    program: Program,
    args: list[str],
) -> str:
    """
    Format the available measures or a requested calculation.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.
    args : list of str
        Operands in the order supplied by the caller.

    Returns
    -------
    str
        Formatted result with its unit.

    Raises
    ------
    ValueError
        If the measure, operands, or distribution are invalid.
    """
    schema = getattr(program[1], 'schema', {})
    require(schema.get('namespace'), 'load a probability model')
    e = Distribution.from_schema(schema, schema['namespace'])
    if args == ['report']:
        lines = [
            f'{k} = {item['value']} {unit(item['value'])}'
            for k, item in e.data['evaluations'].items()
            if any('measure' in t for t in item['trace'])
        ]
        return '\n'.join(lines) or 'No information evaluations.'
    require(
        args and args[0].replace('-', '_') in MEASURES,
        'expected report or an information measure',
    )
    fn = args[0].replace('-', '_')
    link = {
        'joint_entropy': 'and',
        'mutual_information': 'and',
        'conditional_entropy': 'given',
        'information_gain': 'from',
    }.get(fn)
    if link:
        if len(args) == 4 and args[2] == link:
            # Keep a shell-quoted event intact even when it contains "and".
            left, right = args[1], args[3]
        else:
            parts = split(' '.join(args[1:]), (f' {link} ',), first=True)
            if parts is None:
                raise ValueError(f'expected X {link} Y')
            left, _, right = parts
        arg = left + (' given ' if link in ('given', 'from') else ',') + right
    else:
        arg = ' '.join(args[1:])
    value = evaluate(e, fn, arg)
    return (
        f'{value} {unit(value)}'
        if value.is_Rational
        else f'{value} bits (≈ {value.evalf(12)})'
    )


def unit(
    value: sp.Expr | str,
) -> str:
    """
    Choose the singular or plural unit for a bit count.

    Parameters
    ----------
    value : sympy.Expr or str
        Exact value or its rendered form.

    Returns
    -------
    str
        Singular or plural bit label.
    """
    return 'bit' if str(value) == '1' else 'bits'


# !SECTION
