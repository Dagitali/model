"""
:mod:`tests.unit.test_u_meteorology` module.

Test time zone conversion for weather observations.
"""

from typing import Self

from modellang_core.meteorology import timestamp

# SECTION: TESTS


class TestObservationTimes:
    """Exercise observation times."""

    def test_utc_rollover(self: Self) -> None:
        """Normalize a local timestamp across a calendar year boundary."""
        assert timestamp('2026-01-01T00:15+01:00') == '2025-12-31T23:15:00Z'


# !SECTION
