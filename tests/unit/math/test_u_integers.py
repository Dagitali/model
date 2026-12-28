"""
:mod:`tests.unit.math.test_u_integers` module.

Test operand validation for integer arithmetic.
"""

from collections.abc import Callable
from fractions import Fraction
from typing import Self

import pytest
import z3  # type: ignore[import-untyped]

from modellang_core.math import integers

# SECTION: TESTS


class TestIntegerArithmetic:
    """Exercise integer arithmetic."""

    @pytest.mark.parametrize('value', range(-8, 9))
    def test_exact_and_symbolic(
        self: Self,
        value: int,
    ) -> None:
        """
        Compare exact and symbolic results with Python arithmetic.

        Parameters
        ----------
        value : int
            Signed integer to substitute for the solver variable.
        """
        x = z3.Int('x')
        n = Fraction(value)
        for name, exact, symbolic, expected in (
            ('mod', [n, Fraction(3)], [x, Fraction(3)], value % 3),
            ('mod', [n**2, Fraction(2)], [x * x, Fraction(2)], value % 2),
            (
                'divides',
                [n, Fraction(6)],
                [x, Fraction(6)],
                value != 0 and 6 % value == 0,
            ),
            ('divides', [n, Fraction(0)], [x, Fraction(0)], True),
            (
                'congruent',
                [n, Fraction(-1), Fraction(3)],
                [x, Fraction(-1), Fraction(3)],
                value % 3 == 2,
            ),
        ):
            result = integers.compute(name, exact)
            term = integers.compute(name, symbolic, z3)
            actual = z3.simplify(z3.substitute(term, (x, z3.IntVal(value))))
            if isinstance(expected, bool):
                assert result is expected
                assert actual.eq(z3.BoolVal(expected))
            else:
                assert isinstance(result, Fraction)
                assert result == actual.as_long() == expected

    def test_invalid_operands(self: Self) -> None:
        """Reject incomplete GCD calls and unsupported numeric types."""
        compute: Callable[[str, list[Fraction]], object] = integers.compute
        with pytest.raises(ValueError, match='at least two'):
            compute('gcd', [Fraction(1)])
        with pytest.raises(ValueError, match='requires integers'):
            compute('mod', [Fraction(1, 2), Fraction(2)])


# !SECTION
