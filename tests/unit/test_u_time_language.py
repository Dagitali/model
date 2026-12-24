"""
:mod:`tests.unit.test_u_time_language` module.

Test normalization of year-only time boundaries.
"""

from typing import Self

from modellang_core.time_language import boundary

# SECTION: TESTS


class TestTimeBoundaries:
    """Exercise time boundaries."""

    def test_bare_year(self: Self) -> None:
        """Interpret a bare year as the first day of January."""
        assert boundary('2026') == boundary('2026-01-01')
        assert boundary('2026') < boundary('2026-01-02')


# !SECTION
