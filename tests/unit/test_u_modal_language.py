"""
:mod:`tests.unit.test_u_modal_language` module.

Test controlled English for modal propositions.
"""

from typing import Self

from modellang_core.modal_language import encode

# SECTION: TESTS


class TestModalEnglish:
    """Exercise modal English."""

    def test_weather_statement(self: Self) -> None:
        """Translate a weather statement into its atomic proposition."""
        assert encode('It rains.') == 'Raining'


# !SECTION
