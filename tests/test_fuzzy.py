"""
:mod:`tests.test_fuzzy` module.

Test exact membership functions and fuzzy set operations.

Notes
-----
Check threshold boundaries, operator precedence and separate domains.
"""

from fractions import Fraction as F
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import parse, v1
from modellang_core.fuzzy import cut, degree, membership, result
from tests.support.headers import compatibility_header
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'examples/math/fuzzy.model'
SRC = FILE.read_text(encoding='utf8')
BASE = SRC.split('modal:')[0]


# !SECTION


# SECTION: TESTS


class FuzzyTests(TestCase):
    """Exercise exact membership functions and fuzzy set operations."""

    @classmethod
    def setUpClass(cls):
        """Load the shared fuzzy membership example."""
        cls.schema = parse(SRC)[1].schema
        cls.data = cls.schema['fuzzy']['Comfort']
        cls.sets = cls.data['sets']

    def test_numeric_shapes(self):
        """Evaluate numeric membership shapes."""
        for name, points in {
            'Warm': {5: 0, 10: 0, 15: F(1, 2), 20: 1, 24: F(3, 5), 30: 0, 31: 0},
            'Comfortable': {
                14: 0,
                15: 0,
                16: F(1, 4),
                19: 1,
                20: 1,
                23: 1,
                24: F(3, 4),
                27: 0,
                30: 0,
            },
            'Hot': {10: 0, 20: 0, 25: F(1, 2), 30: 1, 35: 1},
            'Cool': {-5: 1, 10: 1, 13: F(7, 10), 20: 0, 30: 0},
        }.items():
            for x, expected in points.items():
                self.assertEqual(membership(self.sets[name], str(x)), expected)

    def test_fractional(self):
        """Preserve fractional grades."""
        spec = parse(BASE.replace('10, 20, 30', '-1/2, 0, 1.5'))[1].schema['fuzzy'][
            'Comfort'
        ]['sets']['Warm']
        self.assertEqual(membership(spec, '-1/4'), F(1, 2))
        self.assertEqual(membership(spec, '1/2'), F(2, 3))

    def test_boundaries(self):
        """Include exact cut boundaries."""
        for shape, expected in {
            'Warm': '[15, 25]',
            'Hot': '[25, ∞)',
            'Cool': '(-∞, 15]',
            'Comfortable': '[17, 25]',
            'Quiet': '[Cafe, Library]',
        }.items():
            self.assertEqual(cut(self.sets[shape], F(1, 2)), expected)
        self.assertEqual(cut(self.sets['Warm'], F(1)), '[20, 20]')
        self.assertEqual(cut(self.sets['Comfortable'], F(1)), '[19, 23]')
        self.assertEqual(cut(self.sets['Warm'], F(0)), '(-∞, ∞)')
        self.assertEqual(cut(self.sets['Quiet'], F(1)), '[]')

    def test_de_morgan(self):
        """Check De Morgan identities."""
        for i, j in product(range(11), repeat=2):
            sets = {
                k: {'shape': 'table', 'members': {'x': str(F(v, 10))}}
                for k, v in (('A', i), ('B', j))
            }
            for expr, expected in [
                ('A and B', min(i, j)),
                ('A or B', max(i, j)),
                ('not (A and B)', 10 - min(i, j)),
                ('¬A ∨ ¬B', 10 - min(i, j)),
                ('¬(A ∨ B)', 10 - max(i, j)),
                ('not A and not B', 10 - max(i, j)),
            ]:
                self.assertEqual(degree(sets, expr, 'x', []), F(expected, 10))

    def test_precedence(self):
        """Check fuzzy operator precedence."""
        self.assertEqual(degree(self.sets, 'Warm or Hot and Cool', '24', []), F(3, 5))
        self.assertEqual(degree(self.sets, '(Warm or Hot) and Cool', '24', []), 0)
        self.assertEqual(degree(self.sets, 'not not Warm', '24', []), F(3, 5))

    def test_table(self):
        """Read tabular membership data."""
        self.assertEqual(degree(self.sets, 'Quiet', 'Library', []), F(9, 10))
        with self.assertRaisesRegex(ValueError, 'unlisted'):
            degree(self.sets, 'Quiet', 'Office', [])

    def test_separate_engines(self):
        """Keep membership and probability engines separate."""
        self.assertEqual(self.data['evaluations']['warmth']['value'], '3/5')
        prob = self.schema['probability']['Comfort']
        self.assertEqual(prob['evaluations']['forecast']['value'], '1/4')
        self.assertEqual(len(prob['proofs']), 1)
        self.assertEqual(len(self.data['proofs']), 9)
        for claim in [
            'degree(Warm, 24) = probability(Warm)',
            'probability(Warm) = degree(Warm, 24)',
        ]:
            with self.assertRaisesRegex(ValueError, 'separate expressions'):
                parse(SRC + '  - ' + claim + '\n')
        with self.assertRaisesRegex(ValueError, 'separate expressions'):
            parse(
                SRC.replace(
                    'forecast: probability(Warm)',
                    'forecast: probability(Warm) + degree(Warm, 24)',
                ),
            )

    def test_invalid_declarations(self):
        """Reject malformed set declarations."""
        for old, new in [
            ('version: 1', compatibility_header(26)),
            ('9/10', '1.1'),
            ('9/10', '-1/10'),
            ('9/10', '1/0'),
            ('triangle', 'bell'),
            ('10, 20, 30', '10, 10, 20'),
            ('10, 20, 30', '10, 30'),
            ('20, 30', '20, 10'),
            ('Quiet:', 'and:'),
            ('Cafe:', 'Library:'),
        ]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                parse(BASE.replace(old, new))

    def test_invalid_expressions(self):
        """Reject invalid membership expressions."""
        for text in [
            'degree(Unknown, 20)',
            'degree(Warm and, 21)',
            'degree((Warm, 10)',
            'degree(Warm or Quiet, 19)',
            'degree(Warm Hot, 20)',
            'degree(Hot, xyz)',
            'degree(Hot, 1/0)',
        ]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                result(self.sets, text)

    def test_refutation(self):
        """Refute a false membership assertion."""
        with TemporaryDirectory() as d:
            p = Path(d) / 'refuted.model'
            p.write_text(BASE + 'prove:\n  - degree(Warm, 24) = 1\n', encoding='utf8')
            status, out, _ = invoke('prove', str(p))
            self.assertEqual(status, 1)
            self.assertIn('REFUTED goal', out)
            self.assertIn('"left": "3/5"', out)

    def test_standalone(self):
        """Check standalone membership operations."""
        src = BASE + 'prove:\n  - 3/5 =\n      degree(Warm, 24)\n'
        schema = parse(src)[1].schema
        self.assertEqual(schema['fuzzy']['Comfort']['proofs'][0]['status'], 'PROVED')
        self.assertNotIn('probability', schema)
        self.assertTrue(v1.check(source=src)['valid'])

    def test_cli(self):
        """Run fuzzy set commands."""
        for op, args, expected in [
            ('degree', ['Warm', 'and', 'not', 'Hot', 'at', '24'], '3/5'),
            ('degree', ['Cool', 'at', '-1/2'], '1'),
            ('degree', ['Warm and Hot', 'at', '24'], '2/5'),
            ('cut', ['Warm', 'at', '0.5'], '[15, 25]'),
        ]:
            self.assertEqual(
                invoke('fuzzy', op, str(FILE), *args),
                (0, expected + '\n', ''),
            )
        self.assertIn('triangle', invoke('fuzzy', 'report', str(FILE))[1])
        for bad in ['-0.1', '1.01', '3/0']:
            self.assertEqual(invoke('fuzzy', 'cut', str(FILE), 'Warm', 'at', bad)[0], 2)
        self.assertEqual(invoke('prove', str(FILE))[1].count('PROVED goal'), 10)

    def test_help(self):
        """Show fuzzy set help."""
        for op in ['report', 'degree', 'cut']:
            self.assertIn('usage: model fuzzy ' + op, invoke('fuzzy', op, '--help')[1])

    def test_repl(self):
        """Inspect membership interactively."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/fuzzy.repl').read_text(),
        )
        self.assertEqual((code, err), (0, ''))
        self.assertIn('3/5\n2/5\n3/5\n[15, 25]\n[Cafe, Library]', out)


# !SECTION
