"""
:mod:`tests.test_revision` module.

Test revisions to Horn theories.

Notes
-----
Compare proofs before and after removing assumptions, including cycles.
"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import Repl
from modellang_core.revision import without
from tests.test_learning import BRIDGE, D
from tests.test_release import invoke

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


class RevisionTests(TestCase):
    """Exercise revisions to Horn theories."""

    def setUp(self):
        """Initialize a workspace for premise retractions."""
        self.shell = Repl()

    def send(self, *lines):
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

    def test_overview(self):
        """Display the revision help overview."""
        self.assertIn(':impact N', self.send(':help'))
        self.assertIn('Why?', self.send(':help english'))

    def test_topic(self):
        """Look up a revision topic."""
        self.assertEqual(self.send(':help retract'), self.send(':help :retract'))
        self.assertIn(':retract 1', self.send(':help retract'))

    def test_bad_topic(self):
        """Handle an unknown revision topic."""
        with self.assertRaisesRegex(ValueError, ':help'):
            self.send(':help nope')

    def test_block(self):
        """Check revision commands within a block."""
        self.send(':begin', 'facts:', ':help end', '  - Tile is_a Square', ':end')
        self.assertNotIn(':help', self.shell.source)

    def test_pending(self):
        """Handle a pending change."""
        self.send('Ada has mentor Eve.', 'She is a student.')
        pending = self.shell.pending
        self.assertIsNotNone(pending)
        self.send(':help choose')
        self.assertIs(self.shell.pending, pending)

    def test_proof(self):
        """Compare proof support across revisions."""
        self.shell = Repl(D / 'proofs/squares.model')
        self.assertIn('apply RULE', self.send(':proof', ':help apply'))
        self.assertIn('VERIFIED', self.send('next', ':help', 'next', ':back'))

    def test_cli(self):
        """Run revision commands."""
        self.assertEqual(invoke('help', 'prove')[0], 2)
        self.assertEqual(invoke('prove', '--help')[0], 0)

    def test_preview(self):
        """Preview a retraction."""
        self.send(*DEMO[: DEMO.index(':impact 1')])
        state = self.shell.source, len(self.shell.history), self.shell.explanation
        preview = self.send(':impact 1')
        self.assertEqual(
            state,
            (self.shell.source, len(self.shell.history), self.shell.explanation),
        )
        self.assertEqual(
            preview.splitlines()[1:],
            self.send(':retract 1').splitlines()[1:],
        )

    def test_alternative(self):
        """Retain an alternative proof after retraction."""
        out = self.send(*DEMO)
        self.assertIn('STILL PROVED · Tile is_a Rhombus · alternative', out)
        self.assertIn('STILL PROVED · Tile is_a Kite', out)
        self.assertIn('NO LONGER DERIVED · Block is_a Kite', out)
        self.assertIn('UNKNOWN → PROVED · Question · Block is_a Kite', out)

    def test_universal(self):
        """Check universal claims after an edit."""
        self.send(*BRIDGE, ':learn', ':help approve', ':approve 1')
        self.assertIn('PROVED → UNKNOWN', self.send(':retract 1'))
        self.assertIn('UNKNOWN → PROVED', self.send(':undo'))

    def test_cycle(self):
        """Handle cycles in affected consequences."""
        self.shell.commit(CYCLE, None)
        self.assertIn('PROVED → UNKNOWN', self.send(':retract 1'))
        self.assertFalse(self.shell.snapshot.ground)
        self.assertNotIn('facts:', self.shell.source)
        self.assertIn('NO LONGER DERIVED', self.send(':changes'))

    def test_missing(self):
        """Handle an absent assumption number."""
        with self.assertRaisesRegex(ValueError, ':assumptions'):
            self.send(':retract 3')
        self.assertFalse(self.shell.history)

    def test_duplicate(self):
        """Check repeated assumptions."""
        with self.assertRaisesRegex(ValueError, ':assumptions'):
            without(
                CYCLE.replace(
                    'rules:',
                    '  - Bob is_a Person  # MODEL assumption 1\nrules:',
                ),
                '1',
            )

    def test_numbering(self):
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
            self.assertIn('ASSUMPTION 2', self.send(':assumptions'))

    def test_watch(self):
        """Track changes to watched claims."""
        self.send('Is Tile a square?')
        self.assertIn('UNKNOWN → PROVED', self.send('Tile is a square.'))
        self.assertIn('PROVED Question', self.send(':beliefs'))
        self.send(':new')
        self.assertNotIn('Question', self.send(':beliefs'))

    def test_conflict(self):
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
        with self.assertRaisesRegex(ValueError, 'CONTRADICTION'):
            self.send('ABCD is a triangle.')
        self.assertEqual(self.shell.source, src)
        self.assertIn('Removing assumption 1', self.send(':conflicts'))
        self.send(':retract 1', 'ABCD is a triangle.')
        self.assertIn('No rejected', self.send(':conflicts'))

    def test_open_world(self):
        """Keep unsupported claims undecided."""
        self.send('Tile is a square.', 'Tile is a triangle.')
        self.assertIn('No rejected', self.send(':conflicts'))


# !SECTION
