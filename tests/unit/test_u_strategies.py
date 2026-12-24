"""
:mod:`tests.unit.test_u_strategies` module.

Test resolution of proof strategy targets.
"""

from types import SimpleNamespace
from typing import Self

import pytest

from modellang_core.strategies import collect
from modellang_core.syntax import Node

# SECTION: TESTS


class TestStrategySelection:
    """Exercise strategy selection."""

    def test_unknown_goal(self: Self) -> None:
        """Reject a strategy attached to an undeclared theorem."""
        module = SimpleNamespace(namespace='M', formulas=[])
        block = Node(1, 'strategies:', [Node(2, 'missing: automatic')])
        with pytest.raises(ValueError, match='requires a named formula'):
            collect(module, {'strategies': block})


# !SECTION
