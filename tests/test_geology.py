"""
:mod:`tests.test_geology` module.

Test geological observations and time intervals.

Notes
-----
Cover uncertain boundaries, unit conversions and relative ages.
"""

from pathlib import Path
from unittest import TestCase

from modellang_core.certificates import checked
from modellang_core.geology import (
    KINDS,
    STANDARD,
    compare,
    date,
    evaluate,
    measurement,
    report,
    scale,
)
from modellang_core.logic import close
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'examples/sciences/geology.model'
SMALL = """ontology: Site
version: 1
imports:
  g: std.geology
geology:
  rocks:
    A: Sandstone
    B: Shale
    C: Limestone
  sections:
    Cliff: unknown [A, B, C]
"""


# !SECTION


# SECTION: TESTS


class GeologyTests(TestCase):
    """Exercise geological observations and time intervals."""

    def test_units(self):
        """Convert geological measurements."""
        for age in ['1000000 a', '1000 ka', '0.001 Ga', '1 Ma']:
            self.assertEqual(measurement(age), (1, 1))
        self.assertEqual(measurement('1000 +/- 100 ka'), measurement('1±0.1 Ma'))

    def test_comparisons(self):
        """Compare age intervals."""
        for other, answer in [
            ('11 Ma', 'UNKNOWN'),
            ('10 ± 1 Ma', 'UNKNOWN'),
            ('12 Ma', 'YOUNGER'),
            ('8 Ma', 'OLDER'),
        ]:
            self.assertEqual(
                compare(measurement('10 ± 1 Ma'), measurement(other)),
                answer,
            )
        self.assertEqual(compare((1, 1), (1, 1)), 'EQUAL')

    def test_boundary_uncertainty(self):
        """Preserve uncertainty near time boundaries."""
        for value in ['143.1 Ma', '143.6 Ma', '145 ± 2 Ma']:
            line = report(measurement(value))
            self.assertIn('Cretaceous?', line)
            self.assertIn('Jurassic?', line)
            self.assertIn('Mesozoic,', line)
        self.assertIn('outside chart', report(measurement('5 Ga')))
        self.assertIn('Quaternary', report(measurement('0 Ma')))

    def test_scale(self):
        """Read the geological time scale."""
        src = STANDARD.read_text()
        for rank, name, *_ in scale():
            self.assertIn(f'- {name} is_a {rank}\n', src)
        for name in KINDS:
            self.assertIn(f'  - {name}\n', src)

    def test_dates(self):
        """Calculate radiometric dates."""
        self.assertIn('[98, 102]', date('1/4', '50 ± 1 Ma'))
        self.assertIn('[0, 0]', date('1', '50 Ma'))
        self.assertIn('1.58496', date('1/3', '1 Ma'))
        for f, age in [('0', '5 Ma'), ('1.1', '5 Ma'), ('1/2', '0 Ma')]:
            with self.assertRaises(ValueError):
                date(f, age)

    def test_invalid(self):
        """Reject invalid measurements."""
        for value in ['3 kg', '-1 Ma', '2 ± 3 Ma', '1 ± -1 Ma', '1/0 Ma', 'NaN Ma']:
            with self.assertRaises(ValueError):
                measurement(value)
        with self.assertRaises(ValueError):
            measurement('5 s', True)

    def test_sections(self):
        """Check field section declarations."""
        for orientation, expected in [
            ('upright', 'OLDER'),
            ('overturned', 'YOUNGER'),
            ('unknown', 'UNKNOWN'),
        ]:
            program = checked(SMALL.replace('unknown', orientation), FILE)
            self.assertEqual(evaluate('compare A with C'.split(), program), expected)
            self.assertIn(
                ('StdGeology.below', 'Site.A', 'Site.C'),
                close(*program[1:3])[0],
            )

    def test_crosscut(self):
        """Infer crosscutting relationships."""
        program = checked(SMALL + 'facts:\n  - C g.cuts A\n', FILE)
        self.assertEqual(evaluate('compare A with C'.split(), program), 'OLDER')

    def test_age_proofs(self):
        """Prove relative ages."""
        program = checked(SMALL + '  ages:\n    A: 143 ± 2 Ma\n    C: 100 Ma\n', FILE)
        proof = close(*program[1:3])[0]
        self.assertIn(('StdGeology.older_than', 'Site.A', 'Site.C'), proof)
        self.assertIn(
            ('StdGeology.formed_during', 'Site.A', 'StdGeology.Mesozoic'),
            proof,
        )
        self.assertNotIn(
            ('StdGeology.formed_during', 'Site.A', 'StdGeology.Jurassic'),
            proof,
        )

    def test_conflicts(self):
        """Detect conflicting age constraints."""
        for ages in ['    A: 100 Ma\n    C: 110 Ma', '    A: 100 Ma\n    C: 100 Ma']:
            with self.assertRaises(ValueError):
                checked(
                    SMALL.replace('unknown', 'upright') + '  ages:\n' + ages + '\n',
                    FILE,
                )

    def test_bad_declarations(self):
        """Reject invalid field observations."""
        for old, new in [
            ('std.geology', 'std.si'),
            ('unknown', 'horizontal'),
            ('B, C', 'B, A'),
            ('A, B', 'Z, B'),
            ('Shale', 'Shale containing Banana'),
            ('Shale', 'Water'),
        ]:
            with self.assertRaises(ValueError):
                checked(SMALL.replace(old, new), FILE)

    def test_repl(self):
        """Inspect ages interactively."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/geology.repl').read_text(),
        )
        self.assertEqual((code, err), (0, ''))
        self.assertIn('UNKNOWN\nOLDER', out)
        self.assertIn('Therefore Base contains the element Silicon.', out)

    def test_cli(self):
        """Run geology commands."""
        self.assertIn('[2.45, 2.55] m', invoke('geology', 'report', str(FILE))[1])
        self.assertEqual(
            invoke('geology', 'compare', '1 Ga', 'with', '300 Ma'),
            (0, 'OLDER\n', ''),
        )
        self.assertEqual(invoke('geology', 'time', '9 m')[0], 2)
        for cmd in ('scale', 'time', 'compare', 'date', 'report'):
            self.assertIn(
                'usage: model geology ' + cmd,
                invoke('geology', cmd, '--help')[1],
            )


# !SECTION
