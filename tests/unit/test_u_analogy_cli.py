"""
:mod:`tests.unit.test_u_analogy_cli` module.

Check analogy command diagnostics.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.analogy_cli import command
from tests.support.analogy import PLAN

# SECTION: TESTS


class TestAnalogyCli:
    """Check analogy command diagnostics."""

    def test_blocked_transfer(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Report a failed recheck without emitting an unverified overlay.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Captured output and error streams.
        """
        with patch('modellang_core.logic.proofs.search.run_search', return_value=[]):
            assert command(['transfer', str(PLAN)]) == 2
        captured = capsys.readouterr()
        assert captured.out == ''
        assert 'target-only recheck failed' in captured.err


# !SECTION
