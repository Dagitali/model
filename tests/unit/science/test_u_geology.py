"""
:mod:`tests.unit.science.test_u_geology` module.

Test age comparisons under measurement uncertainty.
"""

from collections.abc import Callable
from fractions import Fraction
from typing import Self

from modellang_core.science import geology

# SECTION: TYPE ALIASES


type Bounds = tuple[Fraction, Fraction]


# !SECTION


# SECTION: TESTS


class TestGeologicAges:
    """Exercise geologic ages."""

    def test_overlapping_intervals(self: Self) -> None:
        """Preserve uncertainty when age intervals overlap."""
        measurement: Callable[[str], Bounds] = geology.measurement
        compare: Callable[[Bounds, Bounds], str] = geology.compare
        assert compare(measurement('10 ± 2 Ma'), measurement('11 ± 2 Ma')) == 'UNKNOWN'


# !SECTION
