"""
:mod:`tests.unit.test_u_explorer` module.

Test display labels for signed graph edges.
"""

from collections.abc import Callable
from typing import Self

from modellang_core import explorer
from modellang_core.logic import Atom

# SECTION: TESTS


class TestExplorerLabels:
    """Exercise explorer labels."""

    def test_qualified_atom(self: Self) -> None:
        """Remove namespaces while retaining the polarity of a label."""
        short: Callable[[Atom], str] = explorer.short
        assert short(('¬isa', 'Shapes.Tile', 'Shapes.Circle')) == '¬Tile is a Circle'


# !SECTION
