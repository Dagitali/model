"""
:mod:`tests.unit.test_u_query` module.

Test date bounds for temporal database queries.
"""

from typing import Self

import pytest

from modellang_core.query import window

# SECTION: TESTS


class TestQueryWindows:
    """Exercise query windows."""

    def test_reversed_dates(self: Self) -> None:
        """Reject a time window whose end precedes its start."""
        with pytest.raises(ValueError, match='empty or reversed'):
            window('SELECT * DURING 2026-02-01 TO 2026-01-01')


# !SECTION
