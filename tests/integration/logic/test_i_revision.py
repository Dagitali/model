"""
:mod:`tests.integration.logic.test_i_revision` module.

Test revisions to Horn theories.

Notes
-----
Compare proofs before and after removing assumptions, including cycles.
"""

from typing import Self

from tests import EXAMPLES
from tests.support.learning import BRIDGE
from tests.support.repl import ReplSuite

# SECTION: CONSTANTS


DEMO = (EXAMPLES / 'repl/revision.repl').read_text(encoding='utf-8').splitlines()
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


class TestRevision(ReplSuite):
    """Exercise revisions to Horn theories."""

    def test_alternative(self: Self) -> None:
        """Retain an alternative proof after retraction."""
        out = self.send(*DEMO)
        assert 'STILL PROVED · Tile is_a Rhombus · alternative' in out
        assert 'STILL PROVED · Tile is_a Kite' in out
        assert 'NO LONGER DERIVED · Block is_a Kite' in out
        assert 'UNKNOWN → PROVED · Question · Block is_a Kite' in out

    def test_block(self: Self) -> None:
        """Check revision commands within a block."""
        self.send(':begin', 'facts:', ':help end', '  - Tile is_a Square', ':end')
        assert ':help' not in self.shell.source

    def test_conflict(self: Self) -> None:
        """Report a conflicting update."""
        geometry = (EXAMPLES / 'concepts/geometry.model').read_text(encoding='utf-8')
        premises = """individuals:
  - ABCD
facts:
  - ABCD is_a Square  # MODEL assumption 1
  - ABCD is_a Polygon  # MODEL assumption 2"""
        source = geometry.replace('instances:\n  ABCD: Square', premises)
        self.shell.commit(source, None)
        self.assert_rejected('ABCD is a triangle.', 'CONTRADICTION')
        report = self.send(':conflicts')
        assert 'Removing assumption 1' in report
        assert 'Removing assumption 2' not in report
        self.send(':begin', 'facts:', '  - ABCD is_a Triangle  # MODEL assumption 3')
        self.assert_rejected(':end', 'CONTRADICTION')
        report = self.send(':conflicts')
        assert 'Removing assumption 1' in report
        assert report.count('Removing assumption') == 1
        self.send(':retract 1', 'ABCD is a triangle.')
        assert 'No rejected' in self.send(':conflicts')

    def test_cycle(self: Self) -> None:
        """Handle cycles in affected consequences."""
        self.shell.commit(CYCLE, None)
        assert 'PROVED → UNKNOWN' in self.send(':retract 1')
        assert not self.shell.snapshot.ground
        assert 'facts:' not in self.shell.source
        assert 'NO LONGER DERIVED' in self.send(':changes')

    def test_help(self: Self) -> None:
        """Check revision help, topic aliases, and unknown commands."""
        assert ':impact N' in self.send(':help')
        assert 'Why?' in self.send(':help english')

        help_text = self.send(':help retract')
        assert help_text == self.send(':help :retract')
        assert ':retract 1' in help_text

        self.assert_rejected(':help nope', ':help')

    def test_missing(self: Self) -> None:
        """Handle an absent assumption number."""
        self.assert_rejected(':retract 3', ':assumptions')
        assert not self.shell.history

    def test_open_world(self: Self) -> None:
        """Keep unsupported claims undecided."""
        self.send('Tile is a square.', 'Tile is a triangle.')
        assert 'No rejected' in self.send(':conflicts')

    def test_pending(self: Self) -> None:
        """Handle a pending change."""
        self.send('Ada has mentor Eve.', 'She is a student.')
        pending = self.shell.pending
        assert pending is not None
        self.send(':help choose')
        assert self.shell.pending is pending

    def test_preview(self: Self) -> None:
        """Preview a retraction."""
        self.send(*DEMO[: DEMO.index(':impact 1')])
        source, count = self.shell.source, len(self.shell.history)
        explanation = self.shell.explanation
        preview = self.send(':impact 1')
        assert self.shell.source == source
        assert len(self.shell.history) == count
        assert self.shell.explanation == explanation
        assert preview.splitlines()[1:] == self.send(':retract 1').splitlines()[1:]

    def test_universal(self: Self) -> None:
        """Check universal claims after an edit."""
        self.send(*BRIDGE, ':learn', ':help approve', ':approve 1')
        assert 'PROVED → UNKNOWN' in self.send(':retract 1')
        assert 'UNKNOWN → PROVED' in self.send(':undo')

    def test_watch(self: Self) -> None:
        """Track changes to watched claims."""
        self.send('Is Tile a square?')
        assert 'UNKNOWN → PROVED' in self.send('Tile is a square.')
        assert 'PROVED Question' in self.send(':beliefs')
        self.send(':new')
        assert 'Question' not in self.send(':beliefs')


# !SECTION
