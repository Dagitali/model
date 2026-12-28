"""
:mod:`tests.unit.math.test_u_information` module.

Test exact entropy calculations for finite distributions.
"""

from collections.abc import Callable
from fractions import Fraction
from typing import Self

from modellang_core.math import information

# SECTION: TESTS


class TestInformationEntropy:
    """Exercise information entropy."""

    def test_fair_binary_outcome(self: Self) -> None:
        """Assign one bit of entropy to two equally likely results."""
        entropy: Callable[[list[Fraction]], object] = information.entropy
        assert entropy([Fraction(1, 2), Fraction(1, 2)]) == 1


# !SECTION
