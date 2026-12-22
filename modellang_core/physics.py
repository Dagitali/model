"""Dimension and scalar/vector checks for classical mechanics expressions."""

import argparse
import ast
import re
import sys
from dataclasses import dataclass

from .si import BASE, ZERO, parse_unit

# Symbol, physical quantity, SI unit expression, shape.
SYMBOLS = {
    'm': ('Mass', 'kg', 'scalar'),
    't': ('Time', 's', 'scalar'),
    'd': ('Distance', 'm', 'scalar'),
    'r': ('Displacement', 'm', 'vector'),
    'v': ('Velocity', 'm/s', 'vector'),
    'v0': ('InitialVelocity', 'm/s', 'vector'),
    'speed': ('Speed', 'm/s', 'scalar'),
    'a': ('Acceleration', 'm/s^2', 'vector'),
    'F': ('NetForce', 'N', 'vector'),
    'p': ('Momentum', 'kg*m/s', 'vector'),
    'E': ('Energy', 'J', 'scalar'),
    'K': ('KineticEnergy', 'J', 'scalar'),
    'W': ('Work', 'J', 'scalar'),
    'P': ('Power', 'W', 'scalar'),
    'tau': ('Torque', 'N*m', 'vector'),
}
LAWS = {
    'newton': ('F = m*a', 'net external force, constant mass, inertial frame'),
    'momentum': ('p = m*v', 'nonrelativistic particle'),
    'velocity': ('v = v0 + a*t', 'constant acceleration over elapsed time t'),
    'kinetic': ('K = m*dot(v,v)/2', 'nonrelativistic translational motion'),
    'work': ('W = dot(F,r)', 'constant net force over displacement r'),
    'power': ('P = dot(F,v)', 'instantaneous mechanical power of the net force'),
    'torque': (
        'tau = cross(r,F)',
        'resultant force applied at position r relative to the origin',
    ),
}


@dataclass(frozen=True)
class Quantity:
    dims: tuple[int, ...]
    vector: bool = False

    def __str__(self):
        units = (
            '*'.join(
                b if n == 1 else f'{b}^{n}'
                for b, n in zip(BASE, self.dims, strict=False)
                if n
            )
            or '1'
        )
        return ('vector ' if self.vector else 'scalar ') + units

    def match(
        self,
        other,
    ):
        if self.dims != other.dims:
            raise ValueError(f'incompatible dimensions ({self} versus {other})')
        if self.vector != other.vector:
            raise ValueError(f'scalar/vector mismatch ({self} versus {other})')
        return self

    def product(
        self,
        other,
        sign=1,
        *,
        vector=False,
    ):
        return Quantity(
            tuple(x + sign * y for x, y in zip(self.dims, other.dims, strict=False)),
            vector,
        )


DEFAULTS = {
    s: Quantity(parse_unit(unit).dimensions, shape == 'vector')
    for s, (_, unit, shape) in SYMBOLS.items()
}


def _infer(
    node,
    variables,
):
    if isinstance(node, ast.Name):
        if node.id not in variables:
            raise ValueError('unknown quantity ' + node.id)
        return variables[node.id]
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return Quantity(ZERO)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return _infer(node.operand, variables)
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in ('dot', 'cross')
        and len(node.args) == 2
        and not node.keywords
    ):
        a, b = (_infer(n, variables) for n in node.args)
        if not a.vector or not b.vector:
            raise ValueError('dot and cross require two vectors')
        return a.product(b, vector=node.func.id == 'cross')
    if isinstance(node, ast.BinOp):
        left = _infer(node.left, variables)
        if isinstance(node.op, ast.Pow):
            power = node.right
            negative = isinstance(power, ast.UnaryOp) and isinstance(power.op, ast.USub)
            if negative:
                power = power.operand
            if (
                left.vector
                or not isinstance(power, ast.Constant)
                or type(power.value) is not int
                or not 0 <= power.value <= 12
            ):
                raise ValueError(
                    'powers require a scalar and an integer exponent from -12 through 12',
                )
            n = -power.value if negative else power.value
            return Quantity(tuple(n * x for x in left.dims))
        right = _infer(node.right, variables)
        if isinstance(node.op, (ast.Add, ast.Sub)):
            return left.match(right)
        if isinstance(node.op, ast.Mult):
            if left.vector and right.vector:
                raise ValueError('choose dot or cross for two vectors')
            return left.product(right, vector=left.vector or right.vector)
        if isinstance(node.op, ast.Div):
            if right.vector:
                raise ValueError('cannot divide by a vector')
            if isinstance(node.right, ast.Constant) and node.right.value == 0:
                raise ValueError('zero denominator')
            return left.product(right, -1, vector=left.vector)
    raise ValueError('unsupported physics expression')


def check(
    equation,
    variables=None,
):
    """Inspect syntax only. No user code is evaluated."""
    if (
        len(equation) > 512
        or equation.count('=') != 1
        or not re.fullmatch(r'[A-Za-z0-9_ .,+*/^()=\t-]+', equation)
    ):
        raise ValueError('expected one equation, e.g. F = m*a')

    def side(
        text,
    ):
        try:
            expr = ast.parse(text.strip().replace('^', '**'), mode='eval')
        except SyntaxError:
            raise ValueError('invalid equation syntax') from None
        return _infer(expr.body, DEFAULTS if variables is None else variables)

    a, b = map(side, equation.split('='))
    return a.match(b)


def read_block(
    node,
):
    variables = {}
    equations = None
    for key, value, part in node.mapping():
        part.check(
            not value and key in ('quantities', 'equations'),
            'expected quantities or equations',
        )
        if key == 'equations':
            equations = part
            continue
        for name, spec, row in part.mapping():
            fields = spec.split(maxsplit=1)
            row.check(
                re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', name)
                and name not in ('dot', 'cross')
                and len(fields) == 2
                and fields[0] in ('vector', 'scalar'),
                'expected NAME: scalar UNIT or NAME: vector UNIT',
            )
            try:
                unit = parse_unit(fields[1])
            except ValueError as exc:
                row.check(False, str(exc))
            row.check(not unit.offset, 'use K for temperature')
            variables[name] = Quantity(unit.dimensions, fields[0] == 'vector')
    node.check(equations is not None, 'physics requires equations')
    results = {}
    for label, equation, row in equations.mapping():
        row.check(
            re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', label) and equation,
            'expected LABEL: equation',
        )
        try:
            results[label] = f'{equation} · {check(equation, variables or DEFAULTS)}'
        except ValueError as exc:
            row.check(False, f'{label}: {exc}')
    return variables or DEFAULTS, results


def evaluate(
    op,
    expression='',
    variables=None,
):
    if op == 'check':
        return 'MATCH ' + str(check(expression, variables))
    if op == 'symbols' and not expression:
        if variables and variables != DEFAULTS:
            return '\n'.join(f'{s}  {q}' for s, q in variables.items())
        return '\n'.join(
            f'{s}  {name}  {kind} {unit}' for s, (name, unit, kind) in SYMBOLS.items()
        )
    if op == 'laws' and not expression:
        return '\n'.join(
            f'{name}  {eq}  {check(eq)} · {assumptions}'
            for name, (eq, assumptions) in LAWS.items()
        )
    raise ValueError('use check EQUATION, symbols or laws')


def command(
    argv,
):
    parser = argparse.ArgumentParser(
        prog='model physics',
        description='Check dimensions and scalar/vector consistency.',
    )
    commands = parser.add_subparsers(dest='operation', required=True)
    p = commands.add_parser(
        'check',
        help='check a quoted equation',
        description="Example: model physics check 'F = m*a'",
    )
    p.add_argument('equation')
    commands.add_parser('symbols', help='list mechanics quantities')
    commands.add_parser('laws', help='show equations and their physical assumptions')
    try:
        ns = parser.parse_args(argv)
        print(evaluate(ns.operation, getattr(ns, 'equation', '')))
    except SystemExit as exc:
        return exc.code
    except ValueError as exc:
        print(f'model physics: {exc}', file=sys.stderr)
        return 1
    return 0
