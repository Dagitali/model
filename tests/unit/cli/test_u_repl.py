"""
:mod:`tests.unit.cli.test_u_repl` module.

Check the shell startup boundary.
"""

from typing import Self
from unittest.mock import patch

from modellang_core.cli.repl import command

# SECTION: TESTS


class TestShellStartup:
    """Parse startup options before constructing a session."""

    def test_usage(self: Self) -> None:
        """Leave input untouched for help and malformed requests."""
        with patch('modellang_core.cli.repl.Repl') as start:
            assert command(['--help']) == 0
            assert command(['a.model', 'b.model']) == 2
            start.assert_not_called()


# !SECTION
