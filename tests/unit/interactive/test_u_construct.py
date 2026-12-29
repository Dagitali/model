"""
:mod:`tests.unit.interactive.test_u_construct` module.

Test name resolution in interactive proof construction.
"""

from collections.abc import Callable
from typing import Self, cast

import pytest

from modellang_core.interactive import construct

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

    def test_invalid_type(self: Self) -> None:
        """Reject nonselectors even when their text matches a rule name."""
        for key in (True, None, 1.5):
            with pytest.raises(ValueError, match='number or name'):
                construct.select(cast(str, key), [str(key)], 'rule')


# !SECTION
