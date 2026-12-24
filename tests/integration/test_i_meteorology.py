"""
:mod:`tests.integration.test_i_meteorology` module.

Test comparisons of weather observations.

Notes
-----
Check station, time, duration and unit compatibility.
"""

from pathlib import Path
from typing import ClassVar, Self

import pytest

from modellang_core.certificates import checked
from modellang_core.logic import Proof, close
from modellang_core.meteorology import Reading, compare, parse_reading, timestamp
from tests.support.cli import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'examples/sciences/meteorology.model'
SRC = FILE.read_text()


# !SECTION


# SECTION: FIXTURES


def read(text: str) -> Reading:
    """
    Parse a measurement with a fixed station and time.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    Reading
        Observation with a fixed source context.
    """
    reading = parse_reading(text, 'Ridge', '2026-12-21T14:00:00Z', 'Field')
    assert isinstance(reading, Reading)
    return reading


# !SECTION


# SECTION: TESTS


class TestWeather:
    """Exercise comparisons of weather observations."""

    records: ClassVar[dict[str, Reading]]
    proof: ClassVar[Proof]

    @pytest.fixture(scope='class', autouse=True)
    @classmethod
    def prepare_examples(cls: type[Self]) -> None:
        """
        Load weather records for the class.
        """
        program = checked(SRC, FILE)
        cls.records = program[1].weather
        cls.proof = close(*program[1:3])[0]

    def test_pressure(self: Self) -> None:
        """Compare pressure measurements."""
        assert self.records['Local'].value == 101325
        assert compare(self.records['Local'], self.records['Reference']) == 'MATCH'
        assert (
            'StdMeteorology.agrees_with',
            'Weather.Reference',
            'Weather.Local',
        ) in self.proof
        assert (
            'StdMeteorology.differs_from',
            'Weather.Check',
            'Weather.Local',
        ) in self.proof

    def test_exact(self: Self) -> None:
        """Preserve exact weather measurements."""
        assert (
            compare(
                read('pressure 101.325 kPa'),
                read('pressure 101325.0000000000001 Pa'),
            )
            == 'DIFFERENT'
        )

    def test_provenance(self: Self) -> None:
        """Retain the source of each observation."""
        for name, src in [('Local', 'Sensor'), ('Reference', 'Archive')]:
            assert (
                'StdMeteorology.provided_by',
                'Weather.' + name,
                'Weather.' + src,
            ) in self.proof
            assert (
                'StdMeteorology.observed_on',
                'Weather.' + name,
                'Weather.UTC_20261221140000',
            ) in self.proof

    def test_offset(self: Self) -> None:
        """Normalize time zone offsets."""
        assert timestamp('2026-01-01T00:15+01:00') == '2025-12-31T23:15:00Z'

    def test_bad_dates(self: Self) -> None:
        """Reject invalid observation dates."""
        for value in [
            '2026-01-01T11:00',
            '2026-02-29T01:00Z',
            '2026-01-01T12:00+00:65',
            '0001-01-01T00:00+01:00',
        ]:
            with pytest.raises(ValueError):
                timestamp(value)

    def test_context(self: Self) -> None:
        """Require compatible observation contexts."""
        for x, y, field in [
            ('Local', 'SeaLevel', 'kind'),
            ('Speed', 'HourlySpeed', 'duration'),
        ]:
            assert (
                compare(self.records[x], self.records[y]) == 'INCOMPARABLE — ' + field
            )
            for rel in ('agrees_with', 'differs_from'):
                assert (
                    'StdMeteorology.' + rel,
                    'Weather.' + x,
                    'Weather.' + y,
                ) not in self.proof

    def test_place_and_time(self: Self) -> None:
        """Compare station locations and timestamps."""
        for old, new, why in [
            ('Ridge', 'Hill', 'station'),
            ('09:00', '10:00', 'instant'),
        ]:
            program = checked(SRC.replace(old, new, 1).split('prove:')[0], FILE)
            readings = program[1].weather
            assert why in compare(readings['Local'], readings['Reference'])
            assert (
                'StdMeteorology.agrees_with',
                'Weather.Local',
                'Weather.Reference',
            ) not in close(*program[1:3])[0]

    def test_conversions(self: Self) -> None:
        """Convert recorded quantities."""
        for a, b in [
            ('temperature -2 °C', 'temperature 271.15 K'),
            ('wind_speed 18 km/h', 'wind_speed 5 m/s'),
            ('wind_direction 360 °', 'wind_direction 0 °'),
            ('precipitation 3 mm over 1 h', 'precipitation 0.003 m over 3600 s'),
        ]:
            assert compare(read(a), read(b)) == 'MATCH'

    def test_limits(self: Self) -> None:
        """Check measurement limits."""
        for s in (
            'humidity 0 %',
            'humidity 100 %',
            'temperature -273.15 °C',
            'wind_speed 0 m/s',
            'precipitation 0 mm over 1 h',
        ):
            read(s)
        for s in (
            'temperature -274 °C',
            'pressure 0 Pa',
            'humidity 101 %',
            'humidity -1 %',
            'precipitation 1 mm',
            'precipitation 1 mm over 0 s',
            'pressure 12 K',
            'wind_speed -1 m/s',
            'wind_direction 361 °',
            'pressure NaN Pa',
            'temperature 1/0 K',
            'rain 1 mm',
        ):
            with pytest.raises(ValueError):
                read(s)

    def test_bad_fields(self: Self) -> None:
        """Reject invalid observation fields."""
        for a, b in [
            ('from: Sensor', 'by: Sensor'),
            ('Local:', 'Rain:'),
            ('Sensor', 'Ridge'),
            ('std.meteorology', 'std.si'),
            ('Local:', 'Reference:'),
            ('time:', 'times:'),
        ]:
            with pytest.raises(ValueError):
                checked(SRC.replace(a, b, 1), FILE)

    def test_cli(self: Self) -> None:
        """Run weather commands."""
        code, out, err = invoke(
            'meteorology',
            'compare',
            str(FILE),
            'Local',
            'with',
            'Reference',
        )
        assert (code, err) == (0, '')
        assert out.startswith('MATCH\n')
        assert '1013.25 hPa = 101325 Pa' in out
        assert 'from Archive' in out
        for args in [
            ('Local', 'Reference'),
            ('Local', 'with', 'Missing'),
            ('Local', 'with', 'Local'),
        ]:
            assert invoke('meteorology', 'compare', str(FILE), *args)[0] == 2

    def test_help(self: Self) -> None:
        """Show weather command help."""
        for cmd in ['report', 'compare']:
            assert (
                'usage: model meteorology ' + cmd
                in invoke('meteorology', cmd, '--help')[1]
            )

    def test_repl(self: Self) -> None:
        """Inspect observations interactively."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/meteorology.repl').read_text(),
        )
        assert (code, err) == (0, '')
        for phrase in [
            'MATCH\n',
            'DIFFERENT\n',
            'INCOMPARABLE — duration',
            'Therefore Local agrees with Reference.',
            'Therefore Reference was provided by Archive.',
        ]:
            assert phrase in out


# !SECTION
