"""Simple orbital hierarchies, mean distances and vacuum light travel times."""

import argparse
import re
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import combinations
from pathlib import Path

from .kernel import require
from .logic import ID, close
from .si import _number, convert, display

STANDARD = Path(__file__).resolve().parent / 'stdlib' / 'astronomy.model'
NS = 'StdAstronomy.'
# JPL Astrodynamic Parameters. A light-year here uses a Julian year.
C = 299792458
AU = 149597870700
DAY = 86400
LENGTHS = {'au': AU, 'ly': C * 31557600}
TIMES = {'s': 1, 'min': 60, 'h': 3600, 'd': DAY, 'a': 31557600}
BODIES = set(
    'CelestialBody Star Planet TerrestrialPlanet GiantPlanet GasGiant IceGiant DwarfPlanet NaturalSatellite Asteroid Comet'.split(),
)


def metres(
    unit,
):
    if unit in LENGTHS:
        return LENGTHS[unit]
    return convert(1, unit, 'm')


def light_time(
    distance,
):
    require(distance >= 0, 'distance must be nonnegative')
    seconds = Fraction(distance, C)
    with localcontext() as ctx:
        ctx.prec = 12
        rounded = Decimal(seconds.numerator) / seconds.denominator
        return ('' if Fraction(rounded) == seconds else '≈ ') + f'{rounded} s'


def read_block(
    module,
    block,
):
    alias = next((k for k, v in module.imports.items() if v.path == STANDARD), None)
    block.check(alias, 'astronomy requires a direct import of std.astronomy')
    prefix = alias + '.'
    facts = module.program[1]
    sections = {}
    for key, _, part in block.mapping():
        part.check(
            key in ('bodies', 'mean_distances', 'periods'),
            'expected bodies, mean_distances or periods',
        )
        sections[key] = {k: (v, row) for k, v, row in part.mapping()}
    bodies = sections.get('bodies', {})
    block.check(bodies, 'astronomy requires bodies')
    parents = {}
    report = {}

    def add(
        p,
        x,
        y,
        row,
    ):
        facts.setdefault((p, x, y), f'astronomy line {row.line}')

    for name, (value, row) in bodies.items():
        kind, sep, parent = value.partition(' orbiting ')
        row.check(
            re.fullmatch(ID, name) and kind in BODIES,
            'expected NAME: TYPE [orbiting PRIMARY]',
        )
        add('isa', name, prefix + kind, row)
        report[name] = value
        if sep:
            row.check(
                parent in bodies and parent != name,
                'expected a distinct declared primary',
            )
            parents[name] = parent
            add(prefix + 'orbits', name, parent, row)
    for key, kind, rel, comparison in (
        ('mean_distances', 'MeanDistance', 'mean_distance', 'closer_on_average_than'),
        ('periods', 'OrbitalPeriod', 'orbital_period', 'shorter_period_than'),
    ):
        values = {}
        groups = {}
        for name, (value, row) in sections.get(key, {}).items():
            row.check(name in parents, 'measurement requires an orbiting body')
            tokens = value.split()
            row.check(len(tokens) == 2, 'expected VALUE UNIT')
            number, unit = tokens
            try:
                if key == 'periods':
                    require(unit in TIMES, 'expected s, min, h, d or a')
                    factor = TIMES[unit]
                    symbol = 's'
                else:
                    factor = metres(unit)
                    symbol = 'm'
                amount = _number(number) * factor
            except ValueError as exc:
                row.check(False, str(exc))
            row.check(amount > 0, 'orbital measurements must be positive')
            ident = name + '_' + rel
            row.check(ident not in bodies, 'reserved measurement name ' + ident)
            add('isa', ident, prefix + kind, row)
            add(prefix + rel, name, ident, row)
            values[name] = amount
            groups.setdefault(parents[name], []).append(name)
            report[name] += (
                f' · {rel.replace('_', ' ')} {value} ({display(amount)} {symbol})'
            )
        for siblings in groups.values():
            for a, b in combinations(siblings, 2):
                if values[a] == values[b]:
                    continue
                x, y = (a, b) if values[a] < values[b] else (b, a)
                facts[prefix + comparison, x, y] = (
                    f'astronomy {key} lines {sections[key][x][1].line} and {sections[key][y][1].line}'
                )
    return report


def orbit(
    program,
    name,
):
    _, facts, rules, _ = program
    require(hasattr(facts, 'module'), 'load an astronomy ontology')
    subject = facts.module.resolve(name, 'individual')
    proof, _ = close(facts, rules)
    require(
        ('isa', subject, NS + 'CelestialBody') in proof,
        'expected a celestial body',
    )
    parents = {x: y for p, x, y in proof if p == NS + 'orbits'}
    chain = [subject]
    while chain[-1] in parents:
        parent = parents[chain[-1]]
        require(parent not in chain, 'cyclic orbit')
        chain.append(parent)
    if len(chain) == 1:
        return name + ' has no recorded primary'
    labels = [t.removeprefix(facts.module.namespace + '.') for t in chain]
    return labels[0] + ' orbits ' + ', which orbits '.join(labels[1:])


def evaluate(
    args,
    program=None,
):
    if args == ['report'] and program:
        rows = getattr(program[1], 'astronomy', {})
        require(rows, 'load a file with an astronomy block')
        return '\n'.join(k + ' — ' + v for k, v in rows.items())
    if len(args) == 2 and args[0] == 'orbit' and program:
        return orbit(program, args[1])
    if len(args) == 3 and args[0] == 'light-time':
        return light_time(_number(args[1]) * metres(args[2]))
    if len(args) == 5 and args[0] == 'convert' and args[3] == 'to':
        distance = _number(args[1]) * metres(args[2])
        require(distance >= 0, 'distance must be nonnegative')
        return display(distance / metres(args[4])) + ' ' + args[4]
    raise ValueError(
        'expected report, orbit BODY, light-time VALUE UNIT or convert VALUE UNIT to UNIT',
    )


def command(
    argv,
):
    from .certificates import checked

    parser = argparse.ArgumentParser(
        prog='model astronomy',
        description='Inspect orbits and convert astronomical distances.',
    )
    sub = parser.add_subparsers(dest='op', required=True)
    for op, desc in (
        ('report', 'show bodies and normalized measurements'),
        ('orbit', "trace a body's recorded primaries"),
        ('light-time', 'compute one-way travel time in vacuum'),
        ('convert', 'convert distances'),
    ):
        p = sub.add_parser(op, help=desc, description=desc)
        if op in ('orbit', 'report'):
            p.add_argument('file', type=Path)
            if op == 'orbit':
                p.add_argument('body')
        else:
            p.add_argument('value')
            p.add_argument('unit')
            if op == 'convert':
                p.add_argument('link', choices=['to'], metavar='to')
                p.add_argument('target')
    try:
        args = parser.parse_args(argv)
        program = None
        request = [args.op]
        if args.op in ('orbit', 'report'):
            program = checked(args.file.read_text(encoding='utf8'), args.file)
            if args.op == 'orbit':
                request.append(args.body)
        else:
            request.extend([args.value, args.unit])
            if args.op == 'convert':
                request.extend(['to', args.target])
        print(evaluate(request, program))
    except SystemExit as exc:
        return exc.code
    except (ValueError, OSError, RecursionError) as exc:
        print(f'model astronomy: {exc}', file=sys.stderr)
        return 2
    return 0
