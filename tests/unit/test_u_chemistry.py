"""
:mod:`tests.unit.test_u_chemistry` module.

Test element counts for grouped chemical formulas.
"""

from typing import Self

from modellang_core.chemistry import composition

# SECTION: TESTS


class TestChemicalComposition:
    """Exercise chemical composition."""

    def test_group_multiplier(self: Self) -> None:
        """Apply a multiplier to every element in a group."""
        assert composition('Ca(OH)2') == {  # type: ignore[no-untyped-call]
            'Ca': 1,
            'O': 2,
            'H': 2,
        }


# !SECTION
