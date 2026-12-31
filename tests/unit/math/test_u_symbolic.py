"""
:mod:`tests.unit.math.test_u_symbolic` module.

Test encoding of parity in symbolic predicates.
"""

from collections.abc import Callable
from types import ModuleType
from typing import Self

import pytest
import z3  # type: ignore[import-untyped]

from modellang_core.language.syntax import parse
from modellang_core.math import symbolic

# SECTION: TESTS


class TestSymbolicPredicates:
    """Exercise symbolic predicates."""

    def test_even_literal(self: Self) -> None:
        """Translate integer parity to a Boolean solver expression."""
        formula: Callable[[tuple[str, ...], ModuleType], z3.ExprRef] = symbolic.formula
        assert z3.is_true(z3.simplify(formula(('symbol', 'even', '4'), z3)))
        assert z3.is_false(z3.simplify(formula(('symbol', 'even', '5'), z3)))

    def test_operand_count(self: Self) -> None:
        """Reject malformed trees instead of silently dropping operands."""
        with pytest.raises(ValueError):
            symbolic.formula(('symbolic', 'even', '4', '5'), z3)

    def test_unsupported_constraint(self: Self) -> None:
        """Identify the offending expression and its source line."""
        with pytest.raises(ValueError, match=r'line 4: unsupported constraint x [+] y'):
            parse('ontology: Example\nversion: 1\nconstraints:\n  bad: x + y')


# !SECTION
