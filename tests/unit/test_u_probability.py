"""
:mod:`tests.unit.test_u_probability` module.

Test exact parsing of decimal probabilities.
"""

from collections.abc import Callable
from fractions import Fraction
from typing import Self

from modellang_core import probability

# SECTION: TESTS


class TestProbabilityValues:
    """Exercise probability values."""

    def test_exact_decimal(self: Self) -> None:
        """Parse decimal probabilities without floating point rounding."""
        number: Callable[[str, bool], Fraction] = probability.number
        assert number('0.125', True) == Fraction(1, 8)


# !SECTION
