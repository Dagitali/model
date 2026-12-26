"""
:mod:`tests.unit.science.test_u_meteorology` module.

Test time zone conversion for weather observations.
"""

from collections.abc import Callable
from typing import Self

from modellang_core.science import meteorology
from tests.support import InvalidInputSuite

# SECTION: TESTS


@InvalidInputSuite.cases(
    [
        ('2026-01-01T11:00', 'explicit UTC offset'),
        ('2026-02-29T01:00Z', 'invalid observation time'),
        ('2026-01-01T12:00+00:65', 'explicit UTC offset'),
        ('0001-01-01T00:00+01:00', 'invalid observation time'),
    ],
)
class TestInvalidTimes(InvalidInputSuite):
    """Reject invalid dates, offsets, and UTC rollover before year one."""

    parse_input = staticmethod(meteorology.timestamp)


class TestObservationTimes:
    """Exercise observation times."""

    def test_utc_rollover(self: Self) -> None:
        """Normalize a local timestamp across a calendar year boundary."""
        timestamp: Callable[[str], str] = meteorology.timestamp
        assert timestamp('2026-01-01T00:15+01:00') == '2025-12-31T23:15:00Z'


# !SECTION
