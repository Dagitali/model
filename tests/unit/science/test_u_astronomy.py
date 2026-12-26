"""
:mod:`tests.unit.science.test_u_astronomy` module.

Test astronomical distance and light travel time.
"""

from collections.abc import Callable
from typing import Self, cast

from modellang_core.science.astronomy import evaluate

# SECTION: TESTS


class TestLightTravel:
    """Exercise light travel."""

    def test_light_second(self: Self) -> None:
        """Keep the speed of light exact in SI units."""
        evaluate_typed = cast(Callable[[list[str]], str], evaluate)
        assert evaluate_typed(['light-time', '299792458', 'm']) == '1 s'


# !SECTION
