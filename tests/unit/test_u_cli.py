"""
:mod:`tests.unit.test_u_cli` module.

Test command-line diagnostics and exit codes.
"""

from typing import Self

from tests.support.cli import invoke

# SECTION: TESTS


class TestCommandLine:
    """Exercise the command line."""

    def test_unknown_help_command(self: Self) -> None:
        """Direct unsupported help requests to the documented option."""
        status, output, error = invoke('help')
        assert (status, output) == (2, '')
        assert 'model --help' in error


# !SECTION
