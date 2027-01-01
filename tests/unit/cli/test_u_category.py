"""
:mod:`tests.unit.cli.test_u_category` module.

Check category compose output.
"""

from typing import Self

import pytest

from modellang_core.cli.category import command

# SECTION: TESTS


class TestCategory:
    """Check the category command adapter."""

    def test_compose(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check category compose output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert (
            command(['compose', 'examples/math/category.model', 'f', 'then', 'g']) == 0
        )
        streams = capsys.readouterr()
        assert 'f then g = fg' in streams.out
        assert not streams.err


# !SECTION
