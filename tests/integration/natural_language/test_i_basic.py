"""
:mod:`tests.integration.natural_language.test_i_basic` module.

Round-trip simple English through native MODEL source.
"""

from typing import Self

from modellang_core import decode, encode

# SECTION: TESTS


class TestBasic:
    """Round-trip simple English through native MODEL source."""

    def test_round_trip(self: Self) -> None:
        """Preserve a fact and a question about it."""
        text = 'Tile is a square.\nIs Tile a square?'
        assert decode(encode(text, 'Shapes')) == text


# !SECTION
