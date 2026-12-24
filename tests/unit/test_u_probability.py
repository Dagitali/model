"""
:mod:`tests.unit.test_u_probability` module.

Test exact parsing of decimal probabilities.
"""

from fractions import Fraction
from typing import Self

from modellang_core.probability import number

# SECTION: TESTS


class TestProbabilityValues:
    """Exercise probability values."""

    def test_exact_decimal(self: Self) -> None:
        """Parse decimal probabilities without floating point rounding."""
        assert number('0.125', prob=True) == Fraction(1, 8)


# !SECTION
