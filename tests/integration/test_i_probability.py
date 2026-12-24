"""
:mod:`tests.integration.test_i_probability` module.

Test finite probability and symbolic event identities.

Notes
-----
Distinguish zero probability from impossibility.
"""

from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import pytest

from modellang_core import (
    Database,
    decode_probability,
    encode_probability,
    parse,
    serialize,
)
from modellang_core.probability import Engine, engine
from tests.support.cli import cli_error, cli_output, invoke_json
from tests.support.headers import compatibility_header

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


def calculate(s: str) -> Engine:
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
    assert hasattr(facts, 'schema')
    return engine(facts.schema, n)


# !SECTION


# SECTION: TESTS


class TestProbability:
    """Exercise finite probability and symbolic event identities."""

    def test_weather(self: Self) -> None:
        """Calculate event probabilities for the weather example."""
        e = calculate(W)
        assert isinstance(e.data['evaluations'], dict)
        assert [v['value'] for v in e.data['evaluations'].values()] == [
            '1/5',
            '4/5',
            '1/2',
            '2/5',
        ]
        assert e.value('probability(Warm and Overcast)') == F(3, 10)
        assert e.value('probability(Warm or Overcast)') == 1
        assert e.value('probability(not Raining)') == F(4, 5)
        assert not e.assertion('independent(Warm, Raining)')

    def test_die_normalization(self: Self) -> None:
        """Prove the fair case before rejecting excess probability mass."""
        die = Path('modellang_core/stdlib/probability.model').read_text(
            encoding='utf-8',
        )
        source = die + 'theorems:\n  even: probability(die,Even) = 1/2\n'
        output = cli_output('run', '-', source=source)
        assert 'PROVED theorem StdProbability.even' in output
        error = cli_error('run', '-', source=source.replace('1/6', '1/5'))
        assert 'probabilities must be nonnegative and sum to one' in error

    def test_invalid_modal_expression(self: Self) -> None:
        """Reject a two-argument probability call in modal evaluation."""
        source = 'ontology: Example\nversion: 1\nevaluate:\n  p: probability(die,Even)'
        error = cli_error('run', '-', source=source)
        assert 'invalid modal expression' in error

    def test_distribution(self: Self) -> None:
        """Validate a finite probability distribution."""
        e = calculate(D)
        assert e.value('expectation(Die)') == F(7, 2)
        assert e.value('variance(Die)') == F(35, 12)
        assert e.value('standard_deviation(Die)') ** 2 == F(35, 12)

    @pytest.mark.parametrize(
        's',
        [
            D.replace('distribution[6]', 'distribution[7]'),
            D.replace('2, 1/6', '1, 1/6'),
            D.replace('3, 1/6', '3, 0'),
            D.replace('1/6', '1/0'),
            W.replace('0.20', '0.21'),
            W.replace('0.20', '-0.20'),
            W.replace('    weight: 0.20\n', ''),
            W.replace('complete', 'open'),
            W.replace('given Overcast', 'given Absent'),
        ],
    )
    def test_rejections(
        self: Self,
        s: str,
    ) -> None:
        """
        Reject malformed probability declarations.

        Parameters
        ----------
        s : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(s)

    def test_probability_zero_possible(self: Self) -> None:
        """Distinguish zero probability from logical impossibility."""
        s = (
            W.split('evaluate:')[0].replace('0.20', '0').replace('0.50', '0.70')
            + 'accessibility:\n  Sunny: [Rainy]\n'
        )
        with Database(':memory:') as db:
            db.load(s)
            assert db.probability('Weather', 'probability(Raining)')['value'] == '0'
            assert (
                db.modal('Weather', 'Sunny', 'possibly Raining')['status'] == 'PROVED'
            )

    def test_open_world(self: Self) -> None:
        """Preserve uncertainty in an open model."""
        s = W.split('evaluate:')[0].replace('complete', 'open')
        e = calculate(s)
        assert e.value('probability(Raining or not Raining)') == 1
        with pytest.raises(ValueError, match='undetermined'):
            e.value('probability(Raining)')

    def test_independence(self: Self) -> None:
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
        proofs = calculate(source).data['proofs']
        assert isinstance(proofs, list)
        assert proofs[0]['status'] == 'PROVED'

    def test_posterior(self: Self) -> None:
        """Calculate a posterior probability."""
        e = calculate(B)
        assert e.value('posterior(Manufacturing)') == F(19, 68)
        trace = e.trace[-1]
        assert trace['source'] == 'Illustrative inspection model'
        assert trace['steps'][0]['normalizer'] == '17/250'

    def test_negative_evidence(self: Self) -> None:
        """Condition on negative evidence."""
        e = calculate(B.replace('- Alarm', '- not Alarm'))
        assert e.value('posterior(Manufacturing)') == F(1, 932)

    def test_multiple_evidence(self: Self) -> None:
        """Combine multiple observations."""
        s = B.replace(
            '    evidence:',
            '      Light:\n        Defective: 1/2\n        not Defective: 1/4\n    evidence:',
        ).replace('- Alarm', '- Alarm\n      - Light')
        with pytest.raises(ValueError, match='conditional independence'):
            parse(s)
        s = s.replace(
            '    evidence:',
            '    conditionally_independent: true\n    evidence:',
        )
        assert calculate(s).value('posterior(Manufacturing)') == F(38, 87)
        with pytest.raises(ValueError, match='repeated evidence'):
            parse(s.replace('- Light', '- Alarm'))

    @pytest.mark.parametrize(
        's',
        (
            B.replace('0.02', '1.01'),
            B.replace('0.95', '0').replace('0.05', '0'),
            B.replace('        not Defective: 0.05\n', ''),
            B.replace('- Alarm', '- Other'),
        ),
    )
    def test_invalid_bayes(
        self: Self,
        s: str,
    ) -> None:
        """
        Reject invalid Bayesian inputs.

        Parameters
        ----------
        s : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(s)

    def test_symbolic(self: Self) -> None:
        """Check symbolic probability identities."""
        items = calculate(IDENTITIES).data['proofs']
        assert isinstance(items, list)
        assert len(items) == 6
        assert all(
            i['status'] == 'PROVED' and i['method'] == 'symbolic event masses'
            for i in items
        )

    def test_counterexample(self: Self) -> None:
        """Produce a counterexample to a probability claim."""
        proofs = calculate(IDENTITIES + '  - independent(A, B)\n').data['proofs']
        assert isinstance(proofs, list)
        r = proofs[-1]
        assert r['status'] == 'REFUTED'
        rows = r['trace'][-1]['counterexample']

        def prob(*keys: str) -> F | int:
            """
            Sum the weights of rows matching the requested keys.

            Parameters
            ----------
            *keys : str
                Conditions used to select probability rows.

            Returns
            -------
            Fraction or int
                Combined probability of the selected rows.
            """
            return sum(
                F(item['weight'])
                for item in rows
                if all(item['events'][k] for k in keys)
            )

        assert prob() == 1
        assert prob('A', 'B') != prob('A') * prob('B')

    def test_english(self: Self) -> None:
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
            assert encode_probability(decode_probability(f)) == (f)
        assert encode_probability(samples[0]) == 'probability(Raining) = 3/10'
        with pytest.raises(ValueError):
            encode_probability('There is a 101% chance of rain.')

    def test_claims(self: Self) -> None:
        """Check probabilistic proof obligations."""
        p = parse(C)
        assert not p[1]
        claims = p[1].schema['probability']['Interpretations']['claims']
        assert len({item['expression'] for item in claims.values()}) == 9
        assert all(not item['asserted'] for item in claims.values())
        with Database(':memory:') as db:
            db.load(C)
            assert db.proof(1) == {}
            assert (
                db.export('Interpretations', fmt='json')['ir']['probability'][
                    'Interpretations'
                ]['claims']
                == claims
            )

    def test_query(self: Self) -> None:
        """Query a stored probability expression."""
        with Database(':memory:') as db:
            db.load(W)
            assert db.query(Q)['rows'] == [['Warm'], ['Clear'], ['Overcast']]
            assert db.query(Q.replace('?event)', '?event given Overcast)'))[
                'probabilities'
            ] == {'Overcast': '1', 'Warm': '3/5'}
            assert db.query(Q + ' LIMIT 1')['rows'] == [['Warm']]
            assert 'plan' in db.query(Q, plan=True)

    def test_history(self: Self) -> None:
        """Compare results across revisions."""
        with Database(':memory:') as db:
            rev = db.load(W)
            db.load(
                W.split('prove:')[0].replace('0.20', '0.10').replace('0.30', '0.40'),
            )
            assert (
                db.query(Q.replace(' WHERE', ' AS OF 1 WHERE'))['probabilities']['Warm']
                == '4/5'
            )
            assert db.probability('Weather', 'probability(Raining)')['value'] == '1/10'
            assert (
                db.probability('Weather', 'probability(Raining)', at=rev['created'])[
                    'value'
                ]
                == '1/5'
            )
            with pytest.raises(ValueError):
                db.load(W.replace('0.20', '0.21'))
            assert len(db.history()) == 2

    def test_db_cli(self: Self) -> None:
        """Run database probability commands."""
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'inspection.modeldb'
            with Database(path, create=True) as db:
                db.load(B)
            result = invoke_json(
                dict,
                'db',
                'probability',
                path,
                'Quality',
                'posterior(Manufacturing)',
                '--at',
                '1',
            )
            assert result['value'] == '19/68'

    def test_approximation(self: Self) -> None:
        """Check approximate numeric output."""
        result = invoke_json(
            dict,
            'probability',
            'explain',
            ROOT / 'manufacturing.model',
            'posterior(Manufacturing)',
            '--digits',
            '6',
        )
        assert result['approximation']['value'] == '0.279412'
        assert result['value'] == '19/68'

    def test_examples(self: Self) -> None:
        """Run the probability examples."""
        for s in (W, B, D, IDENTITIES):
            cli_output('prove', '-', source=serialize(parse(s)))
            with pytest.raises(ValueError):
                parse(s.replace('version: 1', compatibility_header(20)))

    def test_combined(self: Self) -> None:
        """Combine probability and other reasoning modes."""
        s = D.replace(
            'evaluate:',
            'classes:\n  - Person\ninstances:\n  Ada: Person\nevaluate:\n  sumExample: 2 + 3',
        ).replace('prove:', 'prove:\n  - Ada is_a Person')
        out = cli_output('run', '-', source=s)
        assert 'sumExample = 5' in out
        assert out.count('PROVED') == 3


# !SECTION
