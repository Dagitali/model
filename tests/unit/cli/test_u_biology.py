"""
:mod:`tests.unit.cli.test_u_biology` module.

Check biology lineage output.
"""

from typing import Self

import pytest

from modellang_core.cli.biology import command

# SECTION: TESTS


class TestBiology:
    """Check the biology command adapter."""

    def test_lineage(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check biology lineage output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert command(['lineage', 'examples/sciences/biology.model', 'Luna']) == 0
        streams = capsys.readouterr()
        assert 'Kingdom · Animalia' in streams.out
        assert not streams.err


# !SECTION
