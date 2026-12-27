"""
:mod:`tests.unit.math.test_u_integers` module.

Test operand validation for integer arithmetic.
"""

from collections.abc import Callable
from fractions import Fraction
from typing import Self

import pytest

from modellang_core.math import integers

# SECTION: TESTS


class TestIntegerArithmetic:
    """Exercise integer arithmetic."""

    def test_invalid_operands(self: Self) -> None:
        """Reject incomplete GCD calls and unsupported numeric types."""
        compute: Callable[[str, list[Fraction]], object] = integers.compute
        with pytest.raises(ValueError, match='at least two'):
            compute('gcd', [Fraction(1)])
        with pytest.raises(ValueError, match='requires integers'):
            compute('mod', [Fraction(1, 2), Fraction(2)])


# !SECTION
