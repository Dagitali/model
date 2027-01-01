"""
:mod:`tests.unit.cli.test_u_chemistry` module.

Check chemistry count output.
"""

from typing import Self

import pytest

from modellang_core.cli.chemistry import command

# SECTION: TESTS


class TestChemistry:
    """Check the chemistry command adapter."""

    def test_count(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check chemistry count output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert command(['count', 'H2O']) == 0
        streams = capsys.readouterr()
        assert 'H=2, O=1' in streams.out
        assert not streams.err


# !SECTION
