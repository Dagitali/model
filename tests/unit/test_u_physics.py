"""
:mod:`tests.unit.test_u_physics` module.

Test dimensions of signed vector expressions.
"""

from typing import Self

from modellang_core.physics import check

# SECTION: TESTS


class TestDimensionalAnalysis:
    """Exercise dimensional analysis."""

    def test_signed_force(self: Self) -> None:
        """Preserve vector dimensions through unary negation."""
        assert check('F=-m*a') == check('F=m*a')


# !SECTION
