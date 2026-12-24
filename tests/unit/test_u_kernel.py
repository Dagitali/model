"""
:mod:`tests.unit.test_u_kernel` module.

Test standalone proof envelope validation.
"""

import runpy
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import kernel

# SECTION: TESTS


class TestProofKernel:
    """Exercise proof kernel."""

    def test_invalid_envelope(self: Self) -> None:
        """Reject incomplete certificates before replaying proof rows."""
        with pytest.raises(ValueError, match='malformed certificate'):
            kernel.replay({'format': 'MODEL-Horn/1'})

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
        proof = 'examples/construct/geometry.modelproof'
        with patch('sys.argv', [kernel.__file__, proof]):
            runpy.run_path(kernel.__file__, run_name='__main__')
        output, error = capsys.readouterr()
        assert output.startswith('VERIFIED 2 claim(s)')
        assert error == ''

    def test_reject_invalid_file(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Exit with the rejection message for an invalid certificate.

        Parameters
        ----------
        tmp_path : Path
            Isolated directory for the malformed input.
        """
        proof = tmp_path / 'bad.modelproof'
        proof.write_text('{}')
        with (
            patch('sys.argv', [kernel.__file__, str(proof)]),
            pytest.raises(SystemExit, match='malformed certificate'),
        ):
            runpy.run_path(kernel.__file__, run_name='__main__')


# !SECTION
