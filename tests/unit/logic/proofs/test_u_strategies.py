"""
:mod:`tests.unit.logic.proofs.test_u_strategies` module.

Test resolution of proof strategy targets.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core.language.resolution import Module
from modellang_core.language.syntax import Node
from modellang_core.logic.proofs import strategies

# SECTION: TESTS


class TestStrategySelection:
    """Exercise strategy selection."""

    def test_unknown_goal(self: Self) -> None:
        """Reject a strategy attached to an undeclared theorem."""
        collect: Callable[[Module, dict[str, Node]], None] = strategies.collect
        module = Module('M', (), '')
        block = Node(1, 'strategies:', [Node(2, 'missing: automatic')])
        with pytest.raises(ValueError, match='requires a named formula'):
            collect(module, {'strategies': block})


# !SECTION
