"""
:mod:`tests.unit.test_u_temporal` module.

Test calendar arithmetic across leap days.
"""

from typing import Self

from modellang_core.temporal import day, iso

# SECTION: TESTS


class TestCalendarDates:
    """Exercise calendar dates."""

    def test_leap_day(self: Self) -> None:
        """Round-trip a leap day through ordinal date arithmetic."""
        assert iso(day('2024-02-28') + 1) == '2024-02-29'
        assert iso(day('2024-02-29') + 1) == '2024-03-01'


# !SECTION
