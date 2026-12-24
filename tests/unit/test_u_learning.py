"""
:mod:`tests.unit.test_u_learning` module.

Test recovery of approved assumptions from source comments.
"""

from typing import Self

from modellang_core.learning import assumptions

# SECTION: TESTS


class TestAssumptionMarkers:
    """Exercise assumption markers."""

    def test_numbered_fact(self: Self) -> None:
        """Preserve line and assumption numbers when reading a fact."""
        text = 'facts:\n  - Tile is_a Square  # MODEL assumption 12\n'
        assert list(assumptions(text)) == [(2, '12', 'Tile is_a Square')]


# !SECTION
