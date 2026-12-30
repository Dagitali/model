"""
:mod:`modellang_core.si` module.

Calculate exact SI quantities and check physical dimensions.

Notes
-----
See ``docs/science/si.md`` for unit conventions and sources.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from fractions import Fraction
from typing import Self

from .commands import parse_arguments

# SECTION: CONSTANTS (1 of 4)


BASE = ('m', 'kg', 's', 'A', 'K', 'mol', 'cd')
ZERO = (0,) * 7
TEMP = (0, 0, 0, 0, 1, 0, 0)
PREFIX = dict(
    zip(
        'Q R Y Z E P T G M k h da d c m µ n p f a z y r q'.split(),
        (
            30,
            27,
            24,
            21,
            18,
            15,
            12,
            9,
            6,
            3,
            2,
            1,
            -1,
            -2,
            -3,
            -6,
            -9,
            -12,
            -15,
            -18,
            -21,
            -24,
            -27,
            -30,
        ),
        strict=False,
    ),
)
# Symbol, ontology individual, quantity kind, coherent expansion.
CATALOG = (
    ('m', 'Meter', 'Length', 'm'),
    ('kg', 'Kilogram', 'Mass', 'kg'),
    ('s', 'Second', 'Time', 's'),
    ('A', 'Ampere', 'ElectricCurrent', 'A'),
    ('K', 'Kelvin', 'Temperature', 'K'),
    ('mol', 'Mole', 'AmountOfSubstance', 'mol'),
    ('cd', 'Candela', 'LuminousIntensity', 'cd'),
    ('rad', 'Radian', 'PlaneAngle', '1'),
    ('sr', 'Steradian', 'SolidAngle', '1'),
    ('Hz', 'Hertz', 'Frequency', 's^-1'),
    ('N', 'Newton', 'Force', 'kg*m/s^2'),
    ('Pa', 'Pascal', 'Pressure', 'N/m^2'),
    ('J', 'Joule', 'Energy', 'N*m'),
    ('W', 'Watt', 'Power', 'J/s'),
    ('C', 'Coulomb', 'ElectricCharge', 'A*s'),
    ('V', 'Volt', 'Voltage', 'W/A'),
    ('F', 'Farad', 'Capacitance', 'C/V'),
    ('Ω', 'Ohm', 'Resistance', 'V/A'),
    ('S', 'Siemens', 'Conductance', 'A/V'),
    ('Wb', 'Weber', 'MagneticFlux', 'V*s'),
    ('T', 'Tesla', 'MagneticFluxDensity', 'Wb/m^2'),
    ('H', 'Henry', 'Inductance', 'Wb/A'),
    ('°C', 'DegreeCelsius', 'Temperature', 'K'),
    ('lm', 'Lumen', 'LuminousFlux', 'cd*sr'),
    ('lx', 'Lux', 'Illuminance', 'lm/m^2'),
    ('Bq', 'Becquerel', 'Activity', 's^-1'),
    ('Gy', 'Gray', 'AbsorbedDose', 'J/kg'),
    ('Sv', 'Sievert', 'EquivalentDose', 'J/kg'),
    ('kat', 'Katal', 'CatalyticActivity', 'mol/s'),
)


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Unit:
    """
    Represent an SI unit as dimensions and an affine conversion.

    Attributes
    ----------
    dimensions : tuple[int, ...]
        Exponents in SI base-unit order.
    scale : Fraction
        Factor applied when converting to base units.
    offset : Fraction
        Additive adjustment after scaling to base units.
    kind : str
        Physical quantity used to distinguish compatible dimensions.
    """

    dimensions: tuple[int, ...]
    scale: Fraction = Fraction(1)
    offset: Fraction = Fraction(0)
    kind: str = ''

    def combine(
        self: Self,
        other: Unit,
        sign: int,
    ) -> Unit:
        """
        Combine dimension exponents and scale factors.

        Parameters
        ----------
        other : Unit
            Unit whose dimensions and scale are combined.
        sign : int
            Direction in which to combine dimension exponents.

        Returns
        -------
        Unit
            Compound unit with combined scale and dimensions.
        """
        return Unit(
            tuple(
                x + sign * y
                for x, y in zip(self.dimensions, other.dimensions, strict=False)
            ),
            self.scale * other.scale**sign,
        )

    def power(
        self: Self,
        n: int,
    ) -> Unit:
        """
        Raise the unit to an integer power.

        Parameters
        ----------
        n : int
            Integer exponent.

        Returns
        -------
        Unit
            Unit raised to the requested exponent.
        """
        return Unit(tuple(x * n for x in self.dimensions), self.scale**n)


# !SECTION


# SECTION: CONSTANTS (2 of 4)


UNITS = {'1': Unit(ZERO)}


# !SECTION


# SECTION: PROTECTED FUNCTIONS (1 of 2)


def _symbol(
    token: str,
    interval: bool,
) -> Unit:
    """
    Resolve a prefixed unit symbol in the requested temperature mode.

    Parameters
    ----------
    token : str
        Source token to interpret.
    interval : bool
        Whether temperatures represent differences.

    Returns
    -------
    Unit
        Resolved dimensions, scale, and offset.

    Raises
    ------
    ValueError
        If the symbol or prefix is unknown.
    """
    if token in UNITS:
        result = UNITS[token]
    else:
        for prefix, n in PREFIX.items():
            if token.startswith(prefix):
                tail = token[len(prefix) :]
                if tail in UNITS and tail not in ('kg', '1'):
                    u = UNITS[tail]
                    result = Unit(
                        u.dimensions,
                        u.scale * Fraction(10) ** n,
                        u.offset,
                        u.kind,
                    )
                    break
        else:
            raise ValueError(f'unknown SI symbol {token!r}')
    if interval and result.offset:
        return Unit(result.dimensions, result.scale, kind=result.kind)
    return result


# !SECTION


# SECTION: FUNCTIONS (1 of 4)


def parse_unit(
    expression: str,
    *,
    interval: bool = False,
) -> Unit:
    """
    Parse a product or quotient of units with bounded integer powers.

    Parameters
    ----------
    expression : str
        Expression in MODEL syntax.
    interval : bool, optional
        Whether temperatures represent differences.

    Returns
    -------
    Unit
        Unit represented by the entire expression.

    Raises
    ------
    ValueError
        If the expression is malformed or outside the supported limits.
    """
    text = expression.strip().replace('μ', 'µ').replace('·', '*').replace('−', '-')
    if not text or len(text) > 256:
        raise ValueError('expected a unit expression of 1 to 256 characters')
    tokens = re.findall(r'[A-Za-zµΩ°]+|[+-]?\d+|\S', text)
    pos = 0

    def peek() -> str:
        """
        Inspect the next unit token.

        Returns
        -------
        str or None
            Current token, or None at the end.
        """
        return tokens[pos] if pos < len(tokens) else ''

    def factor() -> Unit:
        """
        Parse a symbol or parenthesized factor with an optional power.

        Returns
        -------
        Unit
            Unit corresponding to a single factor.

        Raises
        ------
        ValueError
            If the grouping or exponent is invalid.
        """
        nonlocal pos
        token = peek()
        pos += 1
        if token == '(':
            u = product()
            if peek() != ')':
                raise ValueError('missing closing parenthesis')
            pos += 1
        else:
            u = _symbol(token, interval)
        if peek() == '^':
            pos += 1
            if not re.fullmatch(r'[+-]?\d{1,2}', peek()) or abs(int(peek())) > 12:
                raise ValueError('use integer exponents from -12 through 12')
            if u.offset:
                raise ValueError('use --interval for compound Celsius units')
            n = int(peek())
            pos += 1
            if (
                any(abs(d * n) > 96 for d in u.dimensions)
                or max(u.scale.numerator.bit_length(), u.scale.denominator.bit_length())
                * abs(n)
                > 4096
            ):
                raise ValueError('unit power too large')
            u = u.power(n)
        return u

    def product() -> Unit:
        """
        Combine unit factors from left to right.

        Returns
        -------
        Unit
            Unit for the product or quotient.

        Raises
        ------
        ValueError
            If an affine temperature appears in a compound unit.
        """
        nonlocal pos
        u = factor()
        while peek() in ('*', '/'):
            sign = 1 if peek() == '*' else -1
            pos += 1
            v = factor()
            if u.offset or v.offset:
                raise ValueError('use --interval for compound Celsius units')
            u = u.combine(v, sign)
            if (
                max(u.scale.numerator.bit_length(), u.scale.denominator.bit_length())
                > 4096
            ):
                raise ValueError('unit scale too large')
        return u

    result = product()
    if pos != len(tokens):
        raise ValueError(f'unexpected token {peek()!r}, use * for multiplication')
    return result


# !SECTION


# SECTION: CONSTANTS (3 of 4)


for symbol, _name, kind, expansion in CATALOG:
    dimensions = (
        tuple(int(b == symbol) for b in BASE)
        if symbol in BASE
        else parse_unit(expansion).dimensions
    )
    UNITS[symbol] = Unit(
        dimensions,
        offset=Fraction('273.15') if symbol == '°C' else Fraction(0),
        kind=kind,
    )
UNITS['g'] = Unit(UNITS['kg'].dimensions, Fraction(1, 1000), kind='Mass')


# !SECTION


# SECTION: FUNCTIONS (2 of 4)


def dimension(
    expression: str,
    *,
    interval: bool = False,
) -> str:
    """
    Render the base dimensions of a unit expression.

    Parameters
    ----------
    expression : str
        Expression in MODEL syntax.
    interval : bool, optional
        Whether temperatures represent differences.

    Returns
    -------
    str
        Base symbols and their exponents.
    """
    dims = parse_unit(expression, interval=interval).dimensions
    return (
        '*'.join(
            b if n == 1 else f'{b}^{n}' for b, n in zip(BASE, dims, strict=False) if n
        )
        or '1'
    )


# !SECTION


# SECTION: PROTECTED FUNCTIONS (2 of 2)


def _number(
    value: str | int | Fraction,
) -> Fraction:
    """
    Convert a numeric literal to an exact rational value.

    Parameters
    ----------
    value : str or Fraction
        Numeric input before unit conversion.

    Returns
    -------
    Fraction
        Exact rational representation.

    Raises
    ------
    ValueError
        If the value is not a valid numeric literal.
    """
    if isinstance(value, (Fraction, int)):
        return Fraction(value)
    if (
        not isinstance(value, str)
        or len(value) > 128
        or not re.fullmatch(
            r'[+-]?(?:\d+/\d+|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,3})?)',
            value,
        )
    ):
        raise ValueError('use an integer, decimal, scientific notation or fraction')
    try:
        return Fraction(value)
    except ZeroDivisionError:
        raise ValueError('zero denominator') from None


# !SECTION


# SECTION: FUNCTIONS (3 of 4)


def convert(
    value: str | int | Fraction,
    source: str,
    target: str,
    *,
    interval: bool = False,
) -> Fraction:
    """
    Convert a quantity between compatible units.

    Parameters
    ----------
    value : str or Fraction
        Numeric input before unit conversion.
    source : str
        Unit of the input quantity.
    target : str
        Requested output unit.
    interval : bool, optional
        Whether temperatures represent differences.

    Returns
    -------
    Fraction
        Value expressed in the target unit.

    Raises
    ------
    ValueError
        If the units have incompatible dimensions or kinds.
    """
    a, b = (parse_unit(x, interval=interval) for x in (source, target))
    if a.dimensions != b.dimensions:
        raise ValueError(f'incompatible dimensions for {source} and {target}')
    if a.kind and b.kind and a.kind != b.kind:
        raise ValueError(f'different quantity kinds {a.kind} and {b.kind}')
    return (_number(value) * a.scale + a.offset - b.offset) / b.scale


def add(
    left: str | int | Fraction,
    source: str,
    right: str | int | Fraction,
    other: str,
    *,
    interval: bool = False,
) -> Fraction:
    """
    Express the sum of two quantities in the first unit.

    Parameters
    ----------
    left : str or Fraction
        Numeric input before unit conversion.
    source : str
        Unit of the input quantity.
    right : str or Fraction
        Numeric input before unit conversion.
    other : str
        Unit of the second operand.
    interval : bool, optional
        Whether temperatures represent differences.

    Returns
    -------
    Fraction
        Combined value in the first unit.

    Raises
    ------
    ValueError
        If the temperature operation requires interval mode.
    """
    if not interval and parse_unit(source).dimensions == TEMP:
        raise ValueError('add temperature differences with --interval')
    return _number(left) + convert(right, other, source, interval=interval)


def display(
    value: Fraction | int,
) -> str:
    # Show terminating decimals exactly and leave recurring values rational.
    """
    Format a rational value without losing precision.

    Parameters
    ----------
    value : Fraction
        Exact quantity to render.

    Returns
    -------
    str
        Decimal or fractional spelling.
    """
    den = value.denominator
    digits = 0
    while den > 1 and den % 2 == 0:
        den //= 2
        digits += 1
    fives = 0
    while den > 1 and den % 5 == 0:
        den //= 5
        fives += 1
    if den != 1 or not digits + fives:
        return str(value)
    places = max(digits, fives)
    scaled = str(abs(value.numerator) * 10**places // value.denominator).zfill(
        places + 1,
    )
    return ('-' if value < 0 else '') + scaled[:-places] + '.' + scaled[-places:]


# !SECTION


# SECTION: CONSTANTS (4 of 4)


OPERATIONS = {
    'convert': ('VALUE [from] UNIT to UNIT', 'convert a quantity exactly'),
    'dimension': ('UNIT', 'show the coherent base dimensions'),
    'check': ('UNIT against UNIT', 'compare dimensions only'),
    'add': ('VALUE UNIT to VALUE UNIT', 'add to the second quantity in its unit'),
    'subtract': (
        'VALUE UNIT from VALUE UNIT',
        'subtract from the second quantity in its unit',
    ),
    'list': ('', 'list base and named derived units'),
}


# !SECTION


# SECTION: ERRORS


class UsageError(ValueError):
    """Report a malformed unit command or operand list."""

    pass


# !SECTION


# SECTION: FUNCTIONS (4 of 4)


def operands(
    op: str,
    args: list[str],
) -> list[str]:
    """
    Extract the required operands for a unit operation.

    Parameters
    ----------
    op : str
        Operation or operator to apply.
    args : sequence
        Operands in the order supplied by the caller.

    Returns
    -------
    list
        Arguments in operation order.

    Raises
    ------
    UsageError
        If the operation or operand count is invalid.
    """
    if op not in OPERATIONS:
        raise UsageError('expected ' + ', '.join(OPERATIONS))
    pattern = OPERATIONS[op][0]
    fields = pattern.split()
    if '[from]' in fields and len(args) == len(fields) - 1:
        fields.remove('[from]')
    if len(args) != len(fields) or any(
        field.islower() and field.strip('[]') != arg
        for field, arg in zip(fields, args, strict=False)
    ):
        raise UsageError(f'expected {op} {pattern}'.rstrip())
    return [arg for field, arg in zip(fields, args, strict=False) if field.isupper()]


def evaluate(
    op: str,
    args: list[str],
    interval: bool = False,
) -> str:
    """
    Evaluate a unit operation and format its result.

    Parameters
    ----------
    op : str
        Operation or operator to apply.
    args : sequence
        Operands in the order supplied by the caller.
    interval : bool, optional
        Whether temperatures represent differences.

    Returns
    -------
    str
        Formatted calculation or unit report.

    Raises
    ------
    ValueError
        If the quantities cannot be combined as requested.
    """
    args = operands(op, args)
    if op == 'list':
        return '\n'.join(f'{s}  {n}  {k}  {e}' for s, n, k, e in CATALOG)
    if op == 'dimension':
        return dimension(args[0], interval=interval)
    if op == 'check':
        a, b = (dimension(x, interval=interval) for x in args)
        if a != b:
            raise ValueError(f'incompatible dimensions {a} and {b}')
        return 'MATCH ' + a
    if op in ('add', 'subtract'):
        change, unit, base, target = args
        delta = _number(change)
        if op == 'subtract':
            delta = -delta
        return display(add(base, target, delta, unit, interval=interval)) + ' ' + target
    return display(convert(*args, interval=interval)) + ' ' + args[2]


def command(
    argv: list[str],
) -> int:
    """
    Run the SI command.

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
        prog='model si',
        description='Convert SI quantities and compare dimensions.',
    )
    commands = parser.add_subparsers(dest='operation', required=True)
    for op, (pattern, description) in OPERATIONS.items():
        usage = (
            '%(prog)s [-h] ' + ('[--interval] ' if pattern else '') + pattern
        ).strip()
        p = commands.add_parser(
            op,
            help=description,
            description=description,
            usage=usage,
        )
        p.set_defaults(interval=False, terms=[])
        if pattern:
            p.add_argument('terms', nargs='+', metavar='ARG', help=pattern)
            p.add_argument(
                '--interval',
                action='store_true',
                help='treat temperatures as differences',
            )
    # argparse treats negative fractions and scientific notation as flags.
    if (
        argv
        and argv[0] in ('convert', 'add', 'subtract')
        and '--' not in argv
        and any(re.match(r'^-[.0-9]', a) for a in argv[1:])
    ):
        flags = [
            a for a in argv[1:] if a.startswith('-') and not re.match(r'^-[.0-9]', a)
        ]
        argv = [argv[0], *flags, '--', *(a for a in argv[1:] if a not in flags)]
    args = parse_arguments(parser, argv)
    if isinstance(args, int):
        return args
    try:
        print(evaluate(args.operation, args.terms, args.interval))
    except UsageError as exc:
        print(f'model si: {exc}', file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f'model si {args.operation}: {exc}', file=sys.stderr)
        return 1
    return 0


# !SECTION
