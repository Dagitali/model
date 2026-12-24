"""
:mod:`tests.integration.test_i_learning` module.

Test proposed changes to Horn theories.

Notes
-----
Exercise approval, rejection, undo and stale proposals.
"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import Repl
from modellang_core.kernel import replay
from tests.support.cli import invoke
from tests.support.learning import BRIDGE, D

# SECTION: CONSTANTS


FACT = [
    ':rule recognize: ?x is_a Rectangle ∧ ?x has_a equal_side_count 4 ⇒ ?x is_a Rhombus',
    'Tile is a rectangle.',
    'Is it a rhombus?',
]


# !SECTION


# SECTION: TESTS


class TestLearning:
    """Exercise proposed changes to Horn theories."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(self: Self) -> None:
        """Prepare a fresh interactive learning session."""
        self.shell = Repl()

    def send(
        self: Self,
        *lines: str,
    ) -> str:
        """
        Collect the transcript for the supplied learning commands.

        Parameters
        ----------
        *lines : str
            Lines in their original order.

        Returns
        -------
        str
            Captured responses in turn order.
        """
        with redirect_stdout(StringIO()) as out:
            for line in lines:
                self.shell.feed(line)
        return out.getvalue()

    def test_hypothetical(self: Self) -> None:
        """Preview a hypothetical premise."""
        self.send(*BRIDGE)
        original = self.shell.source
        with patch('modellang_core.certificates.replay', wraps=replay) as verifier:
            report = self.send(':learn')
            verifier.assert_called_once()
        assert (
            '?x is_a Rectangle ∧ ?x has_a equal_side_count 4 ⇒ ?x is_a Rhombus'
            in report
        )
        assert original == self.shell.source
        assert 'do not establish' in self.send('Why?')
        assert 'UNKNOWN' in self.send('Is it a rhombus?')

    def test_approved(self: Self) -> None:
        """Apply an approved proposal."""
        self.send(*BRIDGE, ':learn')
        report = self.send(':approve 1', 'Why?')
        assert 'ASSUMED' in report
        assert 'ASSUMPTION 1' in report
        assert 'PROVED' in report
        assert '[ASSUMPTION 1]' in self.send('Tile is a square.', 'Is it a rhombus?')
        assert 'ASSUMPTION' not in self.send('Is it a rectangle?', 'Why?')
        with pytest.raises(ValueError):
            self.send(':approve 1')

    def test_ground(self: Self) -> None:
        """Suggest a ground premise."""
        report = self.send(*FACT, ':learn')
        assert 'Rule recognize needs Tile has_a equal_side_count 4' in report
        self.send(':approve 1')
        assert 'ASSUMPTION 1' in self.send('Why?')
        assert '[ASSUMPTION 1]' in self.send('Does Tile have four equal sides?')
        assert 'UNKNOWN' in self.send('Block is a rectangle.', 'Is it a rhombus?')

    def test_undo(self: Self) -> None:
        """Undo an approved change."""
        self.send(*BRIDGE)
        before = self.shell.source
        self.send(':learn', ':approve 1', ':undo')
        assert before == self.shell.source
        assert 'UNKNOWN' in self.send('Is it a rhombus?')
        assert 'No approved' in self.send(':assumptions')

    def test_rejection(self: Self) -> None:
        """Leave the theory intact after rejection."""
        self.send(*FACT, ':learn')
        before = self.shell.source
        self.send(':reject')
        assert before == self.shell.source
        with pytest.raises(ValueError):
            self.send(':approve 1')

    def test_stale(self: Self) -> None:
        """Detect stale proposals."""
        for change in [
            ':undo',
            ':new',
            'Tile is a square.',
            'Is every square a rectangle?',
            ':alias pupil = Student',
        ]:
            self.shell = Repl()
            self.send(*BRIDGE, ':learn', change)
            with pytest.raises(ValueError):
                self.send(':approve 1')

    def test_invalid_number(self: Self) -> None:
        """Reject an invalid proposal number."""
        self.send(*BRIDGE, ':learn')
        for n in ['0', '2', 'yes', '-1']:
            with pytest.raises(ValueError):
                self.send(':approve ' + n)
        assert '# MODEL assumption' not in self.shell.source

    def test_custom(self: Self) -> None:
        """Evaluate a custom proposal."""
        self.send('Every square is a rectangle.', 'Is every square a polygon?')
        before = self.shell.source
        for premise in [
            '?z is_a Square ⇒ ?z is_a Polygon',
            'Tile is_a Person',
            '?x is_a Rectangle ⇒ ?z is_a Polygon',
        ]:
            with pytest.raises(ValueError):
                self.send(':propose ' + premise)
        self.send(':propose ?z is_a Rectangle ⇒ ?z is_a Polygon')
        assert before == self.shell.source
        assert 'PROVED' in self.send(':approve 1')

    def test_recursive(self: Self) -> None:
        """Handle recursive rule dependencies."""
        self.send(
            ':rule top: ?x is_a B ⇒ ?x is_a A',
            ':rule bottom: ?x is_a C ⇒ ?x is_a B',
            ':rule cycle: ?x is_a A ⇒ ?x is_a C',
            'Is Tile a A?',
            ':learn',
        )
        assert [p.statement for p in self.shell.proposals] == [
            'Tile is_a B',
            'Tile is_a C',
        ]
        self.send(':approve 2')
        assert 'ASSUMPTION 1 · Tile is_a C' in self.send('Why?')

    def test_multiple_missing(self: Self) -> None:
        """Identify multiple unresolved premises."""
        self.send(FACT[0], 'Is Tile a rhombus?')
        result = self.send(':learn')
        assert 'Tile is_a Rectangle' in result
        assert 'Tile has_a equal_side_count 4' in result
        assert not self.shell.proposals

    def test_no_evidence(self: Self) -> None:
        """Handle absent supporting evidence."""
        self.send('Is Tile a circle?', ':learn')
        assert not self.shell.proposals
        with pytest.raises(ValueError):
            self.send(':propose Tile is_a Circle')
        with pytest.raises(ValueError):
            self.send(':approve 1')

    def test_multivariable(self: Self) -> None:
        """Check rules with several variables."""
        self.send(
            ':rule ancestry: ?x parent ?y ∧ ?y parent ?z ⇒ ?x grandparent ?z',
            'Ada parent Betty',
            ':ask Ada grandparent Carl',
            ':learn',
        )
        assert self.shell.proposals[0].statement == 'Betty has_a parent Carl'
        assert 'PROVED' in self.send(':approve 1')

    def test_reopen(self: Self) -> None:
        """Reopen a workspace containing approved assumptions."""
        with TemporaryDirectory() as directory:
            for n, case in enumerate([BRIDGE, FACT]):
                dest = Path(directory) / f'{n}.model'
                self.shell = Repl()
                self.send(*case, ':learn', ':approve 1', ':save ' + str(dest))
                self.shell = Repl(dest)
                assert 'ASSUMPTION 1' in self.send(':assumptions')
                query = ['Tile is a square.'] if n == 0 else []
                assert '[ASSUMPTION 1]' in self.send(*query, 'Is Tile a rhombus?')

    def test_unsupported(self: Self) -> None:
        """Handle unsupported theories."""
        self.shell = Repl(D / 'analogy/ecology.model')
        self.send('Is every organism a tree?')
        with pytest.raises(ValueError, match='positive Horn'):
            self.send(':learn')

    def test_script(self: Self) -> None:
        """Replay a learning script."""
        code, out, err = invoke(source=(D / 'repl/learning.repl').read_text())
        assert (code, err) == (0, '')
        assert 'PROVED Tile is_a Rhombus [ASSUMPTION 1]' in out

    def test_removed_cli_help(self: Self) -> None:
        """Check help after command removal."""
        for args in [
            ('help',),
            ('help', 'prove'),
            ('help', 'repl'),
            ('help', 'db', 'query'),
        ]:
            code, out, err = invoke(*args)
            assert (code, out) == (2, '')
            assert '--help' in err
        assert 'model help' not in invoke('--help')[1]


# !SECTION
