"""
:mod:`tests.unit.natural_language.test_u_conversation` module.

Test controlled-English translation.
"""

from typing import Self

import pytest

from modellang_core.natural_language.conversation import translate

# SECTION: TESTS


class TestConversationTranslation:
    """Exercise conversation translation."""

    @pytest.mark.parametrize(
        ('sentence', 'operation', 'expression'),
        [
            ('Is Tile a square?', 'prove', 'Tile is_a Square'),
            ('Is every tile a square?', 'theorem', '?x is_a Tile ⇒ ?x is_a Square'),
            ('Which objects are squares?', 'select', '?x where ?x is_a Square'),
            ('Each tile has color Blue.', 'rule', '?x is_a Tile ⇒ ?x has_a color Blue'),
            ('Tile has color Blue.', 'fact', 'Tile has_a color Blue'),
            (
                'All squares are rectangles.',
                'rule',
                '?x is_a Square ⇒ ?x is_a Rectangle',
            ),
            ('Tile is a square.', 'fact', 'Tile is_a Square'),
        ],
    )
    def test_translation(
        self: Self,
        sentence: str,
        operation: str,
        expression: str,
    ) -> None:
        """
        Preserve the operation and argument of each conversational form.

        Parameters
        ----------
        sentence, operation, expression : str
            English input, expected REPL operation, and MODEL argument.
        """
        assert translate(sentence) == (operation, expression)


# !SECTION
