"""
:mod:`tests.unit.math.test_u_probability` module.

Test exact probability values and isolation between calculations.
"""

from fractions import Fraction
from typing import Any, Self
from unittest.mock import patch

import pytest

from modellang_core.math import probability

# SECTION: TESTS


class TestProbabilityValues:
    """Exercise probability values."""

    # SECTION: FIXTURES

    @pytest.fixture
    def engine(self: Self) -> probability.Engine:
        """
        Provide a finite distribution without a weighted world model.

        Returns
        -------
        probability.Engine
            Calculator for a fair coin.
        """
        return probability.Engine(
            dict(weights={}, variables={'Coin': {'0': '1/2', '1': '1/2'}}, bayesian={}),
            None,
        )

    # !SECTION

    # SECTION: TESTS

    def test_inconclusive_event(self: Self) -> None:
        """Preserve solver uncertainty and retry without a cached mass."""
        engine = probability.Engine(
            dict(weights={'A': '1'}, variables={}, bayesian={}),
            dict(
                worlds={'A': []},
                actual='A',
                valuation='complete',
                domain=[],
                edges={'A': []},
            ),
        )
        assert engine.checker is not None
        with (
            patch.object(
                engine.checker,
                'check',
                return_value={'status': 'UNKNOWN', 'reason': 'timeout'},
            ),
            pytest.raises(ValueError, match='inconclusive at A: timeout'),
        ):
            engine.value('probability(Raining)')
        assert engine.value('probability(Raining)') == 0

    @pytest.mark.parametrize(
        ('expression', 'proof', 'diagnostic'),
        [
            ('probability(A)', False, 'requires weighted worlds'),
            ('unknown(A)', False, 'invalid probability expression'),
            ('posterior(Missing)', False, 'unknown Bayesian model Missing'),
            ('variance(Missing)', False, 'unknown random variable Missing'),
            ('independent(A)', False, 'independent expects two events'),
            ('independent(A)', True, 'independent expects two events'),
        ],
    )
    def test_invalid_expression(
        self: Self,
        engine: probability.Engine,
        expression: str,
        proof: bool,
        diagnostic: str,
    ) -> None:
        """
        Reject unsupported requests with a specific diagnostic.

        Parameters
        ----------
        engine : probability.Engine
            Calculator with a finite distribution.
        expression : str
            Invalid probability expression.
        proof : bool
            Whether to request a proof.
        diagnostic : str
            Expected reason for rejection.
        """
        with pytest.raises(ValueError, match=diagnostic):
            engine.result(expression, proof)

    @pytest.mark.parametrize('digits', [True, False, 1.5, '6', 0, 101])
    def test_invalid_precision(
        self: Self,
        engine: probability.Engine,
        digits: Any,
    ) -> None:
        """
        Reject noninteger and out-of-range display precision.

        Parameters
        ----------
        engine : probability.Engine
            Calculator for a fair coin.
        digits : object
            Invalid precision supplied by a dynamic caller.
        """
        with pytest.raises(ValueError, match='significant digits'):
            engine.result('expectation(Coin)', digits=digits)

    def test_missing_frame(self: Self) -> None:
        """Reject weighted worlds without a corresponding frame."""
        with pytest.raises(ValueError, match='weighted worlds require a frame'):
            probability.Engine(
                dict(weights={'W': '1'}, variables={}, bayesian={}),
                None,
            )

    def test_missing_scope(self: Self) -> None:
        """Identify the missing namespace in a model lookup."""
        with pytest.raises(ValueError, match='no probability model in Missing'):
            probability.engine({}, 'Missing')

    @pytest.mark.parametrize('digits', [1, 100])
    def test_precision_boundaries(
        self: Self,
        engine: probability.Engine,
        digits: int,
    ) -> None:
        """
        Preserve the exact result at both display precision limits.

        Parameters
        ----------
        engine : probability.Engine
            Calculator for a fair coin.
        digits : int
            Number of significant digits requested.
        """
        result = engine.result('expectation(Coin)', digits=digits)
        assert result['value'] == '1/2'
        assert result['approximation']['significant_digits'] == digits

    @pytest.mark.parametrize('valid', [True, False], ids=['proved', 'invalid'])
    def test_symbolic_scope(
        self: Self,
        engine: probability.Engine,
        valid: bool,
    ) -> None:
        """
        Restore exact arithmetic even when a symbolic claim fails to parse.

        Parameters
        ----------
        engine : probability.Engine
            Calculator with a finite distribution.
        valid : bool
            Whether the symbolic comparison has a right operand.
        """
        if valid:
            proof = engine.result('probability(A) >= 0', True)
            assert proof['status'] == 'PROVED'
        else:
            with pytest.raises(ValueError, match='expected a probability comparison'):
                engine.result('probability(A)', True)
        assert engine.value('expectation(Coin)') == Fraction(1, 2)
        if valid:
            assert len(proof['trace']) == 1

    # !SECTION


# !SECTION
