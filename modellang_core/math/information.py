"""
:mod:`modellang_core.math.information` module.

Shannon information from finite distributions or weighted Boolean events.
"""

from __future__ import annotations

import argparse
import re
from collections import defaultdict
from collections.abc import Iterable
from fractions import Fraction
from pathlib import Path
from typing import TYPE_CHECKING

from ..commands import run_report
from ..kernel import require
from ..language.source import Node
from ..lexical import ID
from ..numeric_syntax import MEASURES as MEASURES
from ..numeric_syntax import split

if TYPE_CHECKING:
    import sympy as sp

    from ..logic.horn import Program
    from .probability import Engine, ProbabilityData

# SECTION: FUNCTIONS


def collect(
    block: Node,
    data: ProbabilityData,
) -> None:
    """
    Register finite distributions and information requests.

    Parameters
    ----------
    block : Node
        Root of the indented declarations to read.
    data : ProbabilityData
        Linked distributions to extend with the joint table and marginals.
    """
    from ..numeric_syntax import number

    pairs = data['pairs'] = {}
    for name, _, node in block.mapping():
        entries = list(node.mapping())
        node.check(
            re.fullmatch(ID, name) and len(entries) == 1,
            'expected one named joint distribution',
        )
        header, _, table = entries[0]
        match = re.fullmatch(
            rf'distribution\[([0-9]+)\]\{{({ID}),({ID}),probability\}}',
            header,
        )
        if not match or not table.children or int(match[1]) != len(table.children):
            table.fail('expected distribution[N]{X,Y,probability} with N rows')
        a, b = match[2], match[3]
        table.check(
            a != b and all(k not in data['variables'] for k in (a, b)),
            'joint variables require distinct unused names',
        )
        rows = {}
        left = defaultdict[Fraction, Fraction](Fraction)
        right = defaultdict[Fraction, Fraction](Fraction)
        for row in table.children:
            cols = row.leaf().split(',')
            row.check(len(cols) == 3, 'expected two numeric outcomes and a probability')
            with row.locate_errors():
                x, y, p = (number(c.strip(), i == 2) for i, c in enumerate(cols))
            row.check((x, y) not in rows, 'duplicate joint outcome')
            rows[x, y] = p
            left[x] += p
            right[y] += p
        total = sum(rows.values())
        if total != 1:
            table.fail(f'joint probabilities must sum to 1, found {total}')
        pairs[name] = dict(
            names=[a, b],
            rows=[[str(x), str(y), str(p)] for (x, y), p in rows.items()],
        )
        for key, dist in ((a, left), (b, right)):
            data['variables'][key] = {str(x): str(p) for x, p in dist.items()}


def entropy(
    masses: Iterable[Fraction],
) -> sp.Expr:
    """
    Compute entropy in bits from exact probability masses.

    Parameters
    ----------
    masses : sequence
        Probabilities of the possible outcomes.

    Returns
    -------
    sympy.Expr
        Entropy expressed in bits.
    """
    from sympy import S, log

    def bits(
        n: int,
    ) -> sp.Expr:
        """
        Express a base-two logarithm using its power-of-two factor.

        Parameters
        ----------
        n : int
            Positive integer whose logarithm is needed.

        Returns
        -------
        sympy.Expr
            Exact base-two logarithm.
        """
        power = (n & -n).bit_length() - 1
        return power + log(n >> power) / log(2)

    return sum(
        (p * (bits(p.denominator) - bits(p.numerator)) for p in masses if p),
        S.Zero,
    ).expand()


def evaluate(
    engine: Engine,
    fn: str,
    arg: str,
) -> sp.Expr:
    """
    Evaluate an information measure against the probability model.

    Parameters
    ----------
    engine : Engine
        Probability model for the requested measure.
    fn : str
        Name of the requested calculation.
    arg : str
        Argument following the operation name.

    Returns
    -------
    sympy.Expr
        Requested information quantity.

    Raises
    ------
    ValueError
        If the arguments lack a shared distribution or weighted events.
    """
    from .probability import event

    sep = ' given ' if fn in ('conditional_entropy', 'information_gain') else ','
    args = [s.strip() for s in arg.split(sep)]
    require(
        len(args) == (1 if fn == 'entropy' else 2) and all(args),
        f'expected {fn}(' + ('X' if fn == 'entropy' else 'X' + sep + 'Y') + ')',
    )
    a, b = args[0], args[-1]
    variables = engine.data['variables']
    if a == b and a in variables:
        masses = [Fraction(v) for v in variables[a].values()]
        x = y = joint = entropy(masses)
    elif a in variables or b in variables:
        pair = next(
            (
                t
                for t in engine.data.get('pairs', {}).values()
                if set(t['names']) == {a, b}
            ),
            None,
        )
        if pair is None:
            raise ValueError('a shared joint distribution is required')
        masses = [Fraction(row[2]) for row in pair['rows']]
        x, y = (entropy(map(Fraction, variables[k].values())) for k in (a, b))
        # Exact independence avoids uncancelled logarithms for non-dyadic tables.
        left, right = (variables[key] for key in pair['names'])
        independent = all(
            Fraction(p) == Fraction(left[i]) * Fraction(right[j])
            for i, j, p in pair['rows']
        )
        joint = x + y if independent else entropy(masses)
    else:
        require(engine.weights, 'expected a declared variable or weighted event')
        u, v = event(a), event(b)
        p, q = engine.mass(u), engine.mass(v)
        both = engine.mass(('∧', u, v))
        masses = [both, p - both, q - both, 1 - p - q + both]
        x, y = entropy([p, 1 - p]), entropy([q, 1 - q])
        joint = x + y if both == p * q else entropy(masses)
    engine.trace.append(
        dict(
            measure=fn,
            arguments=args,
            unit='bits',
            masses=list(map(str, masses)),
            hx=str(x),
            hy=str(y),
            hxy=str(joint),
        ),
    )
    return {
        'entropy': x,
        'joint_entropy': joint,
        'conditional_entropy': joint - y,
        'mutual_information': x + y - joint,
        'information_gain': x - (joint - y),
    }[fn].expand()


def compare(
    x: Fraction | sp.Expr,
    op: str,
    y: Fraction | sp.Expr,
) -> bool | None:
    """
    Compare two symbolic quantities when their order is known.

    Parameters
    ----------
    x : object
        Left operand or item under consideration.
    op : str
        Operation or operator to apply.
    y : object
        Right operand in the operation.

    Returns
    -------
    object
        Comparison outcome when decidable.
    """
    from sympy import sympify

    delta = (sympify(x) - y).expand()
    return {
        '=': delta.is_zero,
        '!=': delta.is_nonzero,
        '≠': delta.is_nonzero,
        '<': delta.is_negative,
        '>': delta.is_positive,
        '<=': delta.is_nonpositive,
        '≤': delta.is_nonpositive,
        '>=': delta.is_nonnegative,
        '≥': delta.is_nonnegative,
    }[op]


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
    from .probability import engine

    schema = getattr(program[1], 'schema', {})
    require(schema.get('namespace'), 'load a probability model')
    e = engine(schema, schema['namespace'])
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


# !SECTION
