"""
:mod:`tests.unit.cli.test_u_fuzzy` module.

Check fuzzy cut output.
"""

from typing import Self

import pytest

from modellang_core.cli.fuzzy import command

# SECTION: TESTS


class TestFuzzy:
    """Check the fuzzy command adapter."""

    def test_cut(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check fuzzy cut output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert command(['cut', 'examples/math/fuzzy.model', 'Warm', 'at', '1/2']) == 0
        streams = capsys.readouterr()
        assert '[15, 25]' in streams.out
        assert not streams.err


# !SECTION
