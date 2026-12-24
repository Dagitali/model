"""
:mod:`tests.unit.test_u_geology` module.

Test age comparisons under measurement uncertainty.
"""

from typing import Self

from modellang_core.geology import compare, measurement

# SECTION: TESTS


class TestGeologicAges:
    """Exercise geologic ages."""

    def test_overlapping_intervals(self: Self) -> None:
        """Preserve uncertainty when age intervals overlap."""
        assert compare(measurement('10 ± 2 Ma'), measurement('11 ± 2 Ma')) == 'UNKNOWN'


# !SECTION
