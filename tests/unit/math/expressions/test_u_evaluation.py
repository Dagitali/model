"""
:mod:`tests.unit.math.expressions.test_u_evaluation` module.

Test exact calculations and quantified formulas.
"""

from typing import Self

import pytest

from . import run_math

# SECTION: TESTS


class TestEvaluation:
    """Exercise exact calculations and quantified formulas."""

    def test_integer_refutation(self: Self) -> None:
        """Refute an impossible integer equation."""
        ok, out = run_math('theorems:\n  false_claim: ∃ ?x ∈ ℤ. ?x^2 = 2')
        assert not ok
        assert 'REFUTED theorem T.false_claim' in out

    @pytest.mark.parametrize(
        'claim',
        [
            '2 + 3 * 4^2 = 50',
            '-2^2 = -4',
            '2^3^2 = 512',
            '7^0 = 1',
            '0^0 = 1',
            '(2^53 + 1) / 3 - 2^53 / 3 = 1/3',
            'mod(2^53 + 1, 2) = 1',
            'gcd(-12, 0, 18) = gcf(12, 18)',
            'gcf(0, 0) = 0',
            'lcm(-6, 15, 10) = 30',
            'lcm(0, -6) = 0',
            'abs(-3 / 2) = 1.5',
            '1/3 + 1/6 = 0.5',
            '0.1 + 0.2 = 0.3',
            '3 / (-2) = -1.5',
            '0 ∈ ℕ ∧ -1 ∉ ℕ',
            '-2 ∈ ℤ ∧ 1/3 ∉ ℤ',
            '1/3 ∈ ℚ',
            'ℕ ⊂ ℤ ∧ ℤ ⊂ ℚ ∧ ℚ ⊂ ℝ',
            '∀ ?n: Integer. ?n + 1 > ?n',
            '∃ ?r: Real. ?r^2 = 2',
            '∀ ?n ∈ ℤ. ?n ∈ ℚ',
            '∃ ?r ∈ ℝ. ?r = 1/2 ∧ ?r ∈ ℚ',
            '∀ ?n ∈ ℤ. ?n ∈ ℕ ⇔ ?n ≥ 0',
            '∀ ?r ∈ ℝ. ?r / 2 + ?r / 2 = ?r',
            '∀ ?n ∈ ℤ. ?n ∉ {1,2} ⇔ (?n ≠ 1 ∧ ?n ≠ 2)',
            '∀ ?n ∈ ℤ. ∃ ?m ∈ {0,1}. ?m ≠ ?n',
            '{1,2} ⊆ ℕ',
            '{} = ∅',
            '∀ ?x ∈ ∅. ?x ≠ ?x',
            '¬(∃ ?x ∈ ∅. ?x = ?x)',
            '{1,2} × ∅ = ∅',
            'product({1},{2}) = {(1,2)}',
        ],
    )
    def test_theorem(
        self: Self,
        claim: str,
    ) -> None:
        """
        Check precedence, associativity, domain membership, and vacuous truth.

        Parameters
        ----------
        claim : str
            Closed formula over numeric domains or finite sets.
        """
        ok, out = run_math(f'theorems:\n  claim: {claim}')
        assert ok, out
        assert 'PROVED theorem T.claim' in out


# !SECTION
