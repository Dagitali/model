"""
:mod:`tests.unit.test_u_advanced` module.

Test exclusive choices in controlled English.
"""

from typing import Self

from modellang_core.advanced import expression

# SECTION: TESTS


class TestAdvancedExpressions:
    """Exercise advanced expressions."""

    def test_exclusive_choice(self: Self) -> None:
        """Exclude the joint case when translating an exclusive choice."""
        assert (
            expression('xor', 'Ada', ('A', 'B'))
            == '(A(Ada) ∨ B(Ada)) ∧ ¬(A(Ada) ∧ B(Ada))'
        )


# !SECTION
