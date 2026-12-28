"""
:mod:`tests.unit.math.test_u_sequences` module.

Check candidate patterns without executing a discovery query.
"""

from typing import Self

from modellang_core.math.sequences import SequenceConfig, fit_polynomial, patterns

# SECTION: TESTS


class TestSequencePatterns:
    """Distinguish predictions from proven recurrences."""

    def test_exact_ratio(self: Self) -> None:
        """Keep a nonintegral ratio exact and label its finite support."""
        config = SequenceConfig(values=[27, 9, 3, 1], methods=['recurrence'])
        (row,) = patterns('Thirds', config)
        assert row['prediction'] == '1/3'
        assert row['status'] == 'SUPPORTED'
        assert row['support'] == 4

    def test_polynomial_fit(self: Self) -> None:
        """Keep fractional coefficients exact without a discovery report."""
        fit = fit_polynomial([1, 3, 6, 10])
        assert fit is not None
        assert (fit.degree, fit.difference) == (2, 1)
        assert fit.expression.subs(fit.index, 5) == 15
        assert fit_polynomial([1, 3, 6]) is None


# !SECTION
