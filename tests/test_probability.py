"""
:mod:`tests.test_probability` module.

Test finite probability and symbolic event identities.

Notes
-----
Distinguish zero probability from impossibility.
"""

import json
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import (
    Database,
    decode_probability,
    encode_probability,
    parse,
    serialize,
)
from modellang_core.probability import engine
from tests.support.headers import compatibility_header
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path('examples/probability')
W = (ROOT / 'weather.model').read_text()
D = (ROOT / 'dice.model').read_text()
B = (ROOT / 'manufacturing.model').read_text()
IDENTITIES = (ROOT / 'identities.model').read_text()
C = (ROOT / 'claims.model').read_text()
Q = 'SELECT ?event FROM Weather WHERE probability(?event) >= 0.50 ORDER BY probability(?event) DESC'


# !SECTION


# SECTION: FUNCTIONS


def calculate(s):
    """
    Select the probability engine for the compiled schema.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    Engine
        Calculator bound to the example schema.
    """
    n, facts, _, _ = parse(s)
    return engine(facts.schema, n)


# !SECTION


# SECTION: TESTS


class ProbabilityTests(TestCase):
    """Exercise finite probability and symbolic event identities."""

    def test_weather(self):
        """Calculate event probabilities for the weather example."""
        e = calculate(W)
        self.assertEqual(
            [v['value'] for v in e.data['evaluations'].values()],
            ['1/5', '4/5', '1/2', '2/5'],
        )
        self.assertEqual(e.value('probability(Warm and Overcast)'), F(3, 10))
        self.assertEqual(e.value('probability(Warm or Overcast)'), 1)
        self.assertEqual(e.value('probability(not Raining)'), F(4, 5))
        self.assertFalse(e.assertion('independent(Warm, Raining)'))

    def test_distribution(self):
        """Validate a finite probability distribution."""
        e = calculate(D)
        self.assertEqual(e.value('expectation(Die)'), F(7, 2))
        self.assertEqual(e.value('variance(Die)'), F(35, 12))
        self.assertEqual(e.value('standard_deviation(Die)') ** 2, F(35, 12))

    def test_rejections(self):
        """Reject malformed probability declarations."""
        for s in [
            D.replace('distribution[6]', 'distribution[7]'),
            D.replace('2, 1/6', '1, 1/6'),
            D.replace('3, 1/6', '3, 0'),
            D.replace('1/6', '1/0'),
            W.replace('0.20', '0.21'),
            W.replace('0.20', '-0.20'),
            W.replace('    weight: 0.20\n', ''),
            W.replace('complete', 'open'),
            W.replace('given Overcast', 'given Absent'),
        ]:
            with self.subTest(source=s), self.assertRaises(ValueError):
                parse(s)

    def test_probability_zero_possible(self):
        """Distinguish zero probability from logical impossibility."""
        s = (
            W.split('evaluate:')[0].replace('0.20', '0').replace('0.50', '0.70')
            + 'accessibility:\n  Sunny: [Rainy]\n'
        )
        with Database(':memory:') as db:
            db.load(s)
            self.assertEqual(
                db.probability('Weather', 'probability(Raining)')['value'],
                '0',
            )
            self.assertEqual(
                db.modal('Weather', 'Sunny', 'possibly Raining')['status'],
                'PROVED',
            )

    def test_open_world(self):
        """Preserve uncertainty in an open model."""
        s = W.split('evaluate:')[0].replace('complete', 'open')
        e = calculate(s)
        self.assertEqual(e.value('probability(Raining or not Raining)'), 1)
        with self.assertRaisesRegex(ValueError, 'undetermined'):
            e.value('probability(Raining)')

    def test_independence(self):
        """Check event independence."""
        source = """ontology: Coins
version: 1
modal:
  valuation: complete
worlds:
  HH:
    weight: 1/4
    facts: [A, B]
  HT:
    weight: 1/4
    facts: [A]
  TH:
    weight: 1/4
    facts: [B]
  TT:
    weight: 1/4
    facts: []
prove:
  - independent(A, B)
"""
        self.assertEqual(calculate(source).data['proofs'][0]['status'], 'PROVED')

    def test_posterior(self):
        """Calculate a posterior probability."""
        e = calculate(B)
        self.assertEqual(e.value('posterior(Manufacturing)'), F(19, 68))
        trace = e.trace[-1]
        self.assertEqual(trace['source'], 'Illustrative inspection model')
        self.assertEqual(trace['steps'][0]['normalizer'], '17/250')

    def test_negative_evidence(self):
        """Condition on negative evidence."""
        e = calculate(B.replace('- Alarm', '- not Alarm'))
        self.assertEqual(e.value('posterior(Manufacturing)'), F(1, 932))

    def test_multiple_evidence(self):
        """Combine multiple observations."""
        s = B.replace(
            '    evidence:',
            '      Light:\n        Defective: 1/2\n        not Defective: 1/4\n    evidence:',
        ).replace('- Alarm', '- Alarm\n      - Light')
        with self.assertRaisesRegex(ValueError, 'conditional independence'):
            parse(s)
        s = s.replace(
            '    evidence:',
            '    conditionally_independent: true\n    evidence:',
        )
        self.assertEqual(calculate(s).value('posterior(Manufacturing)'), F(38, 87))
        with self.assertRaisesRegex(ValueError, 'repeated evidence'):
            parse(s.replace('- Light', '- Alarm'))

    def test_invalid_bayes(self):
        """Reject invalid Bayesian inputs."""
        for s in (
            B.replace('0.02', '1.01'),
            B.replace('0.95', '0').replace('0.05', '0'),
            B.replace('        not Defective: 0.05\n', ''),
            B.replace('- Alarm', '- Other'),
        ):
            with self.subTest(source=s), self.assertRaises(ValueError):
                parse(s)

    def test_symbolic(self):
        """Check symbolic probability identities."""
        items = calculate(IDENTITIES).data['proofs']
        self.assertEqual(len(items), 6)
        self.assertTrue(
            all(
                i['status'] == 'PROVED' and i['method'] == 'symbolic event masses'
                for i in items
            ),
        )

    def test_counterexample(self):
        """Produce a counterexample to a probability claim."""
        r = calculate(IDENTITIES + '  - independent(A, B)\n').data['proofs'][-1]
        self.assertEqual(r['status'], 'REFUTED')
        rows = r['trace'][-1]['counterexample']

        def prob(*keys):
            """
            Sum the weights of rows matching the requested keys.

            Parameters
            ----------
            *keys : str
                Conditions used to select probability rows.

            Returns
            -------
            Fraction
                Combined probability of the selected rows.
            """
            return sum(
                F(item['weight'])
                for item in rows
                if all(item['events'][k] for k in keys)
            )

        self.assertEqual(prob(), 1)
        self.assertNotEqual(prob('A', 'B'), prob('A') * prob('B'))

    def test_english(self):
        """Translate probability statements."""
        samples = [
            'There is a 30% chance of rain.',
            'Rain is more likely than snow.',
            'A and B are independent.',
            'Given that it is cloudy, rain is likely.',
            'The expected value of X is five.',
            'A is twice as likely as B.',
        ]
        for s in samples:
            f = encode_probability(s)
            self.assertEqual(encode_probability(decode_probability(f)), f)
        self.assertEqual(encode_probability(samples[0]), 'probability(Raining) = 3/10')
        with self.assertRaises(ValueError):
            encode_probability('There is a 101% chance of rain.')

    def test_claims(self):
        """Check probabilistic proof obligations."""
        p = parse(C)
        self.assertFalse(p[1])
        claims = p[1].schema['probability']['Interpretations']['claims']
        self.assertEqual(len({item['expression'] for item in claims.values()}), 9)
        self.assertTrue(all(not item['asserted'] for item in claims.values()))
        with Database(':memory:') as db:
            db.load(C)
            self.assertEqual(db.proof(1), {})
            self.assertEqual(
                db.export('Interpretations', fmt='json')['ir']['probability'][
                    'Interpretations'
                ]['claims'],
                claims,
            )

    def test_query(self):
        """Query a stored probability expression."""
        with Database(':memory:') as db:
            db.load(W)
            self.assertEqual(db.query(Q)['rows'], [['Warm'], ['Clear'], ['Overcast']])
            self.assertEqual(
                db.query(Q.replace('?event)', '?event given Overcast)'))[
                    'probabilities'
                ],
                {'Overcast': '1', 'Warm': '3/5'},
            )
            self.assertEqual(db.query(Q + ' LIMIT 1')['rows'], [['Warm']])
            self.assertIn('plan', db.query(Q, plan=True))

    def test_history(self):
        """Compare results across revisions."""
        with Database(':memory:') as db:
            rev = db.load(W)
            db.load(
                W.split('prove:')[0].replace('0.20', '0.10').replace('0.30', '0.40'),
            )
            self.assertEqual(
                db.query(Q.replace(' WHERE', ' AS OF 1 WHERE'))['probabilities'][
                    'Warm'
                ],
                '4/5',
            )
            self.assertEqual(
                db.probability('Weather', 'probability(Raining)')['value'],
                '1/10',
            )
            self.assertEqual(
                db.probability('Weather', 'probability(Raining)', at=rev['created'])[
                    'value'
                ],
                '1/5',
            )
            with self.assertRaises(ValueError):
                db.load(W.replace('0.20', '0.21'))
            self.assertEqual(len(db.history()), 2)

    def test_db_cli(self):
        """Run database probability commands."""
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'inspection.modeldb'
            with Database(path, create=True) as db:
                db.load(B)
            code, out, err = invoke(
                'db',
                'probability',
                str(path),
                'Quality',
                'posterior(Manufacturing)',
                '--at',
                '1',
            )
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)['value'], '19/68')

    def test_approximation(self):
        """Check approximate numeric output."""
        code, out, err = invoke(
            'probability',
            'explain',
            str(ROOT / 'manufacturing.model'),
            'posterior(Manufacturing)',
            '--digits',
            '6',
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)['approximation']['value'], '0.279412')
        self.assertEqual(json.loads(out)['value'], '19/68')

    def test_examples(self):
        """Run the probability examples."""
        for s in (W, B, D, IDENTITIES):
            code, out, err = invoke('prove', '-', source=serialize(parse(s)))
            self.assertEqual(code, 0, err + out)
            with self.assertRaises(ValueError):
                parse(s.replace('version: 1', compatibility_header(20)))

    def test_combined(self):
        """Combine probability and other reasoning modes."""
        s = D.replace(
            'evaluate:',
            'classes:\n  - Person\ninstances:\n  Ada: Person\nevaluate:\n  sumExample: 2 + 3',
        ).replace('prove:', 'prove:\n  - Ada is_a Person')
        code, out, err = invoke('run', '-', source=s)
        self.assertEqual(code, 0, err + out)
        self.assertIn('sumExample = 5', out)
        self.assertEqual(out.count('PROVED'), 3)


# !SECTION
