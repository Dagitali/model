"""
:mod:`tests.unit.cli.test_u_information` module.

Check information entropy output.
"""

from typing import Self

import pytest

from modellang_core.cli.information import command

# SECTION: TESTS


class TestInformation:
    """Check the information command adapter."""

    def test_entropy(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check information entropy output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert command(['entropy', 'examples/probability/dice.model', 'Die']) == 0
        streams = capsys.readouterr()
        assert 'bits' in streams.out
        assert not streams.err


# !SECTION
