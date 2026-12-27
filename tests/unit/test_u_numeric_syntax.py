"""
:mod:`tests.unit.test_u_numeric_syntax` module.

Check exact numeric literals and top-level comparisons.
"""

from fractions import Fraction
from typing import Self

import pytest

from modellang_core.numeric_syntax import comparison, number, split

# SECTION: TESTS


class TestNumericSyntax:
    """Check shared syntax independently of the evaluation engine."""

    @pytest.mark.parametrize('operator', ['<=', '>=', '!=', '≤', '≥', '≠'])
    def test_comparison(
        self: Self,
        operator: str,
    ) -> None:
        """
        Ignore nested comparisons and consume the full operator.

        Parameters
        ----------
        operator : str
            Comparison token between operands.
        """
        assert comparison(f'f(x < y) {operator} -1/2', missing='missing operator') == (
            'f(x < y)',
            operator,
            '-1/2',
        )

    def test_exact_decimal(self: Self) -> None:
        """Parse decimal probabilities without floating point rounding."""
        assert number('0.125', True) == Fraction(1, 8)

    def test_missing_comparison(self: Self) -> None:
        """Report the caller's diagnostic for a nested operator alone."""
        with pytest.raises(ValueError, match='^missing operator$'):
            comparison('f(x >= y)', missing='missing operator')

    def test_split_direction(self: Self) -> None:
        """Ignore nested separators and keep arithmetic left-associative."""
        assert split('a - b - c', ('-',)) == ('a - b', '-', 'c')
        assert split('(A and B) and C and D', (' and ',), first=True) == (
            '(A and B)',
            ' and ',
            'C and D',
        )
        with pytest.raises(ValueError, match='unmatched parenthesis'):
            split('A and (B', (' and ',), first=True)


# !SECTION
