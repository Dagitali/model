"""
:mod:`tests.unit.test_u_conversation` module.

Test controlled-English translation and temporary query naming.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core import conversation

# SECTION: TESTS


class TestConversationTranslation:
    """Exercise conversation translation."""

    def test_answer_rejects_selection(self: Self) -> None:
        """Keep tabular queries out of proof evaluation."""
        with pytest.raises(ValueError, match='expected a proof request'):
            conversation.answer(('Tiles', {}, [], []), ('select', (('?x',), ())))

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
        translate: Callable[[str], tuple[str, str]] = conversation.translate
        assert translate(sentence) == (operation, expression)

    def test_query_name(self: Self) -> None:
        """Avoid overwriting existing queries with a temporary selection."""
        temporary: Callable[[str, str, str], str] = conversation.temporary
        source = 'queries:\n  repl_query:\n  repl_query_:'
        result = temporary(source, 'select', '?x where ?x is_a Square')
        assert result.splitlines()[1] == '  repl_query__:'


# !SECTION
