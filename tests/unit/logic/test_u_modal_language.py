"""
:mod:`tests.unit.logic.test_u_modal_language` module.

Test controlled English for modal propositions.
"""

from typing import Self

import pytest

from modellang_core.logic.modal import parse_formula
from modellang_core.logic.modal_language import decode, encode

# SECTION: TESTS


class TestModalEnglish:
    """Exercise modal English."""

    @pytest.mark.parametrize(
        'sentence',
        [
            'Necessarily, every square is a rectangle.',
            'It is possible that Alice is a teacher.',
            'Alice cannot be a student.',
            'Alice might be a teacher.',
            'Alice must be a person.',
            'If it rains, the ground must be wet.',
            'Alice knows that Bob believes that it is not raining.',
            'Bob believes that Ada is a teacher.',
            'Alice knows that it rains.',
        ],
    )
    def test_round_trip(
        self: Self,
        sentence: str,
    ) -> None:
        """
        Preserve the formula when rendering and parsing modal English.

        Parameters
        ----------
        sentence : str
            Statement about a world or an agent's knowledge or belief.
        """
        formula = encode(sentence)
        assert parse_formula(encode(decode(formula))) == parse_formula(formula)

    def test_weather_statement(self: Self) -> None:
        """Translate a weather statement into its atomic proposition."""
        assert encode('It rains.') == 'Raining'


# !SECTION
