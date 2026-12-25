"""
:mod:`tests.unit.test_u_construct` module.

Test name resolution in interactive proof construction.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core import construct

# SECTION: TESTS


class TestProofSelection:
    """Exercise proof selection."""

    def test_ambiguous_suffix(self: Self) -> None:
        """Require qualification when two names share a suffix."""
        select: Callable[[str, list[str], str], int] = construct.select
        names = ['One.step', 'Two.step']
        with pytest.raises(ValueError, match='expected one matching'):
            select('step', names, 'rule')
        assert select('Two.step', names, 'rule') == 1


# !SECTION
