"""
:mod:`tests.unit.test_u_lean` module.

Test validation of generated Lean identifiers.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core import lean

# SECTION: TESTS


class TestLeanNames:
    """Exercise Lean names."""

    def test_reserved_identifier(self: Self) -> None:
        """Reject reserved words as Lean declaration names."""
        ident: Callable[[str], str] = lean.ident
        with pytest.raises(ValueError, match='reserved Lean name'):
            ident('theorem')


# !SECTION
