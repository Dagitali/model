"""
:mod:`tests.unit.cli.test_u_geology` module.

Check geology report output.
"""

from typing import Self

import pytest

from modellang_core.cli.geology import command

# SECTION: TESTS


class TestGeology:
    """Check the geology command adapter."""

    def test_report(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check geology report output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert command(['report', 'examples/sciences/geology.model']) == 0
        streams = capsys.readouterr()
        assert 'Jurassic' in streams.out
        assert not streams.err


# !SECTION
