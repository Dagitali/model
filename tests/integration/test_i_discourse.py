"""
:mod:`tests.integration.test_i_discourse` module.

Test reference resolution across REPL turns.

Notes
-----
Cover ambiguous subjects, missing context and conflicting aliases.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core import Repl
from modellang_core.cli import ACTIONS, SUBCOMMANDS
from modellang_core.packages import COMMANDS
from tests.support.cli import invoke
from tests.support.repl import ReplSuite

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[2] / 'examples'


# !SECTION


# SECTION: TESTS


class TestDiscourse(ReplSuite):
    """Exercise reference resolution across REPL turns."""

    def test_class(self: Self) -> None:
        """Resolve a reference to a class."""
        self.send('A square is a rectangle.', 'It has four equal sides.')
        assert '?x is_a Square ⇒ ?x has_a equal_side_count 4' in self.shell.source
        assert 'UNKNOWN' in self.send('Is it also a rhombus?')
        assert 'PROVED' in self.send('Does it have four equal sides?')
        assert 'It is_a' not in self.shell.source

    def test_missing_bridge(self: Self) -> None:
        """Handle an absent link between statements."""
        result = invoke(source=(D / 'repl/context.repl').read_text())
        assert result[0] == 0, result[2]
        assert 'UNKNOWN ?x is_a Square ⇒ ?x is_a Rhombus' in result[1]
        assert 'PROVED ?x is_a Square ⇒ ?x is_a Rhombus' in result[1]
        assert 'Therefore Tile is a rhombus.' in result[1]

    def test_individual(self: Self) -> None:
        """Resolve a reference to an individual."""
        self.send('Tile is a square.', 'It has four sides.')
        assert 'Tile has_a sides 4' in self.shell.source
        assert '\n4\n' in self.send('How many sides does it have?')
        assert 'UNKNOWN' in self.send('Is it a circle?')
        assert 'PROVED' in self.send('Is it a square?')

    def test_no_subject(self: Self) -> None:
        """Handle a missing subject."""
        for sentence in ['Is it a circle?', 'She has two cats.', 'They are a team.']:
            with pytest.raises(ValueError, match='refer to'):
                self.send(sentence)

    def test_ambiguous(self: Self) -> None:
        """Request clarification for ambiguous references."""
        self.send('Tile and Block are squares.')
        old = self.shell.source
        assert ':choose' in self.send('It has four sides.')
        assert old == self.shell.source
        with pytest.raises(ValueError):
            self.send(':choose 3')
        assert old == self.shell.source
        self.send(':choose 2')
        assert 'Tile has_a sides 4' in self.shell.source
        assert 'Block has_a' not in self.shell.source
        self.send(':undo')
        assert old == self.shell.source
        assert ':choose' in self.send('Is it a square?')

    def test_cancel(self: Self) -> None:
        """Cancel an outstanding clarification."""
        self.send('Ada has mentor Eve.')
        old = self.shell.source
        assert 'individual Eve' in self.send('She is a student.')
        self.send(':cancel')
        assert old == self.shell.source
        assert self.shell.pending is None

    def test_alias(self: Self) -> None:
        """Use a locally defined alias."""
        self.send(
            ':alias four sided figure = Quadrilateral',
            'Tile is a four sided figure.',
        )
        assert 'Tile is_a Quadrilateral' in self.shell.source
        assert 'PROVED' in self.send('Is it a four sided figure?')
        assert 'four sided' not in self.shell.source

    def test_alias_collision(self: Self) -> None:
        """Reject conflicting aliases."""
        self.send(':alias figure = Square', ':alias figure = Rectangle')
        assert 'class Rectangle' in self.send('Tile is a figure.')
        self.send('2')
        assert 'Tile is_a Square' in self.shell.source

    def test_loaded_labels(self: Self) -> None:
        """Use vocabulary from the loaded ontology."""
        self.shell = Repl(D / 'language/campus.model')
        self.send('Joseph is a pupil.')
        assert 'Jose is_a Learner' in self.shell.source
        assert 'PROVED' in self.send('Is he a student?')
        assert 'UNKNOWN Jose is_a Employee' in self.send('Is he a staff member?')

    def test_fresh(self: Self) -> None:
        """Reset discourse state for a fresh workspace."""
        self.send(':alias pupil = Student', 'Ada is a pupil.', ':new')
        assert not self.shell.context.aliases
        with pytest.raises(ValueError):
            self.send('Is she a pupil?')
        self.send(':undo')
        assert 'PROVED' in self.send('Is she a pupil?')

    def test_eof(self: Self) -> None:
        """Handle end of input while resolving a reference."""
        code, _, err = invoke(source='Ada has mentor Eve.\nIs she a student?\n')
        assert code == 2
        assert 'Unresolved' in err


class TestHelp:
    """Verify the interactive and command-line help topics."""

    @pytest.mark.parametrize(
        'topic',
        [
            '',
            *ACTIONS,
            *SUBCOMMANDS,
            *COMMANDS,
            'lsp',
            'db query',
            'analogy verify',
            'document build',
            'modal encode',
            'probability encode',
        ],
    )
    def test_help_options(
        self: Self,
        topic: str,
    ) -> None:
        """
        Check both help options for every command and selected subcommands.

        Parameters
        ----------
        topic : str
            Command path, or an empty string for top-level help.
        """
        args = topic.split()
        status, output, error = invoke(*args, '--help')
        assert (status, error) == (0, '')
        assert 'usage: model' in output
        assert invoke(*args, '-h') == (0, output, '')

    def test_specific(self: Self) -> None:
        """Display help for a specific topic."""
        out = invoke('prove', '--help')[1]
        assert '--certificate' in out
        assert '--adapter' not in out
        assert ':alias' in invoke('repl', '-h')[1]


# !SECTION
