"""
:mod:`tests.unit.math.test_u_induction` module.

Check the exact polynomial grammar used for induction.
"""

from typing import Self

import pytest
import sympy as sp  # type: ignore[import-untyped]

from modellang_core.math.induction import polynomial

# SECTION: TESTS


class TestInductionPolynomial:
    """Restrict recurrence expressions to the supplied variables."""

    def test_exact_quotient(self: Self) -> None:
        """Retain rational coefficients when evaluating a recurrence."""
        n = sp.Symbol('n')
        expr = polynomial('n^2 / 3', {'n': n})
        assert expr.subs(n, 2) == sp.Rational(4, 3)

    def test_unknown_variable(self: Self) -> None:
        """Identify a variable outside the recurrence environment."""
        with pytest.raises(ValueError, match='unknown induction variable previous'):
            polynomial('previous + 1', {})


# !SECTION
