"""
:mod:`tests.integration.reasoning.test_i_execution` module.

Exercise shared inference requests through each client.
"""

import json
from typing import Self
from unittest.mock import patch

from modellang_core import v1
from modellang_core.sdk.protocol import dispatch
from tests import EXAMPLES
from tests.integration.reasoning import FILE, MIX, SRC
from tests.support import checked_field
from tests.support.cli import cli_error, cli_output, invoke, invoke_json
from tests.support.repl import run_script

# SECTION: CONSTANTS


INFERENCE = dict(operation='prove', expression=MIX, source=SRC)
REQUEST = dict(version=1, id='1', method='infer')
EMPTY = 'ontology: Events\nversion: 1\n'


# !SECTION


# SECTION: TESTS


class TestExecution:
    """Exercise shared inference requests through each client."""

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

    def test_help(self: Self) -> None:
        """Display inference help."""
        for op in ['prove', 'evaluate', 'select']:
            assert '--engine' in cli_output('infer', op, '--help')
        out = run_script('reasoning', FILE)
        assert 'PROVED [information, probability]' in out
        assert ':infer select' in out

    def test_inconclusive(self: Self) -> None:
        """Keep a timed-out proof inconclusive across all three clients."""
        path = EXAMPLES / 'logic/propositions.model'
        with patch(
            'modellang_core.logic.proofs.prover.Prover.verdict',
            return_value=('INCONCLUSIVE', 'timeout'),
        ):
            result = v1.infer('prove', 'Q', file=path)
            assert result['status'] == 'INCONCLUSIVE'
            assert result['evidence'] == [{'explanation': 'timeout'}]
            assert (
                invoke_json(
                    dict,
                    'infer',
                    'prove',
                    path,
                    'Q',
                    '--json',
                    expected=1,
                )
                == result
            )
            script = ':infer prove Q --json\n:quit\n'
            assert invoke_json(dict, 'repl', path, source=script) == result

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
