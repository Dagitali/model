"""
:mod:`tests.unit.natural_language.test_u_modal` module.

Test controlled English for modal propositions.
"""

from typing import Self

import pytest

from modellang_core.logic.modal import parse_formula
from modellang_core.natural_language.modal import decode, encode

# SECTION: TESTS


class TestModalEnglish:
    """Exercise modal English."""

    @pytest.mark.parametrize(
        ('sentence', 'formula'),
        [
            ('If necessarily, P, then Q.', '□P ⇒ Q'),
            ('If actually, P, Q.', '@P ⇒ Q'),
            ('If contingently, P, then necessarily, Q.', 'contingently P ⇒ □Q'),
            ('If Alice knows that necessarily, P, then Q.', 'Alice knows □P ⇒ Q'),
            ('If if P, then Q, then R.', '(P ⇒ Q) ⇒ R'),
            ('If P, then if Q, then R.', 'P ⇒ (Q ⇒ R)'),
        ],
    )
    def test_conditional_scope(
        self: Self,
        sentence: str,
        formula: str,
    ) -> None:
        """
        Keep prefix commas and nested conclusions inside their own clauses.

        Parameters
        ----------
        sentence : str
            Conditional in controlled English.
        formula : str
            Independently specified grouping of the logical operators.
        """
        expected = parse_formula(formula)
        assert parse_formula(encode(sentence)) == expected
        assert parse_formula(encode(decode(formula))) == expected

    @pytest.mark.parametrize(
        'sentence',
        ['If necessarily, P.', 'If P, then Q, then R.', 'If if P, then Q.'],
    )
    def test_incomplete_or_extra_clauses(
        self: Self,
        sentence: str,
    ) -> None:
        """
        Reject a missing conclusion or an unconsumed clause.

        Parameters
        ----------
        sentence : str
            Malformed conditional.
        """
        with pytest.raises(ValueError):
            encode(sentence)

    @pytest.mark.parametrize(
        'sentence',
        [
            'Actually.',
            'If is a Teacher.',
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
