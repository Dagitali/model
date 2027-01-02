"""
:mod:`tests.unit.science.test_u_si` module.

Test SI dimensions, prefixes, exact conversions, and temperature offsets.
"""

from collections.abc import Callable
from fractions import Fraction as F
from functools import partial
from typing import Self

import pytest

from modellang_core.science import si
from tests.support import InvalidInputSuite

# SECTION: TYPE ALIASES


type Quantity = int | str


# !SECTION


# SECTION: CONSTANTS


convert: Callable[[Quantity, str, str], F] = si.convert
add: Callable[[Quantity, str, Quantity, str], F] = si.add
dimension: Callable[[str], str] = si.dimension
parse_unit: Callable[[str], si.Unit] = si.parse_unit


# !SECTION


# SECTION: TESTS


class TestUnitConversions:
    """Exercise SI units and conversion rules."""

    def test_axes(self: Self) -> None:
        """Check the seven base dimension vectors."""
        for i, symbol in enumerate(si.BASE):
            assert parse_unit(symbol).dimensions == tuple(int(j == i) for j in range(7))

    def test_cancellation(self: Self) -> None:
        """Cancel opposing dimension powers."""
        assert dimension('kg·m·s^-2/N') == '1'
        assert convert('2.5', 'cm^2', 'm^2') == F(1, 4000)
        assert convert('1', '(km/s)^2', 'm^2/s^2') == 10**6

    @pytest.mark.parametrize(
        ('unit', 'base'),
        [
            ('N', 'kg*m/s^2'),
            ('Pa', 'kg/(m*s^2)'),
            ('W', 'kg*m^2/s^3'),
            ('V', 'kg*m^2/(s^3*A)'),
            ('Ω', 'kg*m^2/(s^3*A^2)'),
            ('kat', 'mol/s'),
            ('lm', 'cd*sr'),
            ('lx', 'cd/m^2'),
            ('Sv', 'J/kg'),
            ('F', 's^4*A^2/(kg*m^2)'),
        ],
    )
    def test_derived(
        self: Self,
        unit: str,
        base: str,
    ) -> None:
        """
        Compare derived units with base expressions.

        Parameters
        ----------
        unit, base : str
            Derived symbol and equivalent base expression.
        """
        assert convert('1', unit, base) == 1

    def test_distinct_kinds(self: Self) -> None:
        """Distinguish quantity kinds with equal dimensions."""
        for a, b in [('Gy', 'Sv'), ('Hz', 'Bq'), ('rad', 'sr'), ('lm', 'cd')]:
            assert dimension(a) == dimension(b)
            with pytest.raises(ValueError, match='quantity kinds'):
                convert(1, a, b)

    def test_exact(self: Self) -> None:
        """Preserve exact values during conversion."""
        assert add('0.1', 'm', '20', 'cm') == F(3, 10)
        assert convert('1/3', 'km', 'm') == F(1000, 3)
        assert convert('1e-9', 's', 'ns') == 1

    def test_incompatible_dimensions(self: Self) -> None:
        """Require compatible dimensions when adding measurements."""
        with pytest.raises(ValueError, match='incompatible dimensions'):
            add(1, 'm', 2, 's')

    def test_mass(self: Self) -> None:
        """Check the special handling of mass units."""
        assert convert(1, 'kg', 'g') == 1000
        assert convert(1, 'mg', 'kg') == F(1, 10**6)
        with pytest.raises(ValueError, match='unknown SI symbol'):
            convert(1, 'mkg', 'kg')

    def test_prefixes(self: Self) -> None:
        """Apply SI prefixes."""
        assert len(si.PREFIX) == 24
        for prefix, power in si.PREFIX.items():
            assert convert(1, prefix + 'm', 'm') == F(10) ** power
        assert convert(1, 'µs', 'ns') == 1000
        assert convert(1, 'μs', 'ns') == 1000
        assert convert(1, 'dam', 'cm') == 1000
        assert convert(1, 'Mm', 'mm') == 10**9

    def test_temperature_interval(self: Self) -> None:
        """Convert temperature differences without an absolute offset."""
        interval = partial(si.convert, interval=True)
        add_intervals = partial(si.add, interval=True)
        assert interval(1, '°C', 'K') == 1
        assert interval('5', '°C', 'mK') == 5000
        assert interval(1, '°C/s', 'K/s') == 1
        assert add_intervals(3, 'K', 4, '°C') == 7

    def test_temperatures(self: Self) -> None:
        """Distinguish temperatures from temperature differences."""
        assert convert('0', '°C', 'K') == F(27315, 100)
        assert convert('0', 'K', '°C') == F(-27315, 100)
        assert convert('-40', '°C', 'K') == F(23315, 100)

    def test_unsafe_affine(self: Self) -> None:
        """Reject unsafe affine unit operations."""
        with pytest.raises(ValueError, match='temperature differences'):
            add(1, 'K', 1, '°C')


@InvalidInputSuite.cases(
    [
        ('1/0', 'zero denominator'),
        ('inf', 'use an integer'),
        ('NaN', 'use an integer'),
        ('1e99999', 'use an integer'),
    ],
)
class TestInvalidValues(InvalidInputSuite):
    """Reject zero denominators, nonfinite numbers, and huge exponents."""

    parse_input = staticmethod(partial(si.convert, source='m', target='m'))


@InvalidInputSuite.cases(
    [
        ('', 'expected a unit expression'),
        ('kmm', 'unknown SI symbol'),
        ('cm//s', "unknown SI symbol '/'"),
        ('(m', 'missing closing parenthesis'),
        ('m)', "unexpected token ')'"),
        ('s^', 'integer exponents'),
        ('m^0.5', "unexpected token '.'"),
        ('m s', 'use * for multiplication'),
        ('kg*m/s^999', 'integer exponents'),
        ('(((Qm^12)^12)^12)', 'unit power too large'),
        ('Qm^12*Qm^12*Qm^12*Qm^12', 'unit scale too large'),
        ('x()', 'unknown SI symbol'),
        ('°C/s', 'use --interval'),
        ('°C^2', 'use --interval'),
    ],
)
class TestInvalidUnits(InvalidInputSuite):
    """Reject malformed units and unsafe scale or offset operations."""

    parse_input = staticmethod(parse_unit)


# !SECTION
