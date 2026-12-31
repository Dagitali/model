"""
:mod:`tests.unit.logic.test_u_temporal` module.

Test calendar arithmetic across leap days.
"""

from collections.abc import Callable
from typing import Self

from modellang_core.logic import temporal

# SECTION: TESTS


class TestCalendarDates:
    """Exercise calendar dates."""

    def test_leap_day(self: Self) -> None:
        """Round-trip a leap day through ordinal date arithmetic."""
        iso: Callable[[int], str] = temporal.iso
        day: Callable[[str], int] = temporal.day
        assert iso(day('2024-02-28') + 1) == '2024-02-29'
        assert iso(day('2024-02-29') + 1) == '2024-03-01'


# !SECTION
