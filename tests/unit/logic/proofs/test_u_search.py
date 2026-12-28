"""
:mod:`tests.unit.logic.proofs.test_u_search` module.

Check conjunction decomposition and evidence replay during proof search.
"""

from collections.abc import Callable
from types import ModuleType
from typing import Self
from unittest.mock import Mock, patch

import pytest
import z3  # type: ignore[import-untyped]

from modellang_core.logic.proofs import search

# SECTION: TESTS


class TestSearchConjunctions:
    """Exercise search conjunctions."""

    def test_flatten_nested_terms(self: Self) -> None:
        """Flatten conjunctions without splitting a disjunction."""
        flatten: Callable[[ModuleType, z3.ExprRef], list[z3.ExprRef]] = search.flatten
        a, b, c = z3.Bools('a b c')
        choice = z3.Or(b, c)
        assert flatten(z3, z3.And(a, z3.And(b, choice))) == [a, b, choice]


class TestSearchReplay:
    """Check that selected premises suffice independently."""

    def test_mismatched_premises(self: Self) -> None:
        """Reject an unlabeled premise instead of silently dropping it."""
        claim = z3.Bool('claim')
        prover = Mock(z=z3, premises=[claim], names={})
        with pytest.raises(ValueError, match='zip'):
            search.Search(prover, claim, budget=2)

    def test_missing_support(self: Self) -> None:
        """Reject a candidate whose extracted core omits a required premise."""
        claim = z3.Bool('claim')
        prover = Mock(z=z3, premises=[claim], names={0: 'given'})
        attempt = search.Search(prover, claim, budget=2)
        with patch.object(z3.Solver, 'unsat_core', return_value=[]):
            assert attempt.check(attempt.all, claim, 'conclusion') is None
        assert attempt.calls == 2
        assert attempt.unknown


# !SECTION
