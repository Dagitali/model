from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import Repl
from modellang_core.revision import without
from tests.test_learning import BRIDGE, D
from tests.test_release import invoke

DEMO = (D / 'repl/revision.repl').read_text().splitlines()
CYCLE = """ontology: Example
version: 0.2
facts:
  - Ada is_a Student  # MODEL assumption 1
rules:
  forward: ?x is_a Student ⇒ ?x is_a Person
  reverse: ?x is_a Person ⇒ ?x is_a Student
proofs:
  - Ada is_a Person
"""


class RevisionTests(TestCase):
    def setUp(self):
        self.shell = Repl()

    def send(self, *lines):
        with redirect_stdout(StringIO()) as out:
            for line in lines:
                self.shell.feed(line)
        return out.getvalue()

    def test_overview(self):
        self.assertIn(':impact N', self.send(':help'))
        self.assertIn('Why?', self.send(':help english'))

    def test_topic(self):
        self.assertEqual(self.send(':help retract'), self.send(':help :retract'))
        self.assertIn(':retract 1', self.send(':help retract'))

    def test_bad_topic(self):
        with self.assertRaisesRegex(ValueError, ':help'):
            self.send(':help nope')

    def test_block(self):
        self.send(':begin', 'facts:', ':help end', '  - Tile is_a Square', ':end')
        self.assertNotIn(':help', self.shell.source)

    def test_pending(self):
        self.send('Ada has mentor Eve.', 'She is a student.')
        pending = self.shell.pending
        self.assertIsNotNone(pending)
        self.send(':help choose')
        self.assertIs(self.shell.pending, pending)

    def test_proof(self):
        self.shell = Repl(D / 'proofs/squares.model')
        self.assertIn('apply RULE', self.send(':proof', ':help apply'))
        self.assertIn('VERIFIED', self.send('next', ':help', 'next', ':back'))

    def test_cli(self):
        self.assertEqual(invoke('help', 'prove')[0], 2)
        self.assertEqual(invoke('prove', '--help')[0], 0)

    def test_preview(self):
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
        out = self.send(*DEMO)
        self.assertIn('STILL PROVED · Tile is_a Rhombus · alternative', out)
        self.assertIn('STILL PROVED · Tile is_a Kite', out)
        self.assertIn('NO LONGER DERIVED · Block is_a Kite', out)
        self.assertIn('UNKNOWN → PROVED · Question · Block is_a Kite', out)

    def test_universal(self):
        self.send(*BRIDGE, ':learn', ':help approve', ':approve 1')
        self.assertIn('PROVED → UNKNOWN', self.send(':retract 1'))
        self.assertIn('UNKNOWN → PROVED', self.send(':undo'))

    def test_cycle(self):
        self.shell.commit(CYCLE, None)
        self.assertIn('PROVED → UNKNOWN', self.send(':retract 1'))
        self.assertFalse(self.shell.snapshot.ground)
        self.assertNotIn('facts:', self.shell.source)
        self.assertIn('NO LONGER DERIVED', self.send(':changes'))

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, ':assumptions'):
            self.send(':retract 3')
        self.assertFalse(self.shell.history)

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, ':assumptions'):
            without(
                CYCLE.replace(
                    'rules:',
                    '  - Bob is_a Person  # MODEL assumption 1\nrules:',
                ),
                '1',
            )

    def test_numbering(self):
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
        self.send('Is Tile a square?')
        self.assertIn('UNKNOWN → PROVED', self.send('Tile is a square.'))
        self.assertIn('PROVED Question', self.send(':beliefs'))
        self.send(':new')
        self.assertNotIn('Question', self.send(':beliefs'))

    def test_conflict(self):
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
        self.send('Tile is a square.', 'Tile is a triangle.')
        self.assertIn('No rejected', self.send(':conflicts'))
