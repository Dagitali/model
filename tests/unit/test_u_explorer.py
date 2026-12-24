"""
:mod:`tests.unit.test_u_explorer` module.

Test display labels for signed graph edges.
"""

from typing import Self

from modellang_core.explorer import short

# SECTION: TESTS


class TestExplorerLabels:
    """Exercise explorer labels."""

    def test_qualified_atom(self: Self) -> None:
        """Remove namespaces while retaining the polarity of a label."""
        assert short(('¬isa', 'Shapes.Tile', 'Shapes.Circle')) == '¬Tile is a Circle'


# !SECTION
