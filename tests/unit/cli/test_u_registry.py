"""
:mod:`tests.unit.cli.test_u_registry` module.

Check registration separately from startup and argument forwarding.
"""

from typing import Self

import pytest

from modellang_core.cli.registry import COMMAND_MODULES, SUBCOMMANDS, command_module
from modellang_core.interactive.registry import COMMAND_MODULES as DOMAINS

# SECTION: TESTS


class TestRegistry:
    """Keep shell startup outside the adapter lookup table."""

    def test_commands(self: Self) -> None:
        """List the shell first and register all shared domains."""
        assert SUBCOMMANDS[0] == 'repl'
        assert 'repl' not in COMMAND_MODULES
        assert DOMAINS.keys() <= COMMAND_MODULES.keys()
        with pytest.raises(KeyError):
            command_module('repl')


# !SECTION
