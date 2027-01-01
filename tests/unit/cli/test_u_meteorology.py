"""
:mod:`tests.unit.cli.test_u_meteorology` module.

Check meteorology compare output.
"""

from typing import Self

import pytest

from modellang_core.cli.meteorology import command

# SECTION: TESTS


class TestMeteorology:
    """Check the meteorology command adapter."""

    def test_compare(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check meteorology compare output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert (
            command(
                [
                    'compare',
                    'examples/sciences/meteorology.model',
                    'Local',
                    'with',
                    'Reference',
                ],
            )
            == 0
        )
        streams = capsys.readouterr()
        assert 'MATCH' in streams.out
        assert not streams.err


# !SECTION
