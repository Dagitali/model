"""
:mod:`tests.integration.test_i_reasoning` module.

Test the shared reasoning request contract.

Notes
-----
Compare outcomes across engines, command interfaces, and SDK v1.
"""

import json
from typing import Self

import pytest

from modellang_core import v1
from modellang_core.protocol import dispatch
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_error, cli_output, invoke, invoke_json
from tests.support.repl import run_script

# SECTION: CONSTANTS


FILE = EXAMPLES / 'reasoning.model'
LOGIC = EXAMPLES / 'negation.model'
SRC = FILE.read_text(encoding='utf-8')
MIX = 'entropy(Sunny) = 2 * probability(Sunny)'
INFERENCE = dict(operation='prove', expression=MIX, source=SRC)
REQUEST = dict(version=1, id='1', method='infer')
EMPTY = 'ontology: Events\nversion: 1\n'


# !SECTION


# SECTION: TESTS


class TestReasoning:
    """Exercise the shared reasoning request contract."""

    def test_category(self: Self) -> None:
        """Evaluate a category request."""
        path = EXAMPLES / 'math/category.model'
        r = v1.infer('prove', 'flip is_a cat.Isomorphism', file=path)
        assert r['status'] == 'PROVED'

    def test_causal(self: Self) -> None:
        """Evaluate an intervention request."""
        r = v1.infer(
            'evaluate',
            'effect(Shop, Promotion on Sale)',
            engine='causal',
            file=EXAMPLES / 'probability/causal.model',
        )
        assert r['value'] == '1/5'
        assert 'treated' in r['evidence'][0]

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

    def test_diagnostics(self: Self) -> None:
        """Keep structured diagnostics on stderr and reject unknown fields."""
        mismatch = ('evaluate', FILE, 'entropy(Sunny)', '--engine', 'logic')
        for args, expected in [
            (mismatch, 'ENGINE_MISMATCH'),
            (('prove', FILE, 'probability(Sunny) = 1 → Sunny'), 'ENGINE_MISMATCH'),
            (('prove',), 'INVALID_PARAMS'),
        ]:
            code, out, err = invoke('infer', *args, '--json')
            assert (code, out) == (2, '')
            assert json.loads(err)['error']['code'] == expected
        assert 'usage: model infer prove' in cli_error('infer', 'prove')
        for key in ('other', 'query'):
            response = dispatch(REQUEST | {'params': INFERENCE | {key: 'bad'}})
            assert checked_field(response, 'error', dict)['code'] == 'INVALID_PARAMS'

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

    def test_help(self: Self) -> None:
        """Display inference help."""
        for op in ['prove', 'evaluate', 'select']:
            assert '--engine' in cli_output('infer', op, '--help')
        out = run_script('reasoning', FILE)
        assert 'PROVED [information, probability]' in out
        assert ':infer select' in out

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

    def test_interfaces(self: Self) -> None:
        """Compare results across client interfaces."""
        expected = v1.infer('prove', MIX, file=FILE)
        assert invoke_json(dict, 'infer', 'prove', FILE, MIX, '--json') == expected
        script = f':infer prove {MIX} --json\n:quit\n'
        assert invoke_json(dict, 'repl', FILE, source=script) == expected
        assert dispatch(REQUEST | {'params': INFERENCE})['result'] == expected

    def test_modal(self: Self) -> None:
        """Evaluate a modal request."""
        explicit = v1.infer('prove', 'Sunny', engine='modal', source=SRC)
        assert explicit['status'] == 'PROVED'
        r = v1.infer('prove', 'Sunny', world='Overcast', source=SRC)
        assert r['status'] == 'REFUTED'
        assert 'countermodel' in r['evidence'][0]
        path = EXAMPLES / 'modal/agents.model'
        r = v1.infer('prove', 'Bob knows Raining', file=path)
        alternatives = checked_field(r['evidence'][0], 'alternatives', list)
        assert alternatives[0]['worlds'] == ['Actual', 'Dry']

    def test_nested_numeric_event(self: Self) -> None:
        """Locate a numeric call misread as unary membership in a file."""
        source = SRC.replace(
            'forecast: probability(Sunny)',
            'forecast: probability(entropy(Sunny))',
        )
        with pytest.raises(v1.SDKError) as error:
            v1.infer('prove', 'Sunny', source=source)
        diagnostic = error.value.as_dict()
        assert diagnostic['line'] == source.split('forecast:')[0].count('\n') + 1
        assert 'entropy is a numeric function' in diagnostic['message']

    def test_probability_preserves_classical_denial(self: Self) -> None:
        """Keep an explicit denial even when the event has full mass."""
        source = (EXAMPLES / 'logic/profiles.model').read_text(encoding='utf-8')
        source += '\naxioms:\n  denied: ¬Sunny\n'
        comparison = v1.infer('prove', 'probability(Sunny) = 1', source=source)
        assert comparison['status'] == 'PROVED'
        assert v1.infer('prove', 'Sunny', source=source)['status'] == 'DISPROVED'

    def test_profiles(self: Self) -> None:
        """Keep exact numbers and world facts separate from entailment."""
        path = EXAMPLES / 'logic/profiles.model'
        for expression in ('probability(Sunny) = 1', 'degree(Sunny, 20) = 1'):
            assert v1.infer('prove', expression, file=path)['status'] == 'PROVED'
        assert (
            v1.infer('prove', 'Sunny', file=path, world='Clear')['status'] == 'PROVED'
        )
        assert v1.infer('prove', 'Sunny', file=path)['status'] == 'UNKNOWN'
        necessary = v1.infer('prove', 'necessarily Sunny', file=path)
        assert necessary['status'] == 'REFUTED'
        assert 'countermodel' in necessary['evidence'][0]
        with pytest.raises(v1.SDKError, match='Boolean event'):
            v1.infer('evaluate', 'probability(possibly Sunny)', file=path)

    def test_propositions(self: Self) -> None:
        """Prove a bare conclusion and keep unasserted propositions open."""
        path = EXAMPLES / 'logic/propositions.model'
        result = v1.infer('prove', 'Q', file=path)
        assert result['status'] == 'PROVED'
        explanation = result['evidence'][0]['explanation']
        assert 'ModusPonens.premise' in explanation
        assert 'ModusPonens.implication' in explanation
        assert cli_output('infer', 'prove', path, 'Q').startswith('PROVED [logic] Q')
        source = path.read_text(encoding='utf8').replace('  premise: P', '')
        assert v1.ask('Q', source=source)['status'] == 'UNKNOWN'
        assert v1.ask('true xor false', source=EMPTY)['status'] == 'PROVED'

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

    def test_repl_recovery(self: Self) -> None:
        """Recover the REPL after a failed request."""
        code, out, err = invoke(
            'repl',
            FILE,
            source=':infer evaluate entropy(Sunny) --engine fuzzy --json\n'
            ':infer evaluate degree(Warm, 24) --json\n:quit\n',
        )
        assert code == 0
        assert json.loads(err)['error']['code'] == 'ENGINE_MISMATCH'
        assert json.loads(out)['value'] == '3/5'

    def test_standard_input(self: Self) -> None:
        """Keep the same inference evidence for piped and file input."""
        result = invoke_json(dict, 'infer', 'prove', '-', MIX, '--json', source=SRC)
        assert result == v1.infer('prove', MIX, file=FILE)

    def test_standard_input_diagnostic(self: Self) -> None:
        """Locate invalid piped declarations in the JSON diagnostic."""
        error = cli_error(
            'infer',
            'prove',
            '-',
            'Q',
            '--json',
            source='ontology: Test\nversion: 1\nbroken:\n',
        )
        detail = json.loads(error)['error']
        assert detail['code'] == 'MODEL_ERROR'
        assert (detail['path'], detail['line'], detail['column']) == ('<stdin>', 3, 1)

    def test_symbolic(self: Self) -> None:
        """Check a symbolic request."""
        r = v1.infer('prove', 'probability(A) >= 0', source=EMPTY)
        assert r['status'] == 'PROVED'
        assert r['method'] == 'symbolic event masses'


# !SECTION
