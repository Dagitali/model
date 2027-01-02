"""
:mod:`tests.integration.science.test_i_meteorology` module.

Test comparisons of weather observations.

Notes
-----
Check station, time, duration, and unit compatibility.
"""

from collections.abc import Callable
from functools import partial
from typing import Self

import pytest

from modellang_core.language.validation import checked
from modellang_core.logic.horn import Program, close
from modellang_core.science import meteorology
from modellang_core.science.meteorology import Reading
from tests import EXAMPLES
from tests.support import InvalidInputSuite
from tests.support.cli import cli_error, cli_output
from tests.support.examples import ExampleSuite
from tests.support.repl import run_script

# SECTION: CONSTANTS


compare: Callable[[Reading, Reading], str] = meteorology.compare
read: Callable[[str], Reading] = partial(
    meteorology.parse_reading,
    station='Ridge',
    instant='2026-12-21T14:00:00Z',
    source='Field',
)

FILE = EXAMPLES / 'sciences/meteorology.model'
SRC = FILE.read_text(encoding='utf-8')


# !SECTION


# SECTION: FUNCTIONS


def observations(program: Program) -> dict[str, Reading]:
    """
    Require a compiled weather index.

    Parameters
    ----------
    program : Program
        Checked weather example.

    Returns
    -------
    dict
        Readings keyed by local name.
    """
    facts = program[1]
    assert hasattr(facts, 'weather') and isinstance(facts.weather, dict)
    return facts.weather


# !SECTION


# SECTION: TESTS


@InvalidInputSuite.cases(
    [
        ('temperature -274 °C', 'negative canonical value for temperature'),
        ('pressure 0 Pa', 'pressure must be positive'),
        ('humidity 101 %', 'relative humidity from 0 to 100'),
        ('humidity -1 %', 'negative canonical value for humidity'),
        ('precipitation 1 mm', 'requires an accumulation period'),
        ('precipitation 1 mm over 0 s', 'period must be positive'),
        ('pressure 12 K', 'expected Pa or hPa or kPa'),
        ('wind_speed -1 m/s', 'negative canonical value for wind_speed'),
        ('wind_direction 361 °', 'direction from 0 to 360'),
        ('pressure NaN Pa', 'use an integer'),
        ('temperature 1/0 K', 'zero denominator'),
        ('rain 1 mm', 'unknown weather quantity rain'),
    ],
)
class TestInvalidReadings(InvalidInputSuite):
    """Reject invalid measurements at a fixed station and time."""

    parse_input = staticmethod(read)


class TestWeather(ExampleSuite):
    """Exercise comparisons of weather observations."""

    example = SRC, FILE

    def test_bad_fields(self: Self) -> None:
        """Reject invalid observation fields."""
        for original, replacement, diagnostic in [
            ('from: Sensor', 'by: Sensor', 'expected at, time, from and readings'),
            ('Local:', 'Rain:', 'duplicate key Rain'),
            ('Sensor', 'Ridge', 'conflicting name Ridge'),
            ('std.meteorology', 'std.si', 'requires a direct import'),
            ('Local:', 'Reference:', 'conflicting name Reference'),
            ('time:', 'times:', 'expected at, time, from and readings'),
        ]:
            with pytest.raises(ValueError, match=diagnostic):
                checked(SRC.replace(original, replacement, 1), FILE)

    def test_cli(self: Self) -> None:
        """Run weather commands."""
        out = cli_output('meteorology', 'compare', FILE, 'Local', 'with', 'Reference')
        assert out.startswith('MATCH\n')
        assert '1013.25 hPa = 101325 Pa' in out
        assert 'from Archive' in out
        for args in [
            ('Local', 'Reference'),
            ('Local', 'with', 'Missing'),
            ('Local', 'with', 'Local'),
        ]:
            cli_error('meteorology', 'compare', FILE, *args)

    def test_context(self: Self) -> None:
        """Require compatible observation contexts."""
        records = observations(self.program)
        for x, y, field in [
            ('Local', 'SeaLevel', 'kind'),
            ('Speed', 'HourlySpeed', 'duration'),
        ]:
            assert compare(records[x], records[y]) == 'INCOMPARABLE — ' + field
            pair = (f'Weather.{x}', f'Weather.{y}')
            assert ('StdMeteorology.agrees_with', *pair) not in self.proof
            assert ('StdMeteorology.differs_from', *pair) not in self.proof

    def test_conversions(self: Self) -> None:
        """Convert recorded quantities."""
        for original, converted in [
            ('temperature -2 °C', 'temperature 271.15 K'),
            ('wind_speed 18 km/h', 'wind_speed 5 m/s'),
            ('wind_direction 360 °', 'wind_direction 0 °'),
            ('precipitation 3 mm over 1 h', 'precipitation 0.003 m over 3600 s'),
        ]:
            assert compare(read(original), read(converted)) == 'MATCH'

    def test_exact(self: Self) -> None:
        """Preserve exact weather measurements."""
        reference = read('pressure 101.325 kPa')
        sample = read('pressure 101325.0000000000001 Pa')
        assert compare(reference, sample) == 'DIFFERENT'

    def test_limits(self: Self) -> None:
        """Check measurement limits."""
        for s in (
            'humidity 0 %',
            'humidity 100 %',
            'temperature -273.15 °C',
            'wind_speed 0 m/s',
            'precipitation 0 mm over 1 h',
        ):
            assert isinstance(read(s), Reading)

    def test_offset(self: Self) -> None:
        """Normalize time zone offsets."""
        records = observations(self.program)
        instant = records['Local'].instant
        assert instant == records['Reference'].instant == '2026-12-21T14:00:00Z'

    def test_place_and_time(self: Self) -> None:
        """Compare station locations and timestamps."""
        for old, new, why in [
            ('Ridge', 'Hill', 'station'),
            ('09:00', '10:00', 'instant'),
        ]:
            program = checked(SRC.replace(old, new, 1).split('prove:')[0], FILE)
            readings = observations(program)
            assert why in compare(readings['Local'], readings['Reference'])
            agreement = (
                'StdMeteorology.agrees_with',
                'Weather.Local',
                'Weather.Reference',
            )
            assert agreement not in close(*program[1:3])[0]

    def test_pressure(self: Self) -> None:
        """Compare pressure measurements."""
        records = observations(self.program)
        assert records['Local'].value == 101325
        assert compare(records['Local'], records['Reference']) == 'MATCH'
        assert {
            ('StdMeteorology.agrees_with', 'Weather.Reference', 'Weather.Local'),
            ('StdMeteorology.differs_from', 'Weather.Check', 'Weather.Local'),
        } <= self.proof.keys()

    def test_provenance(self: Self) -> None:
        """Retain the source of each observation."""
        instant = 'Weather.UTC_20261221140000'
        assert {
            ('StdMeteorology.provided_by', 'Weather.Local', 'Weather.Sensor'),
            ('StdMeteorology.provided_by', 'Weather.Reference', 'Weather.Archive'),
            ('StdMeteorology.observed_on', 'Weather.Local', instant),
            ('StdMeteorology.observed_on', 'Weather.Reference', instant),
        } <= self.proof.keys()

    def test_repl(self: Self) -> None:
        """Inspect observations interactively."""
        out = run_script('meteorology', FILE)
        for phrase in [
            'MATCH\n',
            'DIFFERENT\n',
            'INCOMPARABLE — duration',
            'Therefore Local agrees with Reference.',
            'Therefore Reference was provided by Archive.',
        ]:
            assert phrase in out


# !SECTION
