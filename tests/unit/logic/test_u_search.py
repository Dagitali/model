"""
:mod:`tests.unit.logic.test_u_search` module.

Test decomposition of logical conjunctions during proof search.
"""

from collections.abc import Callable
from types import ModuleType
from typing import Self

import z3  # type: ignore[import-untyped]

from modellang_core.logic import search

# SECTION: TESTS


class TestSearchConjunctions:
    """Exercise search conjunctions."""

    def test_flatten_nested_terms(self: Self) -> None:
        """Flatten conjunctions without splitting a disjunction."""
        flatten: Callable[[ModuleType, z3.ExprRef], list[z3.ExprRef]] = search.flatten
        a, b, c = z3.Bools('a b c')
        choice = z3.Or(b, c)
        assert flatten(z3, z3.And(a, z3.And(b, choice))) == [a, b, choice]


# !SECTION
