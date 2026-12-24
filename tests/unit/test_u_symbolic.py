"""
:mod:`tests.unit.test_u_symbolic` module.

Test encoding of parity in symbolic predicates.
"""

from typing import Self

import z3

from modellang_core.symbolic import formula

# SECTION: TESTS


class TestSymbolicPredicates:
    """Exercise symbolic predicates."""

    def test_even_literal(self: Self) -> None:
        """Translate integer parity to a Boolean solver expression."""
        assert z3.is_true(z3.simplify(formula(('symbol', 'even', '4'), z3)))
        assert z3.is_false(z3.simplify(formula(('symbol', 'even', '5'), z3)))


# !SECTION
