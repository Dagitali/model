"""
:mod:`tests.unit.test_u_search` module.

Test decomposition of logical conjunctions during proof search.
"""

from typing import Self

import z3

from modellang_core.search import flatten

# SECTION: TESTS


class TestSearchConjunctions:
    """Exercise search conjunctions."""

    def test_flatten_nested_terms(self: Self) -> None:
        """Flatten conjunctions without splitting a disjunction."""
        a, b, c = z3.Bools('a b c')
        choice = z3.Or(b, c)
        assert flatten(z3, z3.And(a, z3.And(b, choice))) == [a, b, choice]


# !SECTION
