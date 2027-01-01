"""
:mod:`tests.unit.tech.test_u_init` module.

Check the technology package and its command registration.
"""

from importlib import import_module
from typing import Self

from modellang_core.interactive.registry import COMMAND_MODULES
from modellang_core.tech import computer_science

# SECTION: TESTS


class TestTechnologyPackage:
    """Check the shared CLI and REPL registry."""

    def test_dispatch(self: Self) -> None:
        """Resolve the hyphenated command to the canonical search module."""
        target = COMMAND_MODULES['computer-science']
        assert import_module(target, 'modellang_core.interactive') is computer_science


# !SECTION
