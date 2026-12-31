"""
:mod:`tests.unit.test_u_kernel` module.

Test standalone proof envelope validation.
"""

import json
import runpy
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import kernel
from tests import EXAMPLES
from tests.support.workspace import FileSuite

# SECTION: TESTS


class TestProofKernel(FileSuite):
    """Exercise proof kernel."""

    filename = 'bad.modelproof'

    def test_deduction_final_goal(self: Self) -> None:
        """An intermediate result cannot replace the requested goal."""
        doc = json.loads((EXAMPLES / 'proofs/deductions.modelproof').read_bytes())
        payload = doc['payload']
        payload['claims'][0]['steps'].pop()
        doc['sha256'] = kernel.digest(payload)
        with pytest.raises(ValueError, match='goal was not derived'):
            kernel.replay(doc)

    @pytest.mark.parametrize('ref', [-1, True, 6, 999, '0'])
    def test_deduction_references(
        self: Self,
        ref: object,
    ) -> None:
        """
        Reject noninteger, negative, self, and forward references.

        Parameters
        ----------
        ref : object
            Untrusted first premise index.
        """
        doc = json.loads((EXAMPLES / 'proofs/deductions.modelproof').read_bytes())
        payload = doc['payload']
        payload['claims'][0]['steps'][0][1][0] = ref
        doc['sha256'] = kernel.digest(payload)
        with pytest.raises(ValueError, match='invalid reference'):
            kernel.replay(doc)

    @pytest.mark.parametrize(
        ('rule', 'result'),
        [
            ('unknown', ['bool', True]),
            ('truth', ['bool', 1]),
            ('eq_refl', ['=', 'a', 'b']),
            ('eq_refl', ['=', '?x', '?x']),
            ('set_member', ['member', '1', ['2']]),
            ('set_member', ['member', True, [True]]),
            ('set_subset', ['subset', ['1'], ['1']]),
            ('set_ext', ['set_equal', ['1'], ['2']]),
        ],
    )
    def test_deduction_without_evidence(
        self: Self,
        rule: str,
        result: list[object],
    ) -> None:
        """
        Reject forged conclusions even if the claimed goal agrees.

        Parameters
        ----------
        rule : str
            Proposed inference with no premises.
        result : list
            Forged final step and matching goal.
        """
        payload = {
            'lock': '0' * 64,
            'axioms': [],
            'claims': [{'name': 'test', 'goal': result, 'steps': [[rule, [], result]]}],
        }
        with pytest.raises(ValueError):
            kernel.replay(
                {
                    'format': 'MODEL-Deduction/1',
                    'payload': payload,
                    'sha256': kernel.digest(payload),
                },
            )

    def test_entry_point(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Report the number of claims verified from a bundled certificate.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Capture the verifier's output and diagnostics.
        """
        proof = str(EXAMPLES / 'construct/geometry.modelproof')
        with patch('sys.argv', [kernel.__file__, proof]):
            runpy.run_path(kernel.__file__, run_name='__main__')
        output, error = capsys.readouterr()
        assert output.startswith('VERIFIED 2 claim(s)')
        assert error == ''

    def test_invalid_envelope(self: Self) -> None:
        """Reject incomplete certificates before replaying proof rows."""
        with pytest.raises(ValueError, match='malformed certificate'):
            kernel.replay({'format': 'MODEL-Horn/1'})

    def test_reject_invalid_file(self: Self) -> None:
        """Report the rejection and exit for an invalid certificate."""
        self.path.write_text('{}', encoding='utf-8')
        with (
            patch('sys.argv', [kernel.__file__, str(self.path)]),
            pytest.raises(SystemExit, match='malformed certificate'),
        ):
            runpy.run_path(kernel.__file__, run_name='__main__')


# !SECTION
