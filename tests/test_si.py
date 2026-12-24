"""
:mod:`tests.test_si` module.

Test SI calculations and the generated unit ontology.

Notes
-----
Check base dimensions, prefixes, exact conversions and temperature offsets.
"""

from fractions import Fraction as F
from pathlib import Path
from unittest import TestCase

from modellang_core.si import BASE, CATALOG, PREFIX, add, convert, dimension, parse_unit
from tests.test_release import invoke
from tools.build_si import ontology

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]


# !SECTION


# SECTION: TESTS


class MeasurementTests(TestCase):
    """Exercise SI calculations and the generated unit ontology."""

    def test_generated(self):
        """Compare the generated SI ontology with its source catalog."""
        self.assertEqual(
            (ROOT / 'modellang_core/stdlib/si.model').read_text(),
            ontology(),
        )
        self.assertEqual(len({s for s, *_ in CATALOG}), 29)

    def test_import(self):
        """Prove classifications through the standard SI import."""
        code, out, err = invoke('run', str(ROOT / 'examples/sciences/si.model'))
        self.assertEqual((code, err), (0, ''))
        self.assertIn('(7 rows)', out)
        self.assertIn('StdSI.Meter', out)
        self.assertIn('PROVED goal ¬StdSI.Newton', out)

    def test_axes(self):
        """Check the seven base dimension vectors."""
        for i, s in enumerate(BASE):
            self.assertEqual(
                parse_unit(s).dimensions,
                tuple(int(j == i) for j in range(7)),
            )

    def test_derived(self):
        """Compare derived units with base expressions."""
        for s, base in {
            'N': 'kg*m/s^2',
            'Pa': 'kg/(m*s^2)',
            'W': 'kg*m^2/s^3',
            'V': 'kg*m^2/(s^3*A)',
            'Ω': 'kg*m^2/(s^3*A^2)',
            'kat': 'mol/s',
            'lm': 'cd*sr',
            'lx': 'cd/m^2',
            'Sv': 'J/kg',
            'F': 's^4*A^2/(kg*m^2)',
        }.items():
            with self.subTest(s=s):
                self.assertEqual(convert('1', s, base), 1)

    def test_prefixes(self):
        """Apply SI prefixes."""
        self.assertEqual(len(PREFIX), 24)
        for p, n in PREFIX.items():
            self.assertEqual(convert(1, p + 'm', 'm'), F(10) ** n)
        self.assertEqual(convert(1, 'µs', 'ns'), 1000)
        self.assertEqual(convert(1, 'μs', 'ns'), 1000)
        self.assertEqual(convert(1, 'dam', 'cm'), 1000)
        self.assertEqual(convert(1, 'Mm', 'mm'), 10**9)

    def test_mass(self):
        """Check the special handling of mass units."""
        self.assertEqual(convert(1, 'kg', 'g'), 1000)
        self.assertEqual(convert(1, 'mg', 'kg'), F(1, 10**6))
        with self.assertRaises(ValueError):
            convert(1, 'mkg', 'kg')

    def test_cancellation(self):
        """Cancel opposing dimension powers."""
        self.assertEqual(dimension('kg·m·s^-2/N'), '1')
        self.assertEqual(convert('2.5', 'cm^2', 'm^2'), F(1, 4000))
        self.assertEqual(convert('1', '(km/s)^2', 'm^2/s^2'), 10**6)

    def test_exact(self):
        """Preserve exact values during conversion."""
        self.assertEqual(add('0.1', 'm', '20', 'cm'), F(3, 10))
        self.assertEqual(convert('1/3', 'km', 'm'), F(1000, 3))
        self.assertEqual(convert('1e-9', 's', 'ns'), 1)

    def test_temperatures(self):
        """Distinguish temperatures from temperature differences."""
        self.assertEqual(convert('0', '°C', 'K'), F(27315, 100))
        self.assertEqual(convert('0', 'K', '°C'), F(-27315, 100))
        self.assertEqual(convert('-40', '°C', 'K'), F(23315, 100))
        self.assertEqual(convert('5', '°C', 'mK', interval=True), 5000)
        self.assertEqual(convert(1, '°C/s', 'K/s', interval=True), 1)
        self.assertEqual(add(3, 'K', 4, '°C', interval=True), 7)

    def test_unsafe_affine(self):
        """Reject unsafe affine unit operations."""
        with self.assertRaises(ValueError):
            parse_unit('°C/s')
        with self.assertRaises(ValueError):
            add(1, 'K', 1, '°C')

    def test_dimensions(self):
        """Compare dimension signatures."""
        with self.assertRaisesRegex(ValueError, 'dimensions'):
            add(1, 'm', 2, 's')
        self.assertEqual(invoke('si', 'check', 'N', 'against', 'kg*m/s^2')[0], 0)
        self.assertEqual(invoke('si', 'check', 'J', 'against', 'W')[0], 1)

    def test_distinct_kinds(self):
        """Distinguish quantity kinds with equal dimensions."""
        for a, b in [('Gy', 'Sv'), ('Hz', 'Bq'), ('rad', 'sr'), ('lm', 'cd')]:
            self.assertEqual(dimension(a), dimension(b))
            with self.assertRaisesRegex(ValueError, 'quantity kinds'):
                convert(1, a, b)

    def test_invalid(self):
        """Reject malformed unit expressions."""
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
            with self.subTest(s=s), self.assertRaises(ValueError):
                parse_unit(s)
        for value in ('1/0', 'inf', 'NaN', '1e99999'):
            with self.assertRaises(ValueError):
                convert(value, 'm', 'm')

    def test_signed_cli(self):
        """Parse signed quantities on the command line."""
        self.assertEqual(
            invoke('si', 'convert', '-1e-3', 'm', 'to', 'mm'),
            (0, '-1 mm\n', ''),
        )
        self.assertEqual(
            invoke('si', 'add', '-1/2', '°C', 'to', '1', 'K', '--interval'),
            (0, '0.5 K\n', ''),
        )

    def test_cli(self):
        """Run SI commands."""
        self.assertEqual(
            invoke('si', 'convert', '0', '°C', 'to', 'K'),
            (0, '273.15 K\n', ''),
        )
        self.assertEqual(
            invoke('si', 'convert', '1/3', 'm', 'to', 'cm'),
            (0, '100/3 cm\n', ''),
        )
        self.assertEqual(
            invoke('si', 'convert', '1', '°C', 'to', 'K', '--interval'),
            (0, '1 K\n', ''),
        )
        status, out, err = invoke('si', 'convert', '1', 'kg', 'to', 's')
        self.assertEqual((status, out), (1, ''))
        self.assertIn('incompatible dimensions', err)

    def test_repl(self):
        """Calculate quantities interactively."""
        status, out, err = invoke(source=(ROOT / 'examples/repl/si.repl').read_text())
        self.assertEqual((status, err), (0, ''))
        for result in ('1.25 m', '273.15 K', '5 K', '1000 m', 'MATCH'):
            self.assertIn(result, out)

    def test_help(self):
        """Show SI command help."""
        for cmd in ('convert', 'check', 'add', 'subtract', 'dimension', 'list'):
            self.assertIn('usage: model si ' + cmd, invoke('si', cmd, '--help')[1])


# !SECTION
