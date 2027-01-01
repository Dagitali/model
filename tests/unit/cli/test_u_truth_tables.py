"""
:mod:`tests.unit.cli.test_u_truth_tables` module.

Check truth-table equivalence output.
"""

from typing import Self

import pytest

from modellang_core.cli.truth_tables import command

# SECTION: TESTS


class TestTruthTables:
    """Check the truth-table command adapter."""

    def test_equivalence(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check truth-table equivalence output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert (
            command(
                [
                    'examples/logic/propositions.model',
                    'P → Q',
                    '--equivalent-to',
                    '¬P ∨ Q',
                    '--json',
                ],
            )
            == 0
        )
        streams = capsys.readouterr()
        assert '"equivalent": true' in streams.out
        assert not streams.err


# !SECTION
