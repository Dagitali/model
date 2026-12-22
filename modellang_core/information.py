"""Shannon information from finite distributions or weighted Boolean events."""

import argparse
import re
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

from .logic import ID
from .modal import require

MEASURES = (
    'entropy',
    'joint_entropy',
    'conditional_entropy',
    'mutual_information',
    'information_gain',
)


def collect(
    block,
    data,
):
    from .probability import number

    pairs = data['pairs'] = {}
    for name, _, node in block.mapping():
        entries = list(node.mapping())
        node.check(
            re.fullmatch(ID, name) and len(entries) == 1,
            'expected one named joint distribution',
        )
        header, _, table = entries[0]
        match = re.fullmatch(
            rf'distribution\[(\d+)\]\{{({ID}),({ID}),probability\}}',
            header,
        )
        table.check(
            match and int(match[1]) == len(table.children) > 0,
            'expected distribution[N]{X,Y,probability} with N rows',
        )
        a, b = match[2], match[3]
        node.check(
            a != b and all(k not in data['variables'] for k in (a, b)),
            'joint variables require distinct unused names',
        )
        rows = {}
        left, right = defaultdict(F), defaultdict(F)
        for row in table.children:
            cols = row.leaf().split(',')
            row.check(len(cols) == 3, 'expected two numeric outcomes and a probability')
            x, y, p = (number(c.strip(), i == 2) for i, c in enumerate(cols))
            row.check((x, y) not in rows, 'duplicate joint outcome')
            rows[x, y] = p
            left[x] += p
            right[y] += p
        table.check(sum(rows.values()) == 1, 'joint probabilities must sum to 1')
        pairs[name] = dict(
            names=[a, b],
            rows=[[str(x), str(y), str(p)] for (x, y), p in rows.items()],
        )
        for key, dist in ((a, left), (b, right)):
            data['variables'][key] = {str(x): str(p) for x, p in dist.items()}


def entropy(
    masses,
):
    from sympy import S, log

    def bits(
        n,
    ):
        power = (n & -n).bit_length() - 1
        return power + log(n >> power) / log(2)

    return sum(
        (p * (bits(p.denominator) - bits(p.numerator)) for p in masses if p),
        S.Zero,
    ).expand()


def evaluate(
    engine,
    fn,
    arg,
):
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
        masses = [F(v) for v in variables[a].values()]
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
        require(pair, 'a shared joint distribution is required')
        masses = [F(row[2]) for row in pair['rows']]
        x, y = (entropy(map(F, variables[k].values())) for k in (a, b))
        # Exact independence avoids uncancelled logarithms for non-dyadic tables.
        left, right = (variables[key] for key in pair['names'])
        independent = all(F(p) == F(left[i]) * F(right[j]) for i, j, p in pair['rows'])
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
    x,
    op,
    y,
):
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
    value,
):
    return 'bit' if str(value) == '1' else 'bits'


def describe(
    program,
    args,
):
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
        left, sep, right = ' '.join(args[1:]).partition(' ' + link + ' ')
        require(sep, f'expected X {link} Y')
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
    argv,
):
    from .certificates import checked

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
    try:
        args = parser.parse_args(argv)
        print(
            describe(
                checked(args.file.read_text(encoding='utf8'), args.file),
                [args.op, *getattr(args, 'terms', [])],
            ),
        )
    except SystemExit as exc:
        return exc.code
    except (ValueError, OSError, RecursionError) as exc:
        print(f'model information: {exc}', file=sys.stderr)
        return 2
    return 0
