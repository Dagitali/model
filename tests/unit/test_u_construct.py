"""
:mod:`tests.unit.test_u_construct` module.

Test name resolution in interactive proof construction.
"""

from typing import Self

import pytest

from modellang_core.construct import select

# SECTION: TESTS


class TestProofSelection:
    """Exercise proof selection."""

    def test_ambiguous_suffix(self: Self) -> None:
        """Require qualification when two names share a suffix."""
        names = ['One.step', 'Two.step']
        with pytest.raises(ValueError, match='expected one matching'):
            select('step', names, 'rule')  # type: ignore[no-untyped-call]
        assert select('Two.step', names, 'rule') == 1  # type: ignore[no-untyped-call]


# !SECTION
