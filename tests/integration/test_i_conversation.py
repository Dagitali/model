"""
:mod:`tests.integration.test_i_conversation` module.

Test conversational queries and explanations.

Notes
-----
Check the direction of implications and the effect of undoing a turn.
"""

import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import Repl
from modellang_core.cli import ACTIONS, SUBCOMMANDS, main
from modellang_core.kernel import replay
from modellang_core.packages import COMMANDS
from tests.support.cli import invoke

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[2] / 'examples'
SQUARES = [
    'Every square is a rectangle.',
    'Every rectangle is a quadrilateral.',
    'Tile is a square.',
]


# !SECTION


# SECTION: TESTS


class TestConversation:
    """Exercise conversational queries and explanations."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(self: Self) -> None:
        """Prepare an interactive workspace for each conversation."""
        self.session = Repl()

    def send(
        self: Self,
        *lines: str,
    ) -> str:
        """
        Feed consecutive turns to the workspace and collect the transcript.

        Parameters
        ----------
        *lines : str
            Lines in their original order.

        Returns
        -------
        str
            Captured interactive output.
        """
        with redirect_stdout(io.StringIO()) as out:
            for line in lines:
                self.session.feed(line)
        return out.getvalue()

    def test_replayed_explanation(self: Self) -> None:
        """Explain a replayed derivation."""
        self.send(*SQUARES)
        before = self.session.source
        with patch('modellang_core.certificates.replay', wraps=replay) as checker:
            result = self.send('Is Tile a quadrilateral?')
            checker.assert_called_once()
        assert 'PROVED' in result
        proof = self.send('Why?')
        for text in [
            'Given Tile is a square',
            'Every square is a rectangle',
            'Every rectangle is a quadrilateral',
            'Therefore Tile is a quadrilateral',
        ]:
            assert text in proof
        assert self.send(':why') == proof
        assert before == self.session.source

    def test_no_converse(self: Self) -> None:
        """Avoid inferring the converse of a rule."""
        self.send(*SQUARES)
        assert 'PROVED' in self.send('Is every square a quadrilateral?')
        assert 'Assume x is a square' in self.send('Why?')
        assert 'UNKNOWN' in self.send('Is every rectangle a square?')
        assert 'opposite has not been proved' in self.send('Why?')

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

    def test_plural(self: Self) -> None:
        """Handle plural class labels."""
        self.send('All squares are rectangles.', 'Tile is a square.')
        assert 'Tile' in self.send('Which objects are rectangles?')

    def test_undo(self: Self) -> None:
        """Undo a conversation turn."""
        self.send(*SQUARES, 'Is Tile a quadrilateral?', ':undo')
        with pytest.raises(ValueError):
            self.send('Why?')
        assert 'UNKNOWN' in self.send('Is Tile a quadrilateral?')

    def test_invalid(self: Self) -> None:
        """Reject unsupported conversational input."""
        self.send(*SQUARES)
        for bad in [
            'Tile is not a rectangle.',
            'Every square is a rectangle. Bob is a cat.',
            'Tile has a side.',
            'Some squares are circles.',
            'Can you guess?',
        ]:
            before = self.session.source
            with pytest.raises(ValueError):
                self.send(bad)
            assert before == self.session.source

    def test_mix(self: Self) -> None:
        """Mix commands and controlled sentences."""
        self.send('Every square is a rectangle.', 'Tile is_a Square')
        assert 'PROVED' in self.send(':ask Tile is_a Rectangle')
        assert 'Tile is a square' in self.send(':why')
        assert 'PROVED' in self.send('Is Tile a rectangle?')

    def test_invalidate(self: Self) -> None:
        """Invalidate stale answers after edits."""
        self.send(*SQUARES, 'Is Tile a rectangle?', ':new')
        with pytest.raises(ValueError):
            self.send('Why?')
        self.send(
            'Tile is a square.',
            'Is Tile a square?',
            'Which objects are squares?',
        )
        with pytest.raises(ValueError):
            self.send('Why?')

    def test_save(self: Self) -> None:
        """Save the conversation's ontology."""
        with TemporaryDirectory() as d:
            path = Path(d) / 'shapes.model'
            self.send(*SQUARES, 'Is Tile a quadrilateral?', ':save ' + str(path))
            assert 'proofs:' not in path.read_text()
            self.session = Repl(path)
            assert 'PROVED' in self.send('Is Tile a quadrilateral?')

    def test_typed(self: Self) -> None:
        """Use typed declarations in conversation."""
        self.session = Repl(D / 'analogy/ecology.model')
        assert 'PROVED' in self.send('Is every tree an organism?')
        assert 'Solver evidence' in self.send('Why?')
        assert 'UNKNOWN' in self.send('Is every organism a tree?')

    def test_refutation(self: Self) -> None:
        """Explain a refuted statement."""
        self.send(
            ':replace',
            'ontology: Logic',
            'version: 1',
            'classes:',
            '  - Bird',
            'individuals:',
            '  - Ada',
            'axioms:',
            '  excluded: ¬Bird(Ada)',
            ':end',
        )
        assert 'DISPROVED' in self.send('Is Ada a bird?')
        assert 'excluded' in self.send('Why?')


class TestLaunch:
    """Check the command-line entry points for conversation and help."""

    def test_bare(self: Self) -> None:
        """Check a bare input line."""
        source = (D / 'repl/conversation.repl').read_text()
        result = invoke(source=source)
        assert result == invoke('repl', source=source)
        assert result[0] == 0
        assert 'Therefore Tile is a quadrilateral' in result[1]

    def test_help(self: Self) -> None:
        """Show conversational help."""
        code, out, err = invoke('--help')
        assert (code, err) == (0, '')
        for topic in ('model COMMAND --help', 'model repl', 'conversational REPL'):
            assert topic in out

    def test_all_topics(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Check every help topic.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for topic in [
            *ACTIONS,
            *COMMANDS,
            *SUBCOMMANDS,
            'lsp',
            'analogy verify',
            'db query',
        ]:
            with (
                subtests.test(topic=topic),
                redirect_stdout(io.StringIO()) as out,
                redirect_stderr(io.StringIO()),
            ):
                try:
                    status = main([*topic.split(), '--help'])
                except SystemExit as exc:
                    status = exc.code
                assert status == 0
                assert 'usage: model' in out.getvalue()

    def test_unknown(self: Self) -> None:
        """Handle an unknown help request."""
        assert invoke('help', 'no_such_topic')[0] == 2

    def test_inside(self: Self) -> None:
        """Check help inside an interactive session."""
        code, out, err = invoke(source='help\n:quit\n')
        assert (code, err) == (0, '')
        assert 'Why?' in out


# !SECTION
