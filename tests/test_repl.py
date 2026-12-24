"""
:mod:`tests.test_repl` module.

Test interactive commands and workspace edits.

Notes
-----
Verify cancellation, atomic updates and save and reload behavior.
"""

import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from modellang_core.repl import Repl, command

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[1] / 'examples'


# !SECTION


# SECTION: TESTS


class ReplTests(TestCase):
    """Exercise interactive commands and workspace edits."""

    def setUp(self):
        """Prepare a fresh interactive workspace."""
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'my example.model'
        self.shell = Repl()

    def send(self, *lines):
        """
        Collect the transcript for the requested commands.

        Parameters
        ----------
        *lines : str
            Lines in their original order.

        Returns
        -------
        str
            Captured interactive responses.
        """
        with redirect_stdout(io.StringIO()) as out:
            for line in lines:
                self.shell.feed(line)
        return out.getvalue()

    def test_question(self):
        """Answer a question in the current workspace."""
        self.send('Tile is_a Square', ':rule sub: ?x is_a Square ⇒ ?x is_a Rectangle')
        src = self.shell.source
        self.assertIn('PROVED', self.send(':ask Tile is_a Rectangle'))
        self.assertIn('UNKNOWN', self.send(':ask Tile is_a Circle'))
        self.assertIn('Tile', self.send(':select ?x where ?x is_a Rectangle'))
        self.assertEqual(self.shell.source, src)

    def test_existing_commands(self):
        """Preserve existing command behavior."""
        self.shell = Repl(D / 'shapes.model')
        answer = self.send(':select ?x where ?x is_a Square')
        self.assertNotIn('rectangles', answer)
        self.assertIn('(1 rows)', answer)
        result = self.send(':ask R is_a Square')
        self.assertIn('UNKNOWN', result)
        self.assertNotIn('PROVED', result)

    def test_typed(self):
        """Edit a typed ontology."""
        self.shell = Repl(D / 'analogy/ecology.model')
        self.assertIn('PROVED', self.send(':ask Oak is_a Organism'))
        self.assertIn('Ecology.Oak', self.send(':select ?x where ?x is_a Tree'))

    def test_atomic(self):
        """Keep rejected edits atomic."""
        self.send('Tile is_a Square')
        src = self.shell.source
        for case in [
            ['nonsense'],
            [':begin', 'facts:', '  - Ada is_a Person', '  - broken', ':end'],
            [':load missing-file-12345.model'],
        ]:
            with self.assertRaises((ValueError, OSError)):
                self.send(*case)
            self.assertEqual(self.shell.source, src)
        self.send(':undo')
        self.assertNotIn('Tile', self.shell.source)

    def test_multiline(self):
        """Accept multiline declarations."""
        self.send(
            'A is_a Square',
            ':begin',
            'facts:',
            '  - B is_a Square',
            'is_a:',
            '  Square: Rectangle',
            ':end',
        )
        self.assertEqual(self.shell.source.count('facts:'), 1)
        self.assertIn('(2 rows)', self.send(':select ?x where ?x is_a Rectangle'))
        self.send(':undo')
        self.assertNotIn('Rectangle', self.shell.source)

    def test_replace_cancel(self):
        """Cancel a pending replacement."""
        old = self.shell.source
        self.send(':replace', 'bad', ':cancel')
        self.assertEqual(self.shell.source, old)
        self.send(
            ':replace',
            'ontology: Fresh',
            'version: 1',
            'classes:',
            '  - Circle',
            ':end',
        )
        self.assertIn('VALID', self.send(':check'))
        self.assertIn('Fresh', self.shell.source)

    def test_save_reload(self):
        """Save and reload a workspace."""
        self.send(
            'A is_a Square',
            ':save ' + str(self.path),
            ':load ' + str(self.path),
            'B is_a Square',
        )
        with self.assertRaises(FileExistsError):
            self.send(':save ' + str(self.path))
        self.send(':reload')
        self.assertNotIn('B is_a', self.shell.source)
        self.send(':undo')
        self.assertIn('B is_a', self.shell.source)

    def test_graph(self):
        """Display the current graph."""
        out = self.path.with_suffix('.html')
        self.send('Tile is_a Square', ':graph ' + str(out))
        self.assertIn('Tile', out.read_text())
        with self.assertRaises(FileExistsError):
            self.send(':graph ' + str(out))

    def test_proof(self):
        """Inspect proof evidence."""
        self.shell = Repl(D / 'proofs/squares.model')
        self.assertIn('VERIFIED', self.send(':proof', 'next', 'next', ':back'))
        self.assertIsNone(self.shell.proof)
        self.assertIn('PROVED', self.send(':prove'))

    def test_script(self):
        """Replay an interactive script."""
        for source, expected in [
            ((D / 'repl/geometry.repl').read_text(), 0),
            (':begin\nfacts:\n', 2),
            ('bad\n:show\n', 2),
        ]:
            with (
                patch('sys.stdin', io.StringIO(source)),
                redirect_stdout(io.StringIO()) as out,
                redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(command([]), expected)
                if expected == 0:
                    self.assertIn('VERIFIED all', out.getvalue())


# !SECTION
