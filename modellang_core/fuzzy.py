"""
:mod:`modellang_core.fuzzy` module.

Exact fuzzy membership, set operations and inclusive alpha cuts.
"""

from __future__ import annotations

import argparse
import re
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from typing import Any

from .commands import run_report
from .contracts import Evaluation
from .kernel import require
from .logic import ID, Program
from .probability import NUMBER, OPS, number, split
from .probability import relevant as probabilistic
from .syntax import Node

# SECTION: CONSTANTS


SHAPES = {'triangle': 3, 'trapezoid': 4, 'rising': 2, 'falling': 2}
OPERATORS = {'not', 'and', 'or'}
METHOD = 'exact fuzzy membership'


# !SECTION


# SECTION: FUNCTIONS


def relevant(
    text: str,
) -> bool:
    """
    Detect a fuzzy membership query.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    bool
        Whether the expression refers to membership degrees.
    """
    return bool(re.search(r'\bdegree\(', text))


def grade(
    text: str,
) -> Fraction:
    """
    Parse a membership grade in the closed unit interval.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    Fraction
        Exact grade between zero and one.

    Raises
    ------
    ValueError
        If the grade falls outside the closed unit interval.
    """
    value = number(text)
    require(0 <= value <= 1, 'membership degree must be in [0, 1]')
    return value


def definitions(
    block: Node,
) -> dict[str, dict[str, Any]]:
    """
    Compile named membership functions and explicit sets.

    Parameters
    ----------
    block : Node
        Root of the indented declarations to read.

    Returns
    -------
    dict
        Set definitions indexed by name.
    """
    sets = {}
    for name, value, row in block.mapping():
        row.check(
            re.fullmatch(ID, name) and name not in OPERATORS,
            'invalid fuzzy set name ' + name,
        )
        if not value:
            values = {}
            for item, text, line in row.mapping():
                line.check(
                    re.fullmatch(ID, item) and text,
                    'expected a member identifier and degree',
                )
                try:
                    values[item] = str(grade(text))
                except ValueError as exc:
                    line.check(False, str(exc))
            sets[name] = {'shape': 'table', 'members': values}
            continue
        m = re.fullmatch(rf'({ID})\(([^()]+)\)', value)
        row.check(
            m and m[1] in SHAPES,
            'expected triangle, trapezoid, rising or falling',
        )
        try:
            points = [number(s.strip()) for s in m[2].split(',')]
        except ValueError as exc:
            row.check(False, str(exc))
        row.check(
            len(points) == SHAPES[m[1]] and all(a < b for a, b in pairwise(points)),
            'expected strictly increasing breakpoints for ' + m[1],
        )
        sets[name] = {'shape': m[1], 'points': list(map(str, points))}
    return sets


def membership(
    spec: dict[str, Any],
    item: str,
) -> Fraction:
    """
    Evaluate the membership of a single item.

    Parameters
    ----------
    spec : dict
        Shape parameters or explicit membership table.
    item : str
        Member label or numeric input text.

    Returns
    -------
    Fraction
        Membership grade for the given item.
    """
    shape = spec['shape']
    if shape == 'table':
        require(item in spec['members'], 'unlisted fuzzy member ' + item)
        return Fraction(spec['members'][item])
    x = number(item)
    p = list(map(Fraction, spec['points']))

    def ramp(
        a: Fraction,
        b: Fraction,
    ) -> Fraction:
        """
        Interpolate a linear ramp and clamp it to the unit interval.

        Parameters
        ----------
        a : Fraction
            Lower endpoint of the ramp.
        b : Fraction
            Upper endpoint of the ramp.

        Returns
        -------
        Fraction
            Interpolated grade within the unit interval.
        """
        return max(Fraction(0), min(Fraction(1), (x - a) / (b - a)))

    if shape == 'falling':
        return 1 - ramp(*p)
    rise = ramp(p[0], p[1])
    if shape == 'rising':
        return rise
    return min(rise, 1 - ramp(p[-2], p[-1]))


def cut(
    spec: dict[str, Any],
    alpha: Fraction,
) -> str:
    """
    Format the inclusive alpha cut of a fuzzy set.

    Parameters
    ----------
    spec : dict
        Shape parameters or explicit membership table.
    alpha : Fraction
        Inclusive membership threshold.

    Returns
    -------
    str
        Members or interval meeting the threshold.
    """
    if spec['shape'] == 'table':
        return (
            '['
            + ', '.join(
                sorted(k for k, v in spec['members'].items() if Fraction(v) >= alpha),
            )
            + ']'
        )
    if alpha == 0:
        return '(-∞, ∞)'
    p = list(map(Fraction, spec['points']))
    left = p[0] + alpha * (p[1] - p[0])
    right = p[-1] - alpha * (p[-1] - p[-2])
    if spec['shape'] == 'rising':
        return f'[{left}, ∞)'
    if spec['shape'] == 'falling':
        return f'(-∞, {right}]'
    return f'[{left}, {right}]'


def degree(
    sets: dict[str, dict[str, Any]],
    expr: str,
    item: str,
    trace: list[dict[str, str]],
) -> Fraction:
    """
    Evaluate a compound set expression and record its operations.

    Parameters
    ----------
    sets : dict
        Fuzzy sets indexed by name.
    expr : str
        Expression combining named fuzzy sets.
    item : str
        Member label or numeric input text.
    trace : list
        Calculation steps appended during evaluation.

    Returns
    -------
    Fraction
        Combined membership grade.
    """
    tokens = re.findall(rf'{ID}|[^\s]', expr)[::-1]

    def read(
        level: int = 0,
    ) -> Fraction:
        """
        Parse a membership expression at the requested precedence.

        Parameters
        ----------
        level : int, optional
            Nesting or precedence level.

        Returns
        -------
        Fraction
            Grade of the parsed subexpression.
        """
        require(tokens, 'incomplete fuzzy expression')
        token = tokens.pop()
        if token in ('not', '¬'):
            value = 1 - read(3)
            trace.append(dict(operator='not', value=str(value)))
        elif token == '(':
            value = read()
            require(tokens and tokens.pop() == ')', 'unclosed fuzzy expression')
        else:
            require(token in sets, 'unknown fuzzy set ' + token)
            value = membership(sets[token], item)
            trace.append(dict(set=token, argument=item, value=str(value)))
        while tokens:
            op = tokens[-1]
            prec = {'or': 1, '∨': 1, 'and': 2, '∧': 2}.get(op, 0)
            if prec <= level:
                break
            tokens.pop()
            other = read(prec)
            value = min(value, other) if prec == 2 else max(value, other)
            trace.append(dict(operator=op, value=str(value)))
        return value

    value = read()
    require(not tokens, 'unexpected token in fuzzy expression')
    return value


def result(
    sets: dict[str, object],
    text: str,
    proof: bool = False,
) -> Evaluation:
    """
    Record the outcome of a fuzzy query or assertion.

    Parameters
    ----------
    sets : dict[str, object]
        Fuzzy sets indexed by name.
    text : str
        Source text to interpret.
    proof : bool, optional
        Whether to check a claim instead of computing a value.

    Returns
    -------
    Evaluation
        Evaluation record with supporting details.
    """
    require(
        not probabilistic(text),
        'membership and probability require separate expressions',
    )
    trace = []

    def term(
        s: str,
    ) -> Fraction:
        """
        Resolve a numeric grade or membership expression.

        Parameters
        ----------
        s : str
            Source text to interpret.

        Returns
        -------
        Fraction
            Literal grade or evaluated membership.
        """
        m = re.fullmatch(r'degree\(([^,]+),\s*([^,()]+)\)', s)
        if m:
            return degree(sets, m[1], m[2].strip(), trace)
        return grade(s)

    record: Evaluation = dict(method=METHOD, expression=text, trace=trace)
    if proof:
        parts = split(text, ('>=', '<=', '!=', '≠', '≥', '≤', '=', '>', '<'))
        require(parts, 'expected a comparison of membership degrees')
        left, op, right = parts
        a, b = term(left), term(right)
        trace.append(dict(left=str(a), operator=op, right=str(b)))
        record['status'] = 'PROVED' if OPS[op](a, b) else 'REFUTED'
    else:
        record['value'] = str(term(text))
    return record


def collect(
    blocks: dict[str, Any],
) -> dict[str, Any]:
    """
    Collect fuzzy definitions and claims by name.

    Parameters
    ----------
    blocks : dict
        Source sections indexed by header.

    Returns
    -------
    dict
        Definitions, evaluations and proofs.
    """
    sets = definitions(blocks['fuzzy'])
    data = dict(sets=sets, evaluations={}, proofs=[])
    if 'evaluate' in blocks:
        for key, text, node in blocks['evaluate'].mapping():
            if relevant(text):
                node.check(re.fullmatch(ID, key), 'invalid fuzzy label')
                try:
                    data['evaluations'][key] = result(sets, text)
                except ValueError as exc:
                    node.check(False, str(exc))
    for claim in blocks.get('_fuzzy_proofs', []):
        data['proofs'].append(result(sets, claim, True))
    return data


def describe(
    program: Program,
    args: list[str],
) -> str:
    """
    Describe a fuzzy set or its threshold members.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules and commands.
    args : sequence
        Operands in the order supplied by the caller.

    Returns
    -------
    str
        Formatted members, grades or cuts.

    Raises
    ------
    ValueError
        If the operation or its arguments are unsupported.
    """
    schema = getattr(program[1], 'schema', {})
    data = schema.get('fuzzy', {}).get(schema.get('namespace'))
    require(data, 'load a file with a fuzzy block')
    sets = data['sets']
    if args == ['report']:
        rows = []
        for name, spec in sets.items():
            if spec['shape'] == 'table':
                desc = ', '.join(f'{k}={v}' for k, v in spec['members'].items())
            else:
                desc = spec['shape'] + '(' + ', '.join(spec['points']) + ')'
            rows.append(name + ' — ' + desc)
        rows.extend(
            f'{k} = {v['value']} [{METHOD}]' for k, v in data['evaluations'].items()
        )
        return '\n'.join(rows)
    if len(args) >= 4 and args[0] == 'degree' and args[-2] == 'at':
        return str(degree(sets, ' '.join(args[1:-2]), args[-1], []))
    if len(args) == 4 and args[0] == 'cut' and args[2] == 'at':
        require(args[1] in sets, 'unknown fuzzy set ' + args[1])
        return cut(sets[args[1]], grade(args[3]))
    raise ValueError('expected report, degree EXPRESSION at INPUT or cut SET at LEVEL')


def _render_command(
    args: argparse.Namespace,
) -> str:
    """
    Evaluate a membership expression or a cut at the given value.

    Parameters
    ----------
    args : argparse.Namespace
        Ontology path, operation and any expression or set operands.

    Returns
    -------
    str
        Formatted fuzzy result.
    """
    from .validation import checked_file

    program = checked_file(args.file)
    request = [args.op]
    if args.op != 'report':
        request.extend(
            [
                ' '.join(args.expression) if args.op == 'degree' else args.set,
                'at',
                args.value,
            ],
        )
    return describe(program, request)


def command(
    argv: list[str],
) -> int:
    """
    Run the fuzzy command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    parser = argparse.ArgumentParser(
        prog='model fuzzy',
        description='Inspect graded membership and inclusive alpha cuts.',
    )
    subs = parser.add_subparsers(dest='op', required=True)
    for op, desc in (
        ('report', 'show sets and calculated degrees'),
        ('degree', 'evaluate a set expression'),
        ('cut', 'find members with degree at least the level'),
    ):
        child = subs.add_parser(op, help=desc, description=desc)
        child.add_argument('file', type=Path)
        if op != 'report':
            if op == 'degree':
                child.add_argument('expression', nargs='+')
            else:
                child.add_argument('set')
            child.add_argument('link', choices=['at'], metavar='at')
            child.add_argument('value')
    # A signed fraction such as -1/2 looks like an option to argparse.
    if (
        argv
        and re.fullmatch(NUMBER, argv[-1])
        and argv[-1].startswith('-')
        and '--' not in argv
    ):
        argv = [*argv[:-1], '--', argv[-1]]
    return run_report(parser, argv, _render_command)


# !SECTION
