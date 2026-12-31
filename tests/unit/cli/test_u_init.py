"""
:mod:`tests.unit.cli.test_u_init` module.

Check the console script target.
"""

from typing import Self

from modellang_core.cli import main
from modellang_core.cli.main import main as dispatch

# SECTION: TESTS


class TestEntryPoint:
    """Keep the public entry point bound to the dispatcher."""

    def test_main(self: Self) -> None:
        """Use the same callable for the package and console script."""
        assert main is dispatch


# !SECTION
