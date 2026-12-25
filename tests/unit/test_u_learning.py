"""
:mod:`tests.unit.test_u_learning` module.

Test recovery of approved assumptions from source comments.
"""

from collections.abc import Callable, Iterator
from typing import Self

from modellang_core import learning

# SECTION: TESTS


class TestAssumptionMarkers:
    """Exercise assumption markers."""

    def test_numbered_premises(self: Self) -> None:
        """Preserve line and assumption numbers when reading a fact."""
        assumptions: Callable[[str], Iterator[tuple[int, str, str]]] = (
            learning.assumptions
        )
        rule = '?x is_a Square ⇒ ?x is_a Rectangle'
        text = f"""facts:
  - Tile is_a Square  # MODEL assumption 12
rules:
  assumption_13:   {rule}  # MODEL assumption 13
  assumption_14: {rule}  # MODEL assumption 15"""
        assert list(assumptions(text)) == [
            (2, '12', 'Tile is_a Square'),
            (4, '13', rule),
        ]


# !SECTION
