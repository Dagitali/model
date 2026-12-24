"""
:mod:`tests.integration.test_i_revision` module.

Test revisions to Horn theories.

Notes
-----
Compare proofs before and after removing assumptions, including cycles.
"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import pytest

from modellang_core import Repl
from modellang_core.revision import without
from tests.support.cli import invoke
from tests.support.learning import BRIDGE, D

# SECTION: CONSTANTS


DEMO = (D / 'repl/revision.repl').read_text().splitlines()
CYCLE = """ontology: Example
facts:
  - Ada is_a Student  # MODEL assumption 1
rules:
  forward: ?x is_a Student ⇒ ?x is_a Person
  reverse: ?x is_a Person ⇒ ?x is_a Student
proofs:
  - Ada is_a Person
"""


# !SECTION


# SECTION: TESTS


class TestRevision:
    """Exercise revisions to Horn theories."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(self: Self) -> None:
        """Initialize a workspace for premise retractions."""
        self.shell = Repl()

    def send(
        self: Self,
        *lines: str,
    ) -> str:
        """
        Capture the transcript of a revision session.

        Parameters
        ----------
        *lines : str
            Lines in their original order.

        Returns
        -------
        str
            Captured revision transcript.
        """
        with redirect_stdout(StringIO()) as out:
            for line in lines:
                self.shell.feed(line)
        return out.getvalue()

    def test_overview(self: Self) -> None:
        """Display the revision help overview."""
        assert ':impact N' in self.send(':help')
        assert 'Why?' in self.send(':help english')

    def test_topic(self: Self) -> None:
        """Look up a revision topic."""
        assert self.send(':help retract') == self.send(':help :retract')
        assert ':retract 1' in self.send(':help retract')

    def test_bad_topic(self: Self) -> None:
        """Handle an unknown revision topic."""
        with pytest.raises(ValueError, match=':help'):
            self.send(':help nope')

    def test_block(self: Self) -> None:
        """Check revision commands within a block."""
        self.send(':begin', 'facts:', ':help end', '  - Tile is_a Square', ':end')
        assert ':help' not in self.shell.source

    def test_pending(self: Self) -> None:
        """Handle a pending change."""
        self.send('Ada has mentor Eve.', 'She is a student.')
        pending = self.shell.pending
        assert pending is not None
        self.send(':help choose')
        assert self.shell.pending is pending

    def test_proof(self: Self) -> None:
        """Compare proof support across revisions."""
        self.shell = Repl(D / 'proofs/squares.model')
        assert 'apply RULE' in self.send(':proof', ':help apply')
        assert 'VERIFIED' in self.send('next', ':help', 'next', ':back')

    def test_cli(self: Self) -> None:
        """Run revision commands."""
        assert invoke('help', 'prove')[0] == 2
        assert invoke('prove', '--help')[0] == 0

    def test_preview(self: Self) -> None:
        """Preview a retraction."""
        self.send(*DEMO[: DEMO.index(':impact 1')])
        state = self.shell.source, len(self.shell.history), self.shell.explanation
        preview = self.send(':impact 1')
        assert state == (
            self.shell.source,
            len(self.shell.history),
            self.shell.explanation,
        )
        assert preview.splitlines()[1:] == self.send(':retract 1').splitlines()[1:]

    def test_alternative(self: Self) -> None:
        """Retain an alternative proof after retraction."""
        out = self.send(*DEMO)
        assert 'STILL PROVED · Tile is_a Rhombus · alternative' in out
        assert 'STILL PROVED · Tile is_a Kite' in out
        assert 'NO LONGER DERIVED · Block is_a Kite' in out
        assert 'UNKNOWN → PROVED · Question · Block is_a Kite' in out

    def test_universal(self: Self) -> None:
        """Check universal claims after an edit."""
        self.send(*BRIDGE, ':learn', ':help approve', ':approve 1')
        assert 'PROVED → UNKNOWN' in self.send(':retract 1')
        assert 'UNKNOWN → PROVED' in self.send(':undo')

    def test_cycle(self: Self) -> None:
        """Handle cycles in affected consequences."""
        self.shell.commit(CYCLE, None)
        assert 'PROVED → UNKNOWN' in self.send(':retract 1')
        assert not self.shell.snapshot.ground
        assert 'facts:' not in self.shell.source
        assert 'NO LONGER DERIVED' in self.send(':changes')

    def test_missing(self: Self) -> None:
        """Handle an absent assumption number."""
        with pytest.raises(ValueError, match=':assumptions'):
            self.send(':retract 3')
        assert not self.shell.history

    def test_duplicate(self: Self) -> None:
        """Check repeated assumptions."""
        with pytest.raises(ValueError, match=':assumptions'):
            without(
                CYCLE.replace(
                    'rules:',
                    '  - Bob is_a Person  # MODEL assumption 1\nrules:',
                ),
                '1',
            )

    def test_numbering(self: Self) -> None:
        """Preserve assumption numbering."""
        with TemporaryDirectory() as folder:
            dest = Path(folder) / 'copy.model'
            self.send(
                *BRIDGE,
                ':learn',
                ':approve 1',
                ':retract 1',
                f':save {dest}',
                f':load {dest}',
                'Is every square a rhombus?',
                ':learn',
                ':approve 1',
            )
            assert 'ASSUMPTION 2' in self.send(':assumptions')

    def test_watch(self: Self) -> None:
        """Track changes to watched claims."""
        self.send('Is Tile a square?')
        assert 'UNKNOWN → PROVED' in self.send('Tile is a square.')
        assert 'PROVED Question' in self.send(':beliefs')
        self.send(':new')
        assert 'Question' not in self.send(':beliefs')

    def test_conflict(self: Self) -> None:
        """Report a conflicting update."""
        src = (
            (D / 'concepts/geometry.model')
            .read_text()
            .replace(
                'instances:\n  ABCD: Square',
                'individuals:\n  - ABCD\nfacts:\n  - ABCD is_a Square  # MODEL assumption 1',
            )
        )
        self.shell.commit(src, None)
        with pytest.raises(ValueError, match='CONTRADICTION'):
            self.send('ABCD is a triangle.')
        assert self.shell.source == src
        assert 'Removing assumption 1' in self.send(':conflicts')
        self.send(':retract 1', 'ABCD is a triangle.')
        assert 'No rejected' in self.send(':conflicts')

    def test_open_world(self: Self) -> None:
        """Keep unsupported claims undecided."""
        self.send('Tile is a square.', 'Tile is a triangle.')
        assert 'No rejected' in self.send(':conflicts')


# !SECTION
