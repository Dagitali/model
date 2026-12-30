"""
:mod:`tests.unit.storage.test_u_query` module.

Test date bounds for temporal database queries.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core.storage import query

# SECTION: TESTS


class TestQueryWindows:
    """Exercise query windows."""

    def test_reversed_dates(self: Self) -> None:
        """Reject a time window whose end precedes its start."""
        window: Callable[[str], tuple[str, tuple[int, int] | None]] = query.window
        with pytest.raises(ValueError, match='empty or reversed'):
            window('SELECT * DURING 2026-02-01 TO 2026-01-01')


# !SECTION
