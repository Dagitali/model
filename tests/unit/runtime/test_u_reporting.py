"""
:mod:`tests.unit.runtime.test_u_reporting` module.

Preserve validation and solver output.
"""

from typing import Self

import pytest

from modellang_core.language.validation import prepare
from modellang_core.runtime import reporting

# SECTION: TESTS


class TestReporting:
    """Preserve validation and solver output."""

    def test_check(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Stop at the validation summary without executing pending goals.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Captured terminal streams.
        """
        program = prepare('ontology: Simple\nversion: 1\nclasses:\n  - Shape\n', None)
        assert reporting.report(program, check_only=True)
        assert (
            capsys.readouterr().out
            == 'Simple | 0 facts, 0 rules, 0 inferred\nFirst-order logic | 0 named formulas\nVALID\n'
        )

    def test_inconclusive(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Keep the reason for uncertainty separate from refutations.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Captured terminal streams.
        """
        reporting.verdict('INCONCLUSIVE', 'goal', 'P', 'timeout')
        assert capsys.readouterr().out == 'INCONCLUSIVE goal P (timeout)\n'


# !SECTION
