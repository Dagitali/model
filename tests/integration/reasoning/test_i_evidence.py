"""
:mod:`tests.integration.reasoning.test_i_evidence` module.

Compare exact values, evidence order, and rendered projections.
"""

from typing import Self

from modellang_core import v1
from tests import EXAMPLES
from tests.integration.reasoning import FILE, MIX, SRC
from tests.support.cli import cli_output, invoke_json

# SECTION: CONSTANTS


LOGIC = EXAMPLES / 'negation.model'


# !SECTION


# SECTION: TESTS


class TestEvidence:
    """Compare exact values, evidence order, and rendered projections."""

    def test_combined(self: Self) -> None:
        """Combine reasoning requests in one model."""
        r = v1.infer('prove', MIX, source=SRC)
        assert r['engines'] == ['information', 'probability']
        assert r['status'] == 'PROVED'
        assert r['evidence'][0]['unit'] == 'bits'
        assert r['evidence'][1]['worlds'] == {'Clear': '1/2'}
        assert r['evidence'][-1] == dict(left='1', operator='=', right='1')
        changed = MIX.replace('2 *', '3 *')
        assert v1.infer('prove', changed, source=SRC)['status'] == 'REFUTED'

    def test_entailment(self: Self) -> None:
        """Check logical entailment."""
        for goal, status in [
            ('Tile is_a Square', 'PROVED'),
            ('Tile is_a Circle', 'DISPROVED'),
            ('Tile is_a Blue', 'UNKNOWN'),
        ]:
            r = v1.infer('prove', goal, file=LOGIC)
            assert r['status'] == status
            explanation = v1.ask(goal, file=LOGIC)['explanation']
            assert r['evidence'][0]['explanation'] == explanation
            expected = int(status != 'PROVED')
            text = cli_output('infer', 'prove', LOGIC, goal, expected=expected)
            assert text.startswith(f'{status} [logic] {goal}\n')

    def test_independence(self: Self) -> None:
        """Distinguish a false evaluation from a refuted proof request."""
        expression = 'independent(Sunny, Sunny)'
        result = v1.infer('evaluate', expression, source=SRC)
        assert result['status'] == 'EVALUATED'
        assert result['value'] == 'False'
        proof = invoke_json(
            dict,
            'infer',
            'prove',
            FILE,
            expression,
            '--json',
            expected=1,
        )
        assert proof['status'] == 'REFUTED'
        assert 'value' not in proof
        assert proof['evidence'] == result['evidence']
        assert proof['evidence'][-1] == dict(left='1/2', operator='=', right='1/4')

    def test_query(self: Self) -> None:
        """Project query bindings."""
        for shape, values in [('Square', ['Tile']), ('Circle', [])]:
            query = f'?x where ?x is_a {shape}'
            r = v1.infer('select', query, file=LOGIC)
            assert r['rows'] == v1.select(query, file=LOGIC)['rows']
            assert r['columns'] == ['?x']
            assert r['status'] == 'ANSWERED'
            report = cli_output('infer', 'select', LOGIC, query)
            table = report.partition('Method:')[0].splitlines()
            assert table == [f'ANSWERED [logic] {query}', '?x', *values]


# !SECTION
