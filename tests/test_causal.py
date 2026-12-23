"""
:mod:`tests.test_causal` module.

Test conditioning and intervention in causal models.

Notes
-----
Cover confounding, hidden variables and evidence with zero support.
"""

from fractions import Fraction as F
from itertools import product
from pathlib import Path
from unittest import TestCase

from modellang_core import parse
from modellang_core.causal import worlds
from modellang_core.probability import engine
from tests.support.headers import compatibility_header
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'examples/probability/causal.model'
SRC = FILE.read_text(encoding='utf8')
GRAPH = SRC.split('evaluate:')[0]


# !SECTION


# SECTION: FIXTURES


def calculator(src=GRAPH):
    """
    Build the calculation engine for a causal example.

    Parameters
    ----------
    src : str, optional
        Source text to interpret.

    Returns
    -------
    Engine
        Calculator bound to the example graph.
    """
    name, facts, _, _ = parse(src)
    return engine(facts.schema, name)


# !SECTION


# SECTION: TESTS


class CausalTests(TestCase):
    """Exercise conditioning and intervention in causal models."""

    def test_confounding(self):
        """Distinguish confounding from a causal effect."""
        e = calculator(SRC)
        self.assertEqual(
            [x['value'] for x in e.data['evaluations'].values()],
            ['3/4', '3/5', '2/5', '3/5', '1/5'],
        )
        self.assertEqual([x['status'] for x in e.data['proofs']], ['PROVED'] * 7)
        self.assertEqual(e.value('causal(Shop, Demand given Promotion)'), F(3, 4))
        self.assertEqual(e.value('causal(Shop, Demand given do(Promotion))'), F(1, 2))

    def test_world_mass(self):
        """Check the total mass of enumerated worlds."""
        graph = calculator().data['causal']['Shop']
        for bits in product((None, 0, 1), repeat=3):
            fixed = {
                k: v
                for k, v in zip(graph['order'], bits, strict=False)
                if v is not None
            }
            rows = list(worlds(graph, fixed))
            self.assertEqual(sum(p for _, p in rows), 1)
            self.assertTrue(all(fixed.items() <= row.items() for row, _ in rows))

    def test_order_and_mixed_evidence(self):
        """Handle reordered queries and mixed evidence."""
        e = calculator(GRAPH.replace('      Demand: 1/2\n', '') + '      Demand: 1/2\n')
        self.assertEqual(
            e.value('causal(Shop, Sale given do(Promotion), Demand)'),
            F(9, 10),
        )
        self.assertEqual(
            e.value('causal(Shop, Sale given do(not Demand), do(Promotion))'),
            F(3, 10),
        )
        self.assertEqual(e.value('causal(Shop, Sale)'), F(1, 2))

    def test_zero_support(self):
        """Handle conditioning events with zero support."""
        e = calculator(GRAPH.replace('0: 1/4', '0: 0'))
        self.assertEqual(e.value('causal(Shop, Sale given do(Promotion))'), F(3, 5))
        with self.assertRaisesRegex(ValueError, 'no observational support'):
            e.value('effect(Shop, Promotion on Sale)')
        with self.assertRaisesRegex(ValueError, 'zero probability'):
            e.value('causal(Shop, Sale given Promotion, not Demand)')

    def test_hidden(self):
        """Check the effect of hidden variables."""
        e = calculator(
            GRAPH.replace('    variables:', '    hidden: [Demand]\n    variables:'),
        )
        self.assertEqual(e.value('causal(Shop, Sale given do(Promotion))'), F(3, 5))
        for expr in (
            'effect(Shop, Promotion on Sale)',
            'causal(Shop, Demand)',
            'causal(Shop, Sale given do(Demand))',
            'adjusted(Shop, Sale given Promotion)',
        ):
            with self.assertRaisesRegex(ValueError, 'hidden'):
                e.value(expr)

    def test_unconfounded(self):
        """Check adjustment without confounding."""
        e = calculator(GRAPH.replace('1/4', '1/2').replace('3/4', '1/2'))
        self.assertEqual(
            e.value('causal(Shop, Sale given Promotion)'),
            e.value('causal(Shop, Sale given do(Promotion))'),
        )
        self.assertEqual(e.value('effect(Shop, Demand on Promotion)'), 0)

    def test_negative_effect(self):
        """Preserve the sign of a negative effect."""
        e = calculator(
            GRAPH.replace('01: 3/10', '01: 0').replace('11: 9/10', '11: 1/2'),
        )
        self.assertEqual(e.value('effect(Shop, Promotion on Sale)'), F(-3, 20))

    def test_mediation(self):
        """Check a mediated causal effect."""
        src = (
            GRAPH.split('    variables:')[0]
            + """    variables:
      X: 0.5
      M given X:
        0: 0
        1: 1
      Y given M:
        0: 1/5
        1: 4/5
"""
        )
        e = calculator(src)
        self.assertEqual(e.value('effect(Shop, X on Y)'), F(3, 5))
        self.assertEqual(e.value('causal(Shop, Y given do(X), do(not M))'), F(1, 5))

    def test_bad_graphs(self):
        """Reject malformed causal graphs."""
        for a, b in [
            ('Demand: 1/2', 'Demand given Sale:\n        0: 1/2\n        1: 1/2'),
            ('1/2', '2'),
            ('3/4', '1/0'),
            ('Demand, Promotion', 'Demand, Demand'),
            ('given Demand:', 'given Missing:'),
            ('        11: 9/10\n', ''),
            ('01:', '02:'),
            ('01:', '1:'),
            ('variables:', 'hidden: [Missing]\n    variables:'),
            ('version: 1', compatibility_header(26)),
        ]:
            with self.subTest(b=b), self.assertRaises(ValueError):
                calculator(GRAPH.replace(a, b))
        with self.assertRaisesRegex(ValueError, 'at most 12'):
            calculator(GRAPH + ''.join(f'      V{i}: 0\n' for i in range(10)))

    def test_bad_queries(self):
        """Reject invalid causal requests."""
        e = calculator()
        for expr in (
            'causal(Shop, Bad)',
            'causal(Bad, Sale)',
            'causal(Shop, Sale given Demand, do(not Demand))',
            'effect(Shop, Sale on Sale)',
            'adjusted(Shop, Sale given do(Demand))',
            'causal(Shop, Sale given )',
            'causal(Shop, Sale given do(X))',
        ):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                e.value(expr)

    def test_refutation(self):
        """Refute a false causal claim."""
        result = calculator().result('effect(Shop, Promotion on Sale) = 1/2', True)
        self.assertEqual(result['status'], 'REFUTED')
        self.assertEqual(result['trace'][0]['treated']['parents'], ['Demand'])
        self.assertEqual(result['trace'][0]['untreated']['interventional'], '2/5')

    def test_two_graphs(self):
        """Keep two causal graphs separate."""
        e = calculator(GRAPH + '  Second:\n    variables:\n      Sale: 1/4\n')
        self.assertEqual(e.value('causal(Shop, Sale) - causal(Second, Sale)'), F(1, 4))

    def test_cli(self):
        """Run causal queries through the CLI."""
        self.assertIn('Demand → Promotion', invoke('causal', 'report', str(FILE))[1])
        for op, expr, result in [
            ('query', 'Sale given Promotion', '3/4'),
            ('query', 'Sale given do(Promotion)', '3/5'),
            ('adjusted', 'Sale given Promotion', '3/5'),
            ('effect', 'Promotion on Sale', '1/5'),
        ]:
            code, out, err = invoke('causal', op, str(FILE), 'Shop', *expr.split())
            self.assertEqual((code, err, out.splitlines()[0]), (0, '', result))
            self.assertIn(
                'usage: model causal ' + op,
                invoke('causal', op, '--help')[1],
            )
        self.assertEqual(invoke('causal', 'query', str(FILE), 'Shop', 'Missing')[0], 2)
        self.assertEqual(invoke('prove', str(FILE))[1].count('PROVED goal'), 7)

    def test_repl(self):
        """Inspect causal results interactively."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/causal.repl').read_text(),
        )
        self.assertEqual((code, err), (0, ''))
        for phrase in [
            'observed = 3/4',
            'promoted = 3/5',
            'causal_effect = 1/5',
            '"parents": ["Demand"]',
        ]:
            self.assertIn(phrase, out)


# !SECTION
