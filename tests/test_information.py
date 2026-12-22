"""Information measures on exact, finite distributions."""

from fractions import Fraction as F
from math import log2
from pathlib import Path
from unittest import TestCase

from modellang_core import parse, v1
from modellang_core.information import entropy
from modellang_core.probability import engine
from tests.test_release import invoke

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'examples/probability/information.model'
SRC = FILE.read_text()
BASE = SRC.split('evaluate:')[0]


def load(src, name='Signal'):
    return engine(parse(src)[1].schema, name)


class InformationTests(TestCase):
    def test_channel(self):
        data = load(SRC).data
        self.assertEqual(
            [v['value'] for v in data['evaluations'].values()],
            ['1', '3/2', '2', '1/2', '1/2', '1/2'],
        )
        self.assertEqual([x['status'] for x in data['proofs']], ['PROVED'] * 10)
        self.assertTrue(v1.check(source=SRC)['valid'])
        self.assertEqual(data['variables']['Y'], {'0': '1/4', '1': '1/4', '2': '1/2'})

    def test_uniform(self):
        for n in range(1, 33):
            self.assertAlmostEqual(float(entropy([F(1, n)] * n)), log2(n))
        self.assertEqual(entropy([F(0), F(1)]), 0)

    def test_independent(self):
        e = load(
            BASE.split('      0, 0')[0]
            + """      0, 0, 1/15
      0, 1, 4/15
      1, 0, 2/15
      1, 1, 8/15
""",
        )
        self.assertEqual(e.value('mutual_information(X,Y)'), 0)
        self.assertEqual(
            e.value('conditional_entropy(X given Y)'),
            e.value('entropy(X)'),
        )

    def test_identity(self):
        e = load(BASE)
        self.assertEqual(e.value('conditional_entropy(Y given Y)'), 0)
        self.assertEqual(e.value('information_gain(Y given Y)'), F(3, 2))
        self.assertEqual(e.result('entropy(Y) = 1', True)['status'], 'REFUTED')

    def test_worlds(self):
        e = load("""ontology: Signal
version: 0.27
modal:
  valuation: complete
worlds:
  First:
    weight: 1/2
    facts: [A, B]
  Second:
    weight: 1/2
    facts: []
""")
        self.assertEqual(e.value('entropy(A)'), 1)
        self.assertEqual(e.value('joint_entropy(A,B)'), 1)
        self.assertEqual(e.value('conditional_entropy(A given B)'), 0)
        self.assertEqual(e.value('mutual_information(A,B)'), 1)
        self.assertEqual(e.value('entropy(A and not B)'), 0)

    def test_irrational(self):
        e = load((FILE.parent / 'dice.model').read_text(), 'Dice')
        self.assertIn('log', str(e.value('entropy(Die)')))
        self.assertEqual(e.result('entropy(Die) > 5/2', True)['status'], 'PROVED')
        self.assertEqual(e.result('entropy(Die) = 2.585', True)['status'], 'REFUTED')

    def test_invalid_tables(self):
        for a, b in [
            ('[4]', '[5]'),
            ('X,Y', 'X,X'),
            ('1, 1,', '0, 0,'),
            ('1/4', '1/3'),
            ('1/4', '-1/4'),
            ('0, 2,', '2,'),
        ]:
            with self.subTest(b=b), self.assertRaises(ValueError):
                parse(BASE.replace(a, b))

    def test_unrelated(self):
        with self.assertRaisesRegex(ValueError, 'shared joint'):
            load(
                BASE
                + """random_variables:
  Z:
    distribution[1]{value,probability}:
      0, 1
evaluate:
  bad: mutual_information(X,Z)
""",
            )

    def test_invalid_arguments(self):
        e = load(BASE)
        for s in [
            'entropy(X,Y)',
            'entropy(Z)',
            'joint_entropy(X)',
            'conditional_entropy(X,Y)',
            'information_gain(X given )',
        ]:
            with self.assertRaises(ValueError):
                e.result(s)

    def test_cli(self):
        for op, args, result in [
            ('entropy', 'X', '1 bit'),
            ('joint-entropy', 'X and Y', '2 bits'),
            ('conditional-entropy', 'X given Y', '1/2 bits'),
            ('mutual-information', 'X and Y', '1/2 bits'),
            ('information-gain', 'X from Y', '1/2 bits'),
        ]:
            self.assertEqual(
                invoke('information', op, str(FILE), *args.split()),
                (0, result + '\n', ''),
            )
            self.assertIn('usage:', invoke('information', op, '--help')[1])
        self.assertEqual(
            invoke('information', 'information-gain', str(FILE), 'X', 'given', 'Y')[0],
            2,
        )
        self.assertEqual(invoke('prove', str(FILE))[1].count('PROVED goal'), 10)

    def test_repl(self):
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/information.repl').read_text(),
        )
        self.assertEqual((code, err), (0, ''))
        self.assertIn('gain = 1/2 bits', out)
        self.assertIn(':information entropy X', out)
