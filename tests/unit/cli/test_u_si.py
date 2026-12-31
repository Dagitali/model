"""
:mod:`tests.unit.cli.test_u_si` module.

Preserve signed numbers when parsing unit conversions.
"""

from typing import Self

from tests.support.cli import cli_output

# SECTION: TESTS


class TestSi:
    """Preserve signed numbers when parsing unit conversions."""

    def test_negative_fraction(self: Self) -> None:
        """Keep the sign and exact value of a fractional operand."""
        assert cli_output('si', 'convert', '-1/2', 'm', 'to', 'cm').strip() == '-50 cm'


# !SECTION
