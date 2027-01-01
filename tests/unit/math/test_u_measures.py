"""
:mod:`tests.unit.math.test_u_measures` module.

Check exact information values and their evidence.
"""

from fractions import Fraction
from typing import Self

from sympy import Symbol

from modellang_core.math.distributions import Distribution
from modellang_core.math.measures import compare, entropy, evaluate

# SECTION: TESTS


class TestMeasures:
    """Exercise finite measures without probability request dispatch."""

    def test_comparison(self: Self) -> None:
        """Keep comparisons undecided when an expression has unknown sign."""
        assert compare(Symbol('x'), '>', Fraction(0)) is None
        assert compare(Fraction(1, 3), '≤', Fraction(1, 3)) is True

    def test_zero_mass(self: Self) -> None:
        """Ignore zero terms in logarithms while retaining them in evidence."""
        masses = {'0': '1/2', '1': '1/2', '2': '0'}
        model = Distribution(
            {'variables': {'X': masses}, 'weights': {}, 'bayesian': {}},
            None,
        )
        assert entropy(map(Fraction, masses.values())) == 1
        assert evaluate(model, 'conditional_entropy', 'X given X') == 0
        assert model.trace[0]['masses'] == ['1/2', '1/2', '0']


# !SECTION
