import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from modellang_core import Repl
from modellang_core.cli import ACTIONS, SUBCOMMANDS, main
from modellang_core.kernel import replay
from modellang_core.packages import COMMANDS
from tests.test_release import invoke

D = Path(__file__).resolve().parents[1] / 'examples'
SQUARES = [
    'Every square is a rectangle.',
    'Every rectangle is a quadrilateral.',
    'Tile is a square.',
]


class Conversation(TestCase):
    def setUp(self):
        self.session = Repl()

    def send(self, *lines):
        with redirect_stdout(io.StringIO()) as out:
            for line in lines:
                self.session.feed(line)
        return out.getvalue()

    def test_replayed_explanation(self):
        self.send(*SQUARES)
        before = self.session.source
        with patch('modellang_core.certificates.replay', wraps=replay) as checker:
            result = self.send('Is Tile a quadrilateral?')
            checker.assert_called_once()
        self.assertIn('PROVED', result)
        proof = self.send('Why?')
        for text in [
            'Given Tile is a square',
            'Every square is a rectangle',
            'Every rectangle is a quadrilateral',
            'Therefore Tile is a quadrilateral',
        ]:
            self.assertIn(text, proof)
        self.assertEqual(self.send(':why'), proof)
        self.assertEqual(before, self.session.source)

    def test_no_converse(self):
        self.send(*SQUARES)
        self.assertIn('PROVED', self.send('Is every square a quadrilateral?'))
        self.assertIn('Assume x is a square', self.send('Why?'))
        self.assertIn('UNKNOWN', self.send('Is every rectangle a square?'))
        self.assertIn('opposite has not been proved', self.send('Why?'))

    def test_properties(self):
        self.send(*SQUARES, 'Every rectangle has 4 sides.')
        self.assertIn('PROVED', self.send('Does Tile have 4 sides?'))
        self.assertIn('Every rectangle', self.send('Why?'))
        self.assertIn('\n4\n', self.send('How many sides does Tile have?'))
        self.assertIn('UNKNOWN', self.send('Does Tile have 5 sides?'))

    def test_relation(self):
        self.send('Ada has mentor Eve.')
        self.assertIn('PROVED', self.send('Does Ada have mentor Eve?'))
        self.assertIn('UNKNOWN', self.send('Does Eve have mentor Ada?'))

    def test_plural(self):
        self.send('All squares are rectangles.', 'Tile is a square.')
        self.assertIn('Tile', self.send('Which objects are rectangles?'))

    def test_undo(self):
        self.send(*SQUARES, 'Is Tile a quadrilateral?', ':undo')
        with self.assertRaises(ValueError):
            self.send('Why?')
        self.assertIn('UNKNOWN', self.send('Is Tile a quadrilateral?'))

    def test_invalid(self):
        self.send(*SQUARES)
        for bad in [
            'Tile is not a rectangle.',
            'Every square is a rectangle. Bob is a cat.',
            'Tile has a side.',
            'Some squares are circles.',
            'Can you guess?',
        ]:
            before = self.session.source
            with self.assertRaises(ValueError):
                self.send(bad)
            self.assertEqual(before, self.session.source)

    def test_mix(self):
        self.send('Every square is a rectangle.', 'Tile is_a Square')
        self.assertIn('PROVED', self.send(':ask Tile is_a Rectangle'))
        self.assertIn('Tile is a square', self.send(':why'))
        self.assertIn('PROVED', self.send('Is Tile a rectangle?'))

    def test_invalidate(self):
        self.send(*SQUARES, 'Is Tile a rectangle?', ':new')
        with self.assertRaises(ValueError):
            self.send('Why?')
        self.send(
            'Tile is a square.',
            'Is Tile a square?',
            'Which objects are squares?',
        )
        with self.assertRaises(ValueError):
            self.send('Why?')

    def test_save(self):
        with TemporaryDirectory() as d:
            path = Path(d) / 'shapes.model'
            self.send(*SQUARES, 'Is Tile a quadrilateral?', ':save ' + str(path))
            self.assertNotIn('proofs:', path.read_text())
            self.session = Repl(path)
            self.assertIn('PROVED', self.send('Is Tile a quadrilateral?'))

    def test_typed(self):
        self.session = Repl(D / 'analogy/ecology.model')
        self.assertIn('PROVED', self.send('Is every tree an organism?'))
        self.assertIn('Solver evidence', self.send('Why?'))
        self.assertIn('UNKNOWN', self.send('Is every organism a tree?'))

    def test_refutation(self):
        self.send(
            ':replace',
            'ontology: Logic',
            'version: 0.27',
            'classes:',
            '  - Bird',
            'individuals:',
            '  - Ada',
            'axioms:',
            '  excluded: ¬Bird(Ada)',
            ':end',
        )
        self.assertIn('DISPROVED', self.send('Is Ada a bird?'))
        self.assertIn('excluded', self.send('Why?'))


class Launch(TestCase):
    def test_bare(self):
        source = (D / 'repl/conversation.repl').read_text()
        result = invoke(source=source)
        self.assertEqual(result, invoke('repl', source=source))
        self.assertEqual(result[0], 0)
        self.assertIn('Therefore Tile is a quadrilateral', result[1])

    def test_help(self):
        code, out, err = invoke('--help')
        self.assertEqual((code, err), (0, ''))
        for topic in ('model COMMAND --help', 'model repl', 'conversational REPL'):
            self.assertIn(topic, out)

    def test_all_topics(self):
        for topic in [
            *ACTIONS,
            *COMMANDS,
            *SUBCOMMANDS,
            'lsp',
            'analogy verify',
            'db query',
        ]:
            with (
                self.subTest(topic=topic),
                redirect_stdout(io.StringIO()) as out,
                redirect_stderr(io.StringIO()),
            ):
                try:
                    status = main([*topic.split(), '--help'])
                except SystemExit as exc:
                    status = exc.code
                self.assertEqual(status, 0)
                self.assertIn('usage: model', out.getvalue())

    def test_unknown(self):
        self.assertEqual(invoke('help', 'no_such_topic')[0], 2)

    def test_inside(self):
        code, out, err = invoke(source='help\n:quit\n')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('Why?', out)
