"""
:mod:`tests.unit.test_u_information` module.

Test exact entropy calculations for finite distributions.
"""

from fractions import Fraction
from typing import Self

from modellang_core.information import entropy

# SECTION: TESTS


class TestInformationEntropy:
    """Exercise information entropy."""

    def test_fair_binary_outcome(self: Self) -> None:
        """Assign one bit of entropy to two equally likely results."""
        assert entropy([Fraction(1, 2), Fraction(1, 2)]) == 1


# !SECTION
