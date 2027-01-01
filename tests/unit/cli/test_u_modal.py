"""
:mod:`tests.unit.cli.test_u_modal` module.

Check modal agents output.
"""

from typing import Self

import pytest

from modellang_core.cli.modal import command

# SECTION: TESTS


class TestModal:
    """Check the modal command adapter."""

    def test_agents(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check modal agents output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert command(['agents', 'examples/modal/agents.model']) == 0
        streams = capsys.readouterr()
        assert '"Alice"' in streams.out
        assert not streams.err


# !SECTION
