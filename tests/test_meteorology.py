"""Exact comparisons with station, time, duration and provenance."""

from pathlib import Path
from unittest import TestCase

from modellang_core.certificates import checked
from modellang_core.logic import close
from modellang_core.meteorology import compare, parse_reading, timestamp
from tests.test_release import invoke

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'examples/sciences/meteorology.model'
SRC = FILE.read_text()


def read(text):
    return parse_reading(text, 'Ridge', '2026-12-21T14:00:00Z', 'Field')


class WeatherTests(TestCase):
    @classmethod
    def setUpClass(cls):
        program = checked(SRC, FILE)
        cls.records = program[1].weather
        cls.proof = close(*program[1:3])[0]

    def test_pressure(self):
        self.assertEqual(self.records['Local'].value, 101325)
        self.assertEqual(
            compare(self.records['Local'], self.records['Reference']),
            'MATCH',
        )
        self.assertIn(
            ('StdMeteorology.agrees_with', 'Weather.Reference', 'Weather.Local'),
            self.proof,
        )
        self.assertIn(
            ('StdMeteorology.differs_from', 'Weather.Check', 'Weather.Local'),
            self.proof,
        )

    def test_exact(self):
        self.assertEqual(
            compare(
                read('pressure 101.325 kPa'),
                read('pressure 101325.0000000000001 Pa'),
            ),
            'DIFFERENT',
        )

    def test_provenance(self):
        for name, src in [('Local', 'Sensor'), ('Reference', 'Archive')]:
            self.assertIn(
                ('StdMeteorology.provided_by', 'Weather.' + name, 'Weather.' + src),
                self.proof,
            )
            self.assertIn(
                (
                    'StdMeteorology.observed_on',
                    'Weather.' + name,
                    'Weather.UTC_20261221140000',
                ),
                self.proof,
            )

    def test_offset(self):
        self.assertEqual(timestamp('2026-01-01T00:15+01:00'), '2025-12-31T23:15:00Z')

    def test_bad_dates(self):
        for value in [
            '2026-01-01T11:00',
            '2026-02-29T01:00Z',
            '2026-01-01T12:00+00:65',
            '0001-01-01T00:00+01:00',
        ]:
            with self.assertRaises(ValueError):
                timestamp(value)

    def test_context(self):
        for x, y, field in [
            ('Local', 'SeaLevel', 'kind'),
            ('Speed', 'HourlySpeed', 'duration'),
        ]:
            self.assertEqual(
                compare(self.records[x], self.records[y]),
                'INCOMPARABLE — ' + field,
            )
            for rel in ('agrees_with', 'differs_from'):
                self.assertNotIn(
                    ('StdMeteorology.' + rel, 'Weather.' + x, 'Weather.' + y),
                    self.proof,
                )

    def test_place_and_time(self):
        for old, new, why in [
            ('Ridge', 'Hill', 'station'),
            ('09:00', '10:00', 'instant'),
        ]:
            program = checked(SRC.replace(old, new, 1).split('prove:')[0], FILE)
            readings = program[1].weather
            self.assertIn(why, compare(readings['Local'], readings['Reference']))
            self.assertNotIn(
                ('StdMeteorology.agrees_with', 'Weather.Local', 'Weather.Reference'),
                close(*program[1:3])[0],
            )

    def test_conversions(self):
        for a, b in [
            ('temperature -2 °C', 'temperature 271.15 K'),
            ('wind_speed 18 km/h', 'wind_speed 5 m/s'),
            ('wind_direction 360 °', 'wind_direction 0 °'),
            ('precipitation 3 mm over 1 h', 'precipitation 0.003 m over 3600 s'),
        ]:
            self.assertEqual(compare(read(a), read(b)), 'MATCH')

    def test_limits(self):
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
            with self.assertRaises(ValueError):
                read(s)

    def test_bad_fields(self):
        for a, b in [
            ('from: Sensor', 'by: Sensor'),
            ('Local:', 'Rain:'),
            ('Sensor', 'Ridge'),
            ('std.meteorology', 'std.si'),
            ('Local:', 'Reference:'),
            ('time:', 'times:'),
        ]:
            with self.assertRaises(ValueError):
                checked(SRC.replace(a, b, 1), FILE)

    def test_cli(self):
        code, out, err = invoke(
            'meteorology',
            'compare',
            str(FILE),
            'Local',
            'with',
            'Reference',
        )
        self.assertEqual((code, err), (0, ''))
        self.assertTrue(out.startswith('MATCH\n'))
        self.assertIn('1013.25 hPa = 101325 Pa', out)
        self.assertIn('from Archive', out)
        for args in [
            ('Local', 'Reference'),
            ('Local', 'with', 'Missing'),
            ('Local', 'with', 'Local'),
        ]:
            self.assertEqual(invoke('meteorology', 'compare', str(FILE), *args)[0], 2)

    def test_help(self):
        for cmd in ['report', 'compare']:
            self.assertIn(
                'usage: model meteorology ' + cmd,
                invoke('meteorology', cmd, '--help')[1],
            )

    def test_repl(self):
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/meteorology.repl').read_text(),
        )
        self.assertEqual((code, err), (0, ''))
        for phrase in [
            'MATCH\n',
            'DIFFERENT\n',
            'INCOMPARABLE — duration',
            'Therefore Local agrees with Reference.',
            'Therefore Reference was provided by Archive.',
        ]:
            self.assertIn(phrase, out)
