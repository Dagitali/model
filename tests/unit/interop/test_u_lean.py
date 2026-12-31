"""
:mod:`tests.unit.interop.test_u_lean` module.

Test Lean identifiers and expression rendering.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core.interop import lean

# SECTION: TESTS


class TestLeanExpressions:
    """Exercise individual expression forms at the renderer boundary."""

    def test_divisibility(self: Self) -> None:
        """Allow a positive literal divisor and reject zero."""
        variable = ('var', '?n')
        assert lean.render(('∣', ('literal', '3'), variable)) == '(3 ∣ n)'
        with pytest.raises(ValueError, match='positive literal divisor'):
            lean.render(('∣', ('literal', '0'), variable))

    def test_power(self: Self) -> None:
        """Require a literal exponent even for a named base."""
        assert lean.render(('^', 'Example.n', ('literal', '2'))) == '(n ^ 2)'
        with pytest.raises(ValueError, match='literal exponent'):
            lean.render(('^', 'Example.n', ('var', '?m')))


class TestLeanNames:
    """Exercise Lean names."""

    def test_reserved_identifier(self: Self) -> None:
        """Reject reserved words as Lean declaration names."""
        ident: Callable[[str], str] = lean.ident
        with pytest.raises(ValueError, match='reserved Lean name'):
            ident('theorem')


# !SECTION
