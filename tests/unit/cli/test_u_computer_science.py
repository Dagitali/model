"""
:mod:`tests.unit.cli.test_u_computer_science` module.

Check computer-science trace output.
"""

from typing import Self

import pytest

from modellang_core.cli.computer_science import command

# SECTION: TESTS


class TestComputerScience:
    """Check the computer-science command adapter."""

    def test_trace(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check computer-science trace output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert (
            command(['trace', 'examples/sciences/computer_science.model', 'Lookup'])
            == 0
        )
        streams = capsys.readouterr()
        assert 'index 5' in streams.out
        assert not streams.err


# !SECTION
