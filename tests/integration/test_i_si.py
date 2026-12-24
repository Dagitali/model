"""
:mod:`tests.integration.test_i_si` module.

Test SI calculations and the generated unit ontology.

Notes
-----
Check base dimensions, prefixes, exact conversions and temperature offsets.
"""

from fractions import Fraction as F
from pathlib import Path
from typing import Self

import pytest

from modellang_core.si import BASE, CATALOG, PREFIX, add, convert, dimension, parse_unit
from tests.support.cli import invoke
from tests.support.repl import run_script
from tools.build_si import ontology

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]


# !SECTION


# SECTION: TESTS


class TestMeasurement:
    """Exercise SI calculations and the generated unit ontology."""

    def test_generated(self: Self) -> None:
        """Compare the generated SI ontology with its source catalog."""
        assert (ROOT / 'modellang_core/stdlib/si.model').read_text(
            encoding='utf-8',
        ) == ontology()
        assert len({s for s, *_ in CATALOG}) == 29

    def test_import(self: Self) -> None:
        """Prove classifications through the standard SI import."""
        code, out, err = invoke('run', str(ROOT / 'examples/sciences/si.model'))
        assert (code, err) == (0, '')
        assert '(7 rows)' in out
        assert 'StdSI.Meter' in out
        assert 'PROVED goal ¬StdSI.Newton' in out

    def test_axes(self: Self) -> None:
        """Check the seven base dimension vectors."""
        for i, s in enumerate(BASE):
            assert parse_unit(s).dimensions == tuple(int(j == i) for j in range(7))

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

    def test_prefixes(self: Self) -> None:
        """Apply SI prefixes."""
        assert len(PREFIX) == 24
        for p, n in PREFIX.items():
            assert convert(1, p + 'm', 'm') == F(10) ** n
        assert convert(1, 'µs', 'ns') == 1000
        assert convert(1, 'μs', 'ns') == 1000
        assert convert(1, 'dam', 'cm') == 1000
        assert convert(1, 'Mm', 'mm') == 10**9

    def test_mass(self: Self) -> None:
        """Check the special handling of mass units."""
        assert convert(1, 'kg', 'g') == 1000
        assert convert(1, 'mg', 'kg') == F(1, 10**6)
        with pytest.raises(ValueError):
            convert(1, 'mkg', 'kg')

    def test_cancellation(self: Self) -> None:
        """Cancel opposing dimension powers."""
        assert dimension('kg·m·s^-2/N') == '1'
        assert convert('2.5', 'cm^2', 'm^2') == F(1, 4000)
        assert convert('1', '(km/s)^2', 'm^2/s^2') == 10**6

    def test_exact(self: Self) -> None:
        """Preserve exact values during conversion."""
        assert add('0.1', 'm', '20', 'cm') == F(3, 10)
        assert convert('1/3', 'km', 'm') == F(1000, 3)
        assert convert('1e-9', 's', 'ns') == 1

    def test_temperatures(self: Self) -> None:
        """Distinguish temperatures from temperature differences."""
        assert convert('0', '°C', 'K') == F(27315, 100)
        assert convert('0', 'K', '°C') == F(-27315, 100)
        assert convert('-40', '°C', 'K') == F(23315, 100)
        assert convert('5', '°C', 'mK', interval=True) == 5000
        assert convert(1, '°C/s', 'K/s', interval=True) == 1
        assert add(3, 'K', 4, '°C', interval=True) == 7

    def test_unsafe_affine(self: Self) -> None:
        """Reject unsafe affine unit operations."""
        with pytest.raises(ValueError):
            parse_unit('°C/s')
        with pytest.raises(ValueError):
            add(1, 'K', 1, '°C')

    def test_dimensions(self: Self) -> None:
        """Compare dimension signatures."""
        with pytest.raises(ValueError, match='dimensions'):
            add(1, 'm', 2, 's')
        assert invoke('si', 'check', 'N', 'against', 'kg*m/s^2')[0] == 0
        assert invoke('si', 'check', 'J', 'against', 'W')[0] == 1

    def test_distinct_kinds(self: Self) -> None:
        """Distinguish quantity kinds with equal dimensions."""
        for a, b in [('Gy', 'Sv'), ('Hz', 'Bq'), ('rad', 'sr'), ('lm', 'cd')]:
            assert dimension(a) == dimension(b)
            with pytest.raises(ValueError, match='quantity kinds'):
                convert(1, a, b)

    def test_invalid(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Reject malformed unit expressions.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for s in (
            '',
            'kmm',
            'cm//s',
            '(m',
            'm)',
            's^',
            'm^0.5',
            'm s',
            'kg*m/s^999',
            '(((Qm^12)^12)^12)',
            'x()',
        ):
            with subtests.test(s=s), pytest.raises(ValueError):
                parse_unit(s)
        for value in ('1/0', 'inf', 'NaN', '1e99999'):
            with pytest.raises(ValueError):
                convert(value, 'm', 'm')

    def test_signed_cli(self: Self) -> None:
        """Parse signed quantities on the command line."""
        assert invoke('si', 'convert', '-1e-3', 'm', 'to', 'mm') == (0, '-1 mm\n', '')
        assert invoke('si', 'add', '-1/2', '°C', 'to', '1', 'K', '--interval') == (
            0,
            '0.5 K\n',
            '',
        )

    def test_cli(self: Self) -> None:
        """Run SI commands."""
        assert invoke('si', 'convert', '0', '°C', 'to', 'K') == (0, '273.15 K\n', '')
        assert invoke('si', 'convert', '1/3', 'm', 'to', 'cm') == (0, '100/3 cm\n', '')
        assert invoke('si', 'convert', '1', '°C', 'to', 'K', '--interval') == (
            0,
            '1 K\n',
            '',
        )
        status, out, err = invoke('si', 'convert', '1', 'kg', 'to', 's')
        assert (status, out) == (1, '')
        assert 'incompatible dimensions' in err

    def test_repl(self: Self) -> None:
        """Calculate quantities interactively."""
        out = run_script('si')
        for result in ('1.25 m', '273.15 K', '5 K', '1000 m', 'MATCH'):
            assert result in out


class TestGrammar:
    """Verify measurement phrases and their accepted prepositions."""

    @pytest.mark.parametrize(
        ('phrase', 'answer'),
        [
            ('convert 1 km to m', '1000 m'),
            ('convert 1 from km to m', '1000 m'),
            ('add 25 cm to 1 m', '1.25 m'),
            ('add 1 m to 25 cm', '125 cm'),
            ('subtract 25 cm from 1 m', '0.75 m'),
            ('subtract 1 m from 25 cm', '-75 cm'),
            ('subtract -5 °C from 1 K --interval', '6 K'),
            ('check N against kg*m/s^2', 'MATCH m*kg*s^-2'),
        ],
    )
    def test_prepositions(
        self: Self,
        phrase: str,
        answer: str,
    ) -> None:
        """
        Check measurement prepositions in both the CLI and REPL.

        Parameters
        ----------
        phrase, answer : str
            Measurement command and expected result in both interfaces.
        """
        expected = (0, answer + '\n', '')
        assert invoke('si', *phrase.split()) == expected
        assert invoke(source=f':si {phrase}\n:quit\n') == expected

    @pytest.mark.parametrize(
        'phrase',
        [
            'convert 1 km m',
            'add 2 m from 1 m',
            'subtract 3 m to 5 m',
            'convert 1 to km from m',
            'check kg s',
        ],
    )
    def test_wrong_grammar(
        self: Self,
        phrase: str,
    ) -> None:
        """
        Reject invalid measurement grammar.

        Parameters
        ----------
        phrase : str
            Command with a missing or misplaced preposition.
        """
        status, out, err = invoke('si', *phrase.split())
        assert (status, out) == (2, '')
        assert 'expected' in err


# !SECTION
