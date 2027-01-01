"""
:mod:`tests.unit.cli.test_u_physics` module.

Check physics check output.
"""

from typing import Self

import pytest

from modellang_core.cli.physics import command

# SECTION: TESTS


class TestPhysics:
    """Check the physics command adapter."""

    def test_check(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check physics check output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert command(['check', 'F = m*a']) == 0
        streams = capsys.readouterr()
        assert 'MATCH vector' in streams.out
        assert not streams.err


# !SECTION
