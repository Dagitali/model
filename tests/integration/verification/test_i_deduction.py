"""
:mod:`tests.integration.verification.test_i_deduction` module.

Replay formula proofs and reject altered inference steps.
"""

import json
import subprocess
import sys
from typing import Self

import pytest

from modellang_core import kernel
from modellang_core.kernel import digest
from modellang_core.language.validation import checked
from tests import EXAMPLES
from tests.support.cli import cli_error
from tests.support.examples import certificate
from tests.support.workspace import WorkspaceSuite

# SECTION: CONSTANTS


PROOFS = EXAMPLES / 'proofs'


# !SECTION


# SECTION: TESTS


class TestDeduction(WorkspaceSuite):
    """Verify generated evidence and detect stale source files."""

    @pytest.mark.parametrize(
        'rule',
        [
            'modus_ponens',
            'and_intro',
            'resolution',
            'eq_trans',
            'eq_symm',
            'set_subset',
            'set_ext',
        ],
    )
    def test_altered_inference(
        self: Self,
        rule: str,
    ) -> None:
        """
        Reject a false premise citation even after replacing the checksum.

        Parameters
        ----------
        rule : str
            Inference whose first reference is replaced.
        """
        doc = json.loads((PROOFS / 'deductions.modelproof').read_text(encoding='utf8'))
        payload = doc['payload']
        step = next(
            step
            for claim in payload['claims']
            for step in claim['steps']
            if step[0] == rule
        )
        step[1][0] = 1 if step[1][0] == 0 else 0
        doc['sha256'] = digest(payload)
        path = self.root / 'altered.modelproof'
        path.write_text(json.dumps(doc), encoding='utf8')
        assert 'invalid inference' in cli_error('verify', path)
        result = subprocess.run(
            [sys.executable, '-IS', kernel.__file__, path],
            cwd=self.root,
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.returncode == 1
        assert 'invalid inference' in result.stderr

    def test_deduction_example(self: Self) -> None:
        """Keep source, independent fixture, and selected rules in sync."""
        path = PROOFS / 'deductions.model'
        doc = certificate(checked(path.read_text(encoding='utf8'), path))
        assert doc == json.loads(
            path.with_suffix('.modelproof').read_text(encoding='utf8'),
        )
        assert doc['format'] == 'MODEL-Deduction/1'
        assert [claim['steps'][-1][0] for claim in doc['payload']['claims']] == [
            'and_intro',
            'resolution',
            'eq_trans',
            'set_ext',
        ]

    def test_incomplete_deduction(self: Self) -> None:
        """An open conclusion must not produce a partial certificate."""
        path = self.root / 'open.model'
        source = (EXAMPLES / 'logic/affirming-the-consequent.model').read_text(
            encoding='utf8',
        )
        path.write_text(
            source.replace('  converse:', '  given: Q\n  converse:'),
            encoding='utf8',
        )
        assert 'no portable deduction' in cli_error('prove', path, '--certificate')
        assert not path.with_suffix('.modelproof').exists()


# !SECTION
