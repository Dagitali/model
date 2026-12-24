"""
:mod:`tests.unit.test_u_si` module.

Test conversion of temperature differences between SI scales.
"""

from typing import Self

from modellang_core.si import convert

# SECTION: TESTS


class TestUnitConversions:
    """Exercise unit conversions."""

    def test_temperature_interval(self: Self) -> None:
        """Convert temperature differences without an absolute offset."""
        assert convert(1, '°C', 'K', interval=True) == 1


# !SECTION
