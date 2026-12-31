"""
:mod:`tests.integration.science.test_i_astronomy` module.

Test astronomical distances and orbital relationships.

Notes
-----
Cover unit conversions, equal distances, and conflicting primary bodies.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core.language.validation import checked
from modellang_core.logic.horn import Program, close
from modellang_core.science import astronomy
from modellang_core.science.astronomy import BODIES, STANDARD
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output
from tests.support.examples import ExampleSuite, InvalidDeclarationSuite
from tests.support.repl import run_script

# SECTION: CONSTANTS


evaluate: Callable[[list[str], Program | None], str] = astronomy.evaluate
FILE = EXAMPLES / 'sciences/astronomy.model'
SRC = FILE.read_text(encoding='utf-8').split('prove:')[0]


# !SECTION


# SECTION: TESTS


class TestAstronomy(ExampleSuite):
    """Exercise astronomical distances and orbital relationships."""

    example = SRC, FILE

    def test_cli(self: Self) -> None:
        """Run astronomy commands."""
        assert (
            cli_output('astronomy', 'convert', '1', 'au', 'to', 'm')
            == '149597870700 m\n'
        )
        assert '384400000 m' in cli_output('astronomy', 'report', FILE)
        assert 'Moon orbits Earth' in cli_output('astronomy', 'orbit', FILE, 'Moon')
        for args in ('light-time -1 au', 'convert 1 kg to km', 'convert 1 km in m'):
            cli_error('astronomy', *args.split())

    def test_comparisons(self: Self) -> None:
        """Compare recorded distances and orbital periods."""
        earth, mars = 'SolarSystem.Earth', 'SolarSystem.Mars'
        closer = 'StdAstronomy.closer_on_average_than'
        assert (closer, earth, mars) in self.proof
        assert ('StdAstronomy.shorter_period_than', earth, mars) in self.proof
        assert (closer, 'SolarSystem.Moon', mars) not in self.proof

    def test_inventory(self: Self) -> None:
        """Inspect the available astronomical objects."""
        catalog = STANDARD.read_text(encoding='utf-8')
        for name in BODIES:
            assert f'  - {name}\n' in catalog

    def test_light(self: Self) -> None:
        """Calculate light travel time."""
        assert evaluate(['light-time', '299792458', 'm'], None) == '1 s'
        assert evaluate(['light-time', '1', 'ly'], None) == '31557600 s'
        assert evaluate(['light-time', '1', 'au'], None) == '≈ 499.004783836 s'

    def test_multiple_primaries(self: Self) -> None:
        """Check bodies with multiple primaries."""
        with pytest.raises(ValueError):
            checked(SRC + 'facts:\n  - Moon astro.orbits Mars\n', FILE)

    def test_orbit(self: Self) -> None:
        """Trace an orbital hierarchy."""
        assert (
            evaluate(['orbit', 'Moon'], self.program)
            == 'Moon orbits Earth, which orbits Sun'
        )
        assert 'no recorded primary' in evaluate(['orbit', 'Sun'], self.program)
        with pytest.raises(ValueError):
            evaluate(['orbit', 'Moon_mean_distance'], self.program)

    def test_repl(self: Self) -> None:
        """Query astronomical facts interactively."""
        out = run_script('astronomy', FILE)
        for phrase in (
            '149597870.7 km',
            'Moon orbits Earth, which orbits Sun',
            'Therefore Moon belongs to the system of Sun.',
        ):
            assert phrase in out

    def test_scope(self: Self) -> None:
        """Restrict comparisons to the applicable scope."""
        moon, sun = 'SolarSystem.Moon', 'SolarSystem.Sun'
        assert ('StdAstronomy.in_system_of', moon, sun) in self.proof
        assert ('StdAstronomy.orbits', moon, sun) not in self.proof
        assert ('StdAstronomy.has_satellite', sun, moon) not in self.proof

    def test_si(self: Self) -> None:
        """Check SI unit conversions."""
        measured_in = 'StdPhysics.measuredIn'
        assert {
            (measured_in, 'SolarSystem.Earth_orbital_period', 'StdSI.Second'),
            (measured_in, 'SolarSystem.Moon_mean_distance', 'StdSI.Meter'),
        } <= self.proof.keys()

    def test_ties(self: Self) -> None:
        """Handle tied astronomical measurements."""
        src = SRC.replace('228000000 km', '149597870.7 km').replace('687 d', '1 a')
        program = checked(src, FILE)
        proof = close(*program[1:3])[0]
        comparisons = {
            'StdAstronomy.shorter_period_than',
            'StdAstronomy.closer_on_average_than',
        }
        assert comparisons.isdisjoint(predicate for predicate, _, _ in proof)

    def test_units(self: Self) -> None:
        """Convert astronomical length units."""
        with pytest.raises(ValueError, match='expected report'):
            evaluate(['convert', '1', 'km', 'in', 'm'], None)
        for spec, expected in [
            ('1 au to km', '149597870.7 km'),
            ('149597870700 m to au', '1 au'),
            ('1 ly to m', '9460730472580800 m'),
            ('1/2 km to m', '500 m'),
        ]:
            assert evaluate(['convert', *spec.split()], None) == expected


@InvalidDeclarationSuite.cases(
    [
        ('1 au', '-1 au', 'must be positive'),
        ('1 au', '1 K', 'incompatible dimensions'),
        ('687 d', '0 s', 'must be positive'),
        ('687 d', '1 km', 'expected s, min'),
        ('Earth: 1 au', 'Sun: 1 au', 'requires an orbiting body'),
        ('687 d', '1/0 h', 'zero denominator'),
        ('Star', 'Star orbiting Moon', 'CONTRADICTION'),
        ('orbiting Earth', 'orbiting Moon', 'distinct declared primary'),
        ('orbiting Earth', 'orbiting Missing', 'distinct declared primary'),
        ('NaturalSatellite', 'UnknownClass', 'expected NAME: TYPE'),
        ('astro: std.astronomy', 'astro: std.si', 'direct import of std.astronomy'),
    ],
)
class TestInvalidOrbitDeclarations(InvalidDeclarationSuite):
    """Reject invalid orbits and recorded measurements."""

    example = SRC, FILE


# !SECTION
