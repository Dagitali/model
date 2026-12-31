"""
:mod:`tests.integration.natural_language.test_i_conversation` module.

Test conversational queries and explanations.

Notes
-----
Check mixed native and English input and the effect of undoing a turn.
"""

from typing import Self

from tests import EXAMPLES
from tests.support.cli import cli_output, invoke
from tests.support.learning import SQUARES
from tests.support.repl import ReplSuite

# SECTION: TESTS


class TestConversation(ReplSuite):
    """Exercise conversational queries and explanations."""

    def test_invalid(self: Self) -> None:
        """Reject unsupported conversational input."""
        self.send(*SQUARES)
        for bad, reason in [
            ('Tile is not a rectangle.', 'CONTRADICTION'),
            ('Every square is a rectangle. Bob is a cat.', 'Unsupported sentence'),
            ('Tile has a side.', 'explicit property'),
            ('Some squares are circles.', 'Unsupported sentence'),
            ('Can you guess?', 'Unsupported sentence'),
        ]:
            self.assert_rejected(bad, reason)

    def test_invalidate(self: Self) -> None:
        """Invalidate stale answers after edits."""
        self.send(*SQUARES, 'Is Tile a rectangle?', ':new')
        self.assert_rejected('Why?', 'yes/no question')
        self.send(
            'Tile is a square.',
            'Is Tile a square?',
            'Which objects are squares?',
        )
        self.assert_rejected('Why?', 'yes/no question')

    def test_mix(self: Self) -> None:
        """Mix commands and controlled sentences."""
        self.send('Every square is a rectangle.', 'Tile is_a Square')
        assert 'PROVED' in self.send(':ask Tile is_a Rectangle')
        assert 'Tile is a square' in self.send(':why')
        assert 'PROVED' in self.send('Is Tile a rectangle?')

    def test_plural(self: Self) -> None:
        """Handle plural class labels."""
        self.send('All squares are rectangles.', 'Tile is a square.')
        assert 'Tile' in self.send('Which objects are rectangles?')

    def test_properties(self: Self) -> None:
        """Query property values."""
        self.send(*SQUARES, 'Every rectangle has 4 sides.')
        assert 'PROVED' in self.send('Does Tile have 4 sides?')
        assert 'Every rectangle' in self.send('Why?')
        assert '\n4\n' in self.send('How many sides does Tile have?')
        assert 'UNKNOWN' in self.send('Does Tile have 5 sides?')

    def test_relation(self: Self) -> None:
        """Express a relationship between individuals."""
        self.send('Ada has mentor Eve.')
        assert 'PROVED' in self.send('Does Ada have mentor Eve?')
        assert 'UNKNOWN' in self.send('Does Eve have mentor Ada?')

    def test_undo(self: Self) -> None:
        """Undo a conversation turn."""
        self.send(*SQUARES, 'Is Tile a quadrilateral?', ':undo')
        self.assert_rejected('Why?', 'yes/no question')
        assert 'UNKNOWN' in self.send('Is Tile a quadrilateral?')


class TestLaunch:
    """Check the command-line entry points for conversation and help."""

    def test_bare(self: Self) -> None:
        """Check a bare input line."""
        source = (EXAMPLES / 'repl/conversation.repl').read_text(encoding='utf8')
        result = cli_output(source=source)
        assert result == cli_output('repl', source=source)
        assert 'Therefore Tile is a quadrilateral' in result

    def test_help(self: Self) -> None:
        """Show conversational help."""
        out = cli_output('--help')
        assert 'model help' not in out
        for topic in ('model COMMAND --help', 'model repl', 'conversational REPL'):
            assert topic in out

    def test_inside(self: Self) -> None:
        """Check help inside an interactive session."""
        out = cli_output(source='help\n:quit\n')
        assert 'Why?' in out

    def test_removed_help_command(self: Self) -> None:
        """Reject obsolete help commands while preserving command help."""
        for topic in ('', 'prove', 'repl', 'db query', 'no_such_topic'):
            code, out, err = invoke('help', *topic.split())
            assert (code, out) == (2, '')
            assert '--help' in err
        cli_output('prove', '--help')


# !SECTION
