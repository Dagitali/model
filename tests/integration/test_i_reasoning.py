"""
:mod:`tests.integration.test_i_reasoning` module.

Test the shared reasoning request contract.

Notes
-----
Compare outcomes across engines, command interfaces and SDK v1.
"""

import json
from pathlib import Path
from typing import Self

import pytest

from modellang_core import v1
from modellang_core.protocol import dispatch
from tests.support.cli import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'examples/reasoning.model'
LOGIC = ROOT / 'examples/negation.model'
SRC = FILE.read_text()
MIX = 'entropy(Sunny) = 2 * probability(Sunny)'


# !SECTION


# SECTION: TESTS


class TestReasoning:
    """Exercise the shared reasoning request contract."""

    def test_combined(self: Self) -> None:
        """Combine reasoning requests in one model."""
        r = v1.infer('prove', MIX, source=SRC)
        assert r['engines'] == ['information', 'probability']
        assert r['status'] == 'PROVED'
        assert r['evidence'][0]['unit'] == 'bits'
        assert r['evidence'][1]['worlds'] == {'Clear': '1/2'}
        assert r['evidence'][-1] == dict(left='1', operator='=', right='1')
        assert (
            v1.infer('prove', MIX.replace('2 *', '3 *'), source=SRC)['status']
            == 'REFUTED'
        )

    def test_interfaces(self: Self) -> None:
        """Compare results across client interfaces."""
        expected = v1.infer('prove', MIX, file=FILE)
        code, out, err = invoke('infer', 'prove', str(FILE), MIX, '--json')
        assert (code, err) == (0, '')
        assert json.loads(out) == expected
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=f':infer prove {MIX} --json\n:quit\n',
        )
        assert (code, err) == (0, '')
        assert json.loads(out) == expected
        assert (
            dispatch(
                dict(
                    version=1,
                    id='1',
                    method='infer',
                    params=dict(operation='prove', expression=MIX, source=SRC),
                ),
            )['result']
            == expected
        )

    def test_entailment(self: Self) -> None:
        """Check logical entailment."""
        for goal, status in [
            ('Tile is_a Square', 'PROVED'),
            ('Tile is_a Circle', 'DISPROVED'),
            ('Tile is_a Blue', 'UNKNOWN'),
        ]:
            r = v1.infer('prove', goal, file=LOGIC)
            assert r['status'] == status
            assert (
                r['evidence'][0]['explanation']
                == v1.ask(
                    goal,
                    file=LOGIC,
                )['explanation']
            )
            assert invoke('infer', 'prove', str(LOGIC), goal)[0] == int(
                status != 'PROVED',
            )

    def test_query(self: Self) -> None:
        """Project query bindings."""
        for query in ['?x where ?x is_a Square', '?x where ?x is_a Circle']:
            r = v1.infer('select', query, file=LOGIC)
            assert r['rows'] == v1.select(query, file=LOGIC)['rows']
            assert r['columns'] == ['?x']
            assert r['status'] == 'ANSWERED'

    def test_category(self: Self) -> None:
        """Evaluate a category request."""
        r = v1.infer(
            'prove',
            'flip is_a cat.Isomorphism',
            file=ROOT / 'examples/math/category.model',
        )
        assert r['status'] == 'PROVED'

    def test_modal(self: Self) -> None:
        """Evaluate a modal request."""
        assert (
            v1.infer('prove', 'Sunny', engine='modal', source=SRC)['status'] == 'PROVED'
        )
        r = v1.infer('prove', 'Sunny', world='Overcast', source=SRC)
        assert r['status'] == 'REFUTED'
        assert 'countermodel' in r['evidence'][0]
        r = v1.infer(
            'prove',
            'Bob knows Raining',
            file=ROOT / 'examples/modal/agents.model',
        )
        assert r['evidence'][0]['alternatives'][0]['worlds'] == ['Actual', 'Dry']

    def test_causal(self: Self) -> None:
        """Evaluate an intervention request."""
        r = v1.infer(
            'evaluate',
            'effect(Shop, Promotion on Sale)',
            engine='causal',
            file=ROOT / 'examples/probability/causal.model',
        )
        assert r['value'] == '1/5'
        assert 'treated' in r['evidence'][0]

    def test_symbolic(self: Self) -> None:
        """Check a symbolic request."""
        r = v1.infer(
            'prove',
            'probability(A) >= 0',
            source='ontology: Events\nversion: 1\n',
        )
        assert r['status'] == 'PROVED'
        assert r['method'] == 'symbolic event masses'

    def test_explicit(self: Self) -> None:
        """Honor explicit engine selection."""
        for engine, expr, value in [
            ('fuzzy', 'degree(Warm, 24)', '3/5'),
            ('probability', 'probability(Sunny)', '1/2'),
            ('information', 'entropy(Sunny)', '1'),
        ]:
            r = v1.infer('evaluate', expr, source=SRC, engine=engine)
            assert r == v1.infer('evaluate', expr, source=SRC)
            assert r['value'] == value
            assert r['status'] == 'EVALUATED'

    def test_rejected(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Reject unsupported reasoning requests.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for op, expr, kw, code in [
            ('prove', MIX, dict(engine='information'), 'ENGINE_MISMATCH'),
            ('prove', 'degree(Warm, 24) = probability(Sunny)', {}, 'ENGINE_MISMATCH'),
            ('evaluate', 'entropy(Sunny)', dict(world='Clear'), 'ENGINE_MISMATCH'),
            (
                'select',
                '?x where ?x is_a Square',
                dict(engine='modal'),
                'ENGINE_MISMATCH',
            ),
            ('prove', 'Sunny', dict(world='Missing'), 'MODEL_ERROR'),
            ('prove', 'Sunny', dict(engine='other'), 'INVALID_PARAMS'),
            ('prove', 'Sunny\nfacts:', {}, 'INVALID_PARAMS'),
            ('bad', 'Sunny', {}, 'INVALID_PARAMS'),
            ('evaluate', 'entropy(', {}, 'MODEL_ERROR'),
        ]:
            with subtests.test(expr=expr), pytest.raises(v1.SDKError) as cm:
                v1.infer(op, expr, source=SRC, **kw)
            assert cm.value.code == code

    def test_diagnostics(self: Self) -> None:
        """Preserve reasoning diagnostics."""
        code, out, err = invoke(
            'infer',
            'evaluate',
            str(FILE),
            'entropy(Sunny)',
            '--engine',
            'logic',
            '--json',
        )
        assert (code, out) == (2, '')
        assert json.loads(err)['error']['code'] == 'ENGINE_MISMATCH'
        for key in ('other', 'query'):
            params = dict(operation='prove', expression=MIX, source=SRC)
            params[key] = 'bad'
            r = dispatch(dict(version=1, id='1', method='infer', params=params))
            assert r['error']['code'] == 'INVALID_PARAMS'

    def test_help(self: Self) -> None:
        """Display inference help."""
        for op in ['prove', 'evaluate', 'select']:
            assert '--engine' in invoke('infer', op, '--help')[1]
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/reasoning.repl').read_text(),
        )
        assert (code, err) == (0, '')
        assert 'PROVED [information, probability]' in out
        assert ':infer select' in out

    def test_json_usage_error(self: Self) -> None:
        """Return structured errors for invalid JSON requests."""
        code, out, err = invoke('infer', 'prove', '--json')
        assert (code, out) == (2, '')
        assert json.loads(err)['error']['code'] == 'INVALID_PARAMS'

    def test_repl_recovery(self: Self) -> None:
        """Recover the REPL after a failed request."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=':infer evaluate entropy(Sunny) --engine fuzzy --json\n:infer evaluate degree(Warm, 24) --json\n:quit\n',
        )
        assert code == 0
        assert json.loads(err)['error']['code'] == 'ENGINE_MISMATCH'
        assert json.loads(out)['value'] == '3/5'


# !SECTION
