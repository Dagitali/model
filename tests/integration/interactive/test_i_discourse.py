"""
:mod:`tests.integration.interactive.test_i_discourse` module.

Test reference resolution across REPL turns.

Notes
-----
Cover ambiguous subjects, missing context, and conflicting aliases.
"""

from typing import Self

from modellang_core import Repl
from tests import EXAMPLES
from tests.support.cli import cli_error
from tests.support.repl import ReplSuite, run_script

# SECTION: TESTS


class TestDiscourse(ReplSuite):
    """Exercise reference resolution across REPL turns."""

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

    def test_ambiguous(self: Self) -> None:
        """Request clarification for ambiguous references."""
        self.send('Tile and Block are squares.')
        old = self.shell.source
        assert ':choose' in self.send('It has four sides.')
        assert old == self.shell.source
        self.assert_rejected(':choose 3', 'Choose a listed number')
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

    def test_class(self: Self) -> None:
        """Resolve a reference to a class."""
        self.send('A square is a rectangle.', 'It has four equal sides.')
        assert '?x is_a Square ⇒ ?x has_a equal_side_count 4' in self.shell.source
        assert 'UNKNOWN' in self.send('Is it also a rhombus?')
        assert 'PROVED' in self.send('Does it have four equal sides?')
        assert 'It is_a' not in self.shell.source

    def test_dictionary_choices(self: Self) -> None:
        """Keep a choice local to its turn and qualify saved assertions."""
        self.shell = Repl(EXAMPLES / 'language/cells/workspace.model')
        original = self.shell.source
        prompt = self.send(':term Cell')
        assert '1. class Biology.Cell, 2. class Spreadsheet.Cell' in prompt
        assert self.send(':choose 2').strip() == 'class Spreadsheet.Cell'
        assert self.shell.source == original
        assert ':choose' in self.send('Sample is a Cell.')
        self.send(':cancel')
        assert self.shell.source == original
        assert ':choose' in self.send('Sample is a cell.')
        assert 'Accepted Sample is_a Biology.Cell' in self.send(':choose 1')
        assert 'PROVED' in self.send('Is Sample a living cell?')
        assert 'UNKNOWN' in self.send('Is it a Spreadsheet.Cell?')
        assert ':choose' in self.send('Which objects are cells?')
        self.send(':cancel', ':undo')
        assert self.shell.source == original

    def test_dictionary_lookup(self: Self) -> None:
        """Resolve names and labels without changing the current proof."""
        self.shell = Repl(EXAMPLES / 'language/cells/workspace.model')
        self.send('Sample is a Spreadsheet.Cell.', 'Is Sample a cell?', ':choose 2')
        explanation = self.send('Why?')
        assert 'class Biology.Cell' in self.send(':term Biology.Cell')
        assert 'class Spreadsheet.Cell' in self.send(':term grid cell')
        assert self.send('Why?') == explanation
        self.assert_rejected(':term Missing.Cell', 'Unknown dictionary term')
        self.send(':new')
        self.assert_rejected(':term Cell', 'Unknown dictionary term')

    def test_dictionary_namespace(self: Self) -> None:
        """Look up local labels, inflections, and fixed-arity predicates."""
        self.shell = Repl(EXAMPLES / 'language/mice.model')
        assert self.send(':term Animals.mice').strip() == 'class Mouse'
        assert self.send(':term chases').strip() == 'formula predicate Chases'
        self.send('Jerry is a mouse.')
        assert 'UNKNOWN' in self.send('Is Jerry small?')

    def test_dictionary_qualified_case(self: Self) -> None:
        """Distinguish the Identity class from the identity relation."""
        self.shell = Repl(EXAMPLES / 'math/category.model')
        assert self.send(':term cat.Identity').strip() == 'class cat.Identity'
        assert self.send(':term cat.identity').strip() == 'predicate cat.identity'
        assert 'StdCategory.Identity (class' in self.send(':define cat.Identity')
        assert 'StdCategory.identity (predicate' in self.send(':define cat.identity')

    def test_dictionary_standard(self: Self) -> None:
        """Search without imports and resolve only directly imported names."""
        before = self.shell.source
        matches = self.send(':dictionary square')
        assert 'StdGeometry.Square' in matches and 'StdAlgebra.square' in matches
        self.assert_rejected(':define square', 'ambiguous standard term')
        assert 'geometry.model:' in self.send(':define StdGeometry.Square')
        assert self.shell.source == before
        self.assert_rejected(':term StdGeometry.Square', 'Unknown dictionary term')
        self.shell = Repl(EXAMPLES / 'standard.model')
        assert self.send(':term geo.Square').strip() == 'class geo.Square'
        assert self.send(':term alg.square').strip() == 'math alg.square'
        assert self.send(':term natural number').strip() == 'class num.NaturalNumber'

    def test_eof(self: Self) -> None:
        """Handle end of input while resolving a reference."""
        source = 'Ada has mentor Eve.\nIs she a student?\n'
        assert 'Unresolved' in cli_error(source=source)

    def test_fresh(self: Self) -> None:
        """Reset discourse state for a fresh workspace."""
        self.send(':alias pupil = Student', 'Ada is a pupil.', ':new')
        assert not self.shell.context.aliases
        self.assert_rejected('Is she a pupil?', 'refer to')
        self.send(':undo')
        assert 'PROVED' in self.send('Is she a pupil?')

    def test_individual(self: Self) -> None:
        """Resolve a reference to an individual."""
        self.send('Tile is a square.', 'It has four sides.')
        assert 'Tile has_a sides 4' in self.shell.source
        assert '\n4\n' in self.send('How many sides does it have?')
        assert 'UNKNOWN' in self.send('Is it a circle?')
        assert 'PROVED' in self.send('Is it a square?')

    def test_loaded_labels(self: Self) -> None:
        """Use vocabulary from the loaded ontology."""
        self.shell = Repl(EXAMPLES / 'language/campus.model')
        self.send('Joseph is a pupil.')
        assert 'Jose is_a Learner' in self.shell.source
        assert 'PROVED' in self.send('Is he a student?')
        assert 'UNKNOWN Jose is_a Employee' in self.send('Is he a staff member?')

    def test_missing_bridge(self: Self) -> None:
        """Handle an absent link between statements."""
        transcript = run_script('context')
        assert 'UNKNOWN ?x is_a Square ⇒ ?x is_a Rhombus' in transcript
        assert 'PROVED ?x is_a Square ⇒ ?x is_a Rhombus' in transcript
        assert 'Therefore Tile is a rhombus.' in transcript

    def test_no_subject(self: Self) -> None:
        """Handle a missing subject."""
        for sentence in ['Is it a circle?', 'She has two cats.', 'They are a team.']:
            self.assert_rejected(sentence, 'refer to')


# !SECTION
