"""
:mod:`tests.integration.test_i_astronomy` module.

Test astronomical distances and orbital relationships.

Notes
-----
Cover unit conversions, equal distances and conflicting primary bodies.
"""

from pathlib import Path
from typing import ClassVar, Self

import pytest

from modellang_core.astronomy import BODIES, STANDARD, evaluate
from modellang_core.certificates import checked
from modellang_core.logic import Program, Proof, close
from tests.support.cli import invoke
from tests.support.repl import run_script

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'examples/sciences/astronomy.model'
SRC = FILE.read_text(encoding='utf-8').split('prove:')[0]


# !SECTION


# SECTION: TESTS


class TestAstronomy:
    """Exercise astronomical distances and orbital relationships."""

    program: ClassVar[Program]
    proof: ClassVar[Proof]

    @pytest.fixture(scope='class', autouse=True)
    @classmethod
    def prepare_examples(cls: type[Self]) -> None:
        """
        Load the shared astronomy example for the class.
        """
        cls.program = checked(SRC, FILE)
        cls.proof = close(*cls.program[1:3])[0]

    def test_scope(self: Self) -> None:
        """Restrict comparisons to the applicable scope."""
        moon, sun = 'SolarSystem.Moon', 'SolarSystem.Sun'
        assert ('StdAstronomy.in_system_of', moon, sun) in self.proof
        assert ('StdAstronomy.orbits', moon, sun) not in self.proof
        assert ('StdAstronomy.has_satellite', sun, moon) not in self.proof

    def test_comparisons(self: Self) -> None:
        """Compare recorded distances and orbital periods."""
        earth, mars = 'SolarSystem.Earth', 'SolarSystem.Mars'
        closer = 'StdAstronomy.closer_on_average_than'
        assert (closer, earth, mars) in self.proof
        assert ('StdAstronomy.shorter_period_than', earth, mars) in self.proof
        assert (closer, 'SolarSystem.Moon', mars) not in self.proof

    def test_ties(self: Self) -> None:
        """Handle tied astronomical measurements."""
        src = SRC.replace('228000000 km', '149597870.7 km').replace('687 d', '1 a')
        program = checked(src, FILE)
        proof = close(*program[1:3])[0]
        assert not any(
            p
            in (
                'StdAstronomy.shorter_period_than',
                'StdAstronomy.closer_on_average_than',
            )
            for p, _, _ in proof
        )

    def test_si(self: Self) -> None:
        """Check SI unit conversions."""
        for x, y in [
            ('Earth_orbital_period', 'Second'),
            ('Moon_mean_distance', 'Meter'),
        ]:
            assert (
                'StdPhysics.measuredIn',
                'SolarSystem.' + x,
                'StdSI.' + y,
            ) in self.proof

    def test_orbit(self: Self) -> None:
        """Trace an orbital hierarchy."""
        assert (
            evaluate(['orbit', 'Moon'], self.program)
            == 'Moon orbits Earth, which orbits Sun'
        )
        assert 'no recorded primary' in evaluate(['orbit', 'Sun'], self.program)
        with pytest.raises(ValueError):
            evaluate(['orbit', 'Moon_mean_distance'], self.program)

    @pytest.mark.parametrize(
        'old, new',
        [
            ('1 au', '-1 au'),
            ('1 au', '1 K'),
            ('687 d', '0 s'),
            ('687 d', '1 km'),
            ('Earth: 1 au', 'Sun: 1 au'),
            ('687 d', '1/0 h'),
            ('Star', 'Star orbiting Moon'),
            ('orbiting Earth', 'orbiting Moon'),
            ('orbiting Earth', 'orbiting Missing'),
            ('NaturalSatellite', 'UnknownClass'),
            ('astro: std.astronomy', 'astro: std.si'),
        ],
    )
    def test_invalid_declarations(
        self: Self,
        old: str,
        new: str,
    ) -> None:
        """
        Reject invalid orbits and recorded measurements.

        Parameters
        ----------
        old, new : str
            Original text and its replacement.
        """
        with pytest.raises(ValueError):
            checked(SRC.replace(old, new), FILE)

    def test_multiple_primaries(self: Self) -> None:
        """Check bodies with multiple primaries."""
        with pytest.raises(ValueError):
            checked(SRC + 'facts:\n  - Moon astro.orbits Mars\n', FILE)

    def test_units(self: Self) -> None:
        """Convert astronomical length units."""
        with pytest.raises(ValueError, match='expected report'):
            evaluate(['convert', '1', 'km', 'in', 'm'])
        for spec, expected in [
            ('1 au to km', '149597870.7 km'),
            ('149597870700 m to au', '1 au'),
            ('1 ly to m', '9460730472580800 m'),
            ('1/2 km to m', '500 m'),
        ]:
            assert evaluate(['convert', *spec.split()]) == expected

    def test_light(self: Self) -> None:
        """Calculate light travel time."""
        assert evaluate(['light-time', '299792458', 'm']) == '1 s'
        assert evaluate(['light-time', '1', 'ly']) == '31557600 s'
        assert evaluate(['light-time', '1', 'au']) == '≈ 499.004783836 s'

    def test_inventory(self: Self) -> None:
        """Inspect the available astronomical objects."""
        catalog = STANDARD.read_text(encoding='utf-8')
        for name in BODIES:
            assert f'  - {name}\n' in catalog

    def test_cli(self: Self) -> None:
        """Run astronomy commands."""
        assert invoke('astronomy', 'convert', '1', 'au', 'to', 'm') == (
            0,
            '149597870700 m\n',
            '',
        )
        assert '384400000 m' in invoke('astronomy', 'report', FILE)[1]
        assert 'Moon orbits Earth' in invoke('astronomy', 'orbit', FILE, 'Moon')[1]
        for args in ('light-time -1 au', 'convert 1 kg to km', 'convert 1 km in m'):
            assert invoke('astronomy', *args.split())[0] == 2

    def test_repl(self: Self) -> None:
        """Query astronomical facts interactively."""
        out = run_script('astronomy', FILE)
        for phrase in (
            '149597870.7 km',
            'Moon orbits Earth, which orbits Sun',
            'Therefore Moon belongs to the system of Sun.',
        ):
            assert phrase in out


# !SECTION
