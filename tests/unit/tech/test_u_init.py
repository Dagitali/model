"""
:mod:`tests.unit.tech.test_u_init` module.

Check the technology package and its command registration.
"""

from typing import Self

from modellang_core.cli.registry import command_module
from modellang_core.tech import computer_science

# SECTION: TESTS


class TestTechnologyPackage:
    """Check the shared CLI and REPL registry."""

    def test_dispatch(self: Self) -> None:
        """Resolve the hyphenated command to the canonical search module."""
        assert command_module('computer-science').engine is computer_science


# !SECTION
