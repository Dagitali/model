"""
:mod:`tests.unit.cli.test_u_astronomy` module.

Check astronomy convert output.
"""

from typing import Self

import pytest

from modellang_core.cli.astronomy import command

# SECTION: TESTS


class TestAstronomy:
    """Check the astronomy command adapter."""

    def test_convert(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check astronomy convert output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert command(['convert', '1', 'au', 'to', 'km']) == 0
        streams = capsys.readouterr()
        assert '149597870.7 km' in streams.out
        assert not streams.err


# !SECTION
