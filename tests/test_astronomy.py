"""
:mod:`tests.test_astronomy` module.

Test astronomical distances and orbital relationships.

Notes
-----
Cover unit conversions, equal distances and conflicting primary bodies.
"""

from pathlib import Path
from unittest import TestCase

from modellang_core.astronomy import BODIES, STANDARD, evaluate
from modellang_core.certificates import checked
from modellang_core.logic import close
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'examples/sciences/astronomy.model'
SRC = FILE.read_text().split('prove:')[0]


# !SECTION


# SECTION: TESTS


class AstronomyTests(TestCase):
    """Exercise astronomical distances and orbital relationships."""

    @classmethod
    def setUpClass(cls):
        """Load the shared astronomy example for the class."""
        cls.program = checked(SRC, FILE)
        cls.proof = close(*cls.program[1:3])[0]

    def test_scope(self):
        """Restrict comparisons to the applicable scope."""
        self.assertIn(
            ('StdAstronomy.in_system_of', 'SolarSystem.Moon', 'SolarSystem.Sun'),
            self.proof,
        )
        self.assertNotIn(
            ('StdAstronomy.orbits', 'SolarSystem.Moon', 'SolarSystem.Sun'),
            self.proof,
        )
        self.assertNotIn(
            ('StdAstronomy.has_satellite', 'SolarSystem.Sun', 'SolarSystem.Moon'),
            self.proof,
        )

    def test_comparisons(self):
        """Compare recorded distances."""
        self.assertIn(
            (
                'StdAstronomy.closer_on_average_than',
                'SolarSystem.Earth',
                'SolarSystem.Mars',
            ),
            self.proof,
        )
        self.assertIn(
            (
                'StdAstronomy.shorter_period_than',
                'SolarSystem.Earth',
                'SolarSystem.Mars',
            ),
            self.proof,
        )
        self.assertNotIn(
            (
                'StdAstronomy.closer_on_average_than',
                'SolarSystem.Moon',
                'SolarSystem.Mars',
            ),
            self.proof,
        )

    def test_ties(self):
        """Handle tied astronomical measurements."""
        src = SRC.replace('228000000 km', '149597870.7 km').replace('687 d', '1 a')
        program = checked(src, FILE)
        proof = close(*program[1:3])[0]
        self.assertFalse(
            any(
                p
                in (
                    'StdAstronomy.shorter_period_than',
                    'StdAstronomy.closer_on_average_than',
                )
                for p, _, _ in proof
            ),
        )

    def test_si(self):
        """Check SI unit conversions."""
        for x, y in [
            ('Earth_orbital_period', 'Second'),
            ('Moon_mean_distance', 'Meter'),
        ]:
            self.assertIn(
                ('StdPhysics.measuredIn', 'SolarSystem.' + x, 'StdSI.' + y),
                self.proof,
            )

    def test_orbit(self):
        """Trace an orbital hierarchy."""
        self.assertEqual(
            evaluate(['orbit', 'Moon'], self.program),
            'Moon orbits Earth, which orbits Sun',
        )
        self.assertIn('no recorded primary', evaluate(['orbit', 'Sun'], self.program))
        with self.assertRaises(ValueError):
            evaluate(['orbit', 'Moon_mean_distance'], self.program)

    def test_invalid_orbits(self):
        """Reject invalid orbits."""
        for old, new in [
            ('Star', 'Star orbiting Moon'),
            ('orbiting Earth', 'orbiting Moon'),
            ('orbiting Earth', 'orbiting Missing'),
            ('NaturalSatellite', 'UnknownClass'),
            ('astro: std.astronomy', 'astro: std.si'),
        ]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                checked(SRC.replace(old, new), FILE)

    def test_multiple_primaries(self):
        """Check bodies with multiple primaries."""
        with self.assertRaises(ValueError):
            checked(SRC + 'facts:\n  - Moon astro.orbits Mars\n', FILE)

    def test_measurements(self):
        """Validate recorded measurements."""
        for old, new in [
            ('1 au', '-1 au'),
            ('1 au', '1 K'),
            ('687 d', '0 s'),
            ('687 d', '1 km'),
            ('Earth: 1 au', 'Sun: 1 au'),
            ('687 d', '1/0 h'),
        ]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                checked(SRC.replace(old, new), FILE)

    def test_units(self):
        """Convert astronomical length units."""
        for spec, expected in [
            ('1 au to km', '149597870.7 km'),
            ('149597870700 m to au', '1 au'),
            ('1 ly to m', '9460730472580800 m'),
            ('1/2 km to m', '500 m'),
        ]:
            self.assertEqual(evaluate(['convert', *spec.split()]), expected)

    def test_light(self):
        """Calculate light travel time."""
        self.assertEqual(evaluate(['light-time', '299792458', 'm']), '1 s')
        self.assertEqual(evaluate(['light-time', '1', 'ly']), '31557600 s')
        self.assertEqual(evaluate(['light-time', '1', 'au']), '≈ 499.004783836 s')

    def test_inventory(self):
        """Inspect the available astronomical objects."""
        for name in BODIES:
            self.assertIn(f'  - {name}\n', STANDARD.read_text())

    def test_cli(self):
        """Run astronomy commands."""
        self.assertEqual(
            invoke('astronomy', 'convert', '1', 'au', 'to', 'm'),
            (0, '149597870700 m\n', ''),
        )
        self.assertIn('384400000 m', invoke('astronomy', 'report', str(FILE))[1])
        self.assertIn(
            'Moon orbits Earth',
            invoke('astronomy', 'orbit', str(FILE), 'Moon')[1],
        )
        for args in ('light-time -1 au', 'convert 1 kg to km', 'convert 1 km in m'):
            self.assertEqual(invoke('astronomy', *args.split())[0], 2)
        for cmd in ['report', 'orbit', 'light-time', 'convert']:
            self.assertIn(
                'usage: model astronomy ' + cmd,
                invoke('astronomy', cmd, '--help')[1],
            )

    def test_repl(self):
        """Query astronomical facts interactively."""
        status, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/astronomy.repl').read_text(),
        )
        self.assertEqual((status, err), (0, ''))
        for phrase in (
            '149597870.7 km',
            'Moon orbits Earth, which orbits Sun',
            'Therefore Moon belongs to the system of Sun.',
        ):
            self.assertIn(phrase, out)


# !SECTION
