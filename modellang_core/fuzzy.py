"""Exact fuzzy membership, set operations and inclusive alpha cuts."""

import argparse
import re
import sys
from fractions import Fraction as F
from pathlib import Path

from .contracts import Evaluation
from .kernel import require
from .logic import ID
from .probability import NUMBER, OPS, number, split
from .probability import relevant as probabilistic

SHAPES = {'triangle': 3, 'trapezoid': 4, 'rising': 2, 'falling': 2}
OPERATORS = {'not', 'and', 'or'}
METHOD = 'exact fuzzy membership'


def relevant(
    text: str,
) -> bool:
    return bool(re.search(r'\bdegree\(', text))


def grade(
    text,
):
    value = number(text)
    require(0 <= value <= 1, 'membership degree must be in [0, 1]')
    return value


def definitions(
    block,
):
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
            len(points) == SHAPES[m[1]]
            and all(a < b for a, b in zip(points, points[1:], strict=False)),
            'expected strictly increasing breakpoints for ' + m[1],
        )
        sets[name] = {'shape': m[1], 'points': list(map(str, points))}
    return sets


def membership(
    spec,
    item,
):
    shape = spec['shape']
    if shape == 'table':
        require(item in spec['members'], 'unlisted fuzzy member ' + item)
        return F(spec['members'][item])
    x = number(item)
    p = list(map(F, spec['points']))

    def ramp(
        a,
        b,
    ):
        return max(F(0), min(F(1), (x - a) / (b - a)))

    if shape == 'falling':
        return 1 - ramp(*p)
    rise = ramp(p[0], p[1])
    if shape == 'rising':
        return rise
    return min(rise, 1 - ramp(p[-2], p[-1]))


def cut(
    spec,
    alpha,
):
    """Closed superlevel set on the declared domain, including degree zero."""
    if spec['shape'] == 'table':
        return (
            '['
            + ', '.join(sorted(k for k, v in spec['members'].items() if F(v) >= alpha))
            + ']'
        )
    if alpha == 0:
        return '(-∞, ∞)'
    p = list(map(F, spec['points']))
    left = p[0] + alpha * (p[1] - p[0])
    right = p[-1] - alpha * (p[-1] - p[-2])
    if spec['shape'] == 'rising':
        return f'[{left}, ∞)'
    if spec['shape'] == 'falling':
        return f'(-∞, {right}]'
    return f'[{left}, {right}]'


def degree(
    sets,
    expr,
    item,
    trace,
):
    tokens = re.findall(rf'{ID}|[^\s]', expr)[::-1]

    def read(
        level=0,
    ):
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
    require(
        not probabilistic(text),
        'membership and probability require separate expressions',
    )
    trace = []

    def term(
        s,
    ):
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
    blocks,
):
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
    program,
    args,
):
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


def command(
    argv,
):
    from .certificates import checked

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
    try:
        # A signed fraction such as -1/2 looks like an option to argparse.
        if (
            argv
            and re.fullmatch(NUMBER, argv[-1])
            and argv[-1].startswith('-')
            and '--' not in argv
        ):
            argv = [*argv[:-1], '--', argv[-1]]
        args = parser.parse_args(argv)
        program = checked(args.file.read_text(encoding='utf8'), args.file)
        request = [args.op]
        if args.op != 'report':
            request.extend(
                [
                    ' '.join(args.expression) if args.op == 'degree' else args.set,
                    'at',
                    args.value,
                ],
            )
        print(describe(program, request))
    except SystemExit as exc:
        return exc.code
    except (ValueError, OSError, RecursionError) as exc:
        print(f'model fuzzy: {exc}', file=sys.stderr)
        return 2
    return 0
