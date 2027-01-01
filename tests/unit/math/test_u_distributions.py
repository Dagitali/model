"""
:mod:`tests.unit.math.test_u_distributions` module.

Check exact event masses independently of either calculation engine.
"""

from fractions import Fraction
from typing import Self

import pytest

from modellang_core.math.distributions import Distribution, event

# SECTION: TESTS


class TestDistribution:
    """Check weighted evidence and scoped inputs."""

    def test_missing_scope(self: Self) -> None:
        """Identify the namespace when a probability model is absent."""
        with pytest.raises(ValueError, match='^no probability model in Missing$'):
            Distribution.from_schema({}, 'Missing')

    def test_weighted_event(self: Self) -> None:
        """Keep the contributing world and its exact weight with the sum."""
        frame = {
            'worlds': {'A': [('given', 'Rain')], 'B': []},
            'actual': 'A',
            'edges': {'A': [], 'B': []},
            'valuation': 'complete',
            'domain': [],
        }
        data = {'weights': {'A': '1/3', 'B': '2/3'}, 'variables': {}, 'bayesian': {}}
        model = Distribution.from_schema(
            {'probability': {'S': data}, 'modal': {'S': frame}},
            'S',
        )
        rain = event('Rain')
        assert model.weighted_mass(rain) == Fraction(1, 3)
        assert model.cache[rain].worlds == {'A': '1/3'}
        assert model.weighted_mass(event('not Rain')) == Fraction(2, 3)


# !SECTION
