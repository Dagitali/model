"""
:mod:`tests.unit.natural_language.test_u_translation` module.

Validate individual proposal and review fields.
"""

from typing import Self

import pytest

from modellang_core.natural_language.translation import is_sentence_line

# SECTION: TESTS


class TestSentenceLine:
    """Check one sentence field before interpreting it."""

    @pytest.mark.parametrize('value', [None, 1, ' ', 'A.\n', 'A.\rB.', 'A.\u2028B.'])
    def test_invalid_field(
        self: Self,
        value: object,
    ) -> None:
        """
        Reject nontext, blank fields, and line boundaries.

        Parameters
        ----------
        value : object
            Untrusted field from an adapter or review.
        """
        assert not is_sentence_line(value)

    def test_spanish_question(self: Self) -> None:
        """Keep accents and inverted punctuation in a single field."""
        assert is_sentence_line('¿Es S un rectángulo?')


# !SECTION
