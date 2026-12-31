"""
:mod:`tests.unit.cli.test_u_help` module.

Check topic selection before command dispatch.
"""

from typing import Self

from modellang_core.cli.help import show_help

# SECTION: TESTS


class TestHelp:
    """Check topic selection before command dispatch."""

    def test_separator(self: Self) -> None:
        """Treat a help flag after the separator as a filename."""
        assert not show_help(['prove', '--', '--help'], 'MODEL', ())


# !SECTION
