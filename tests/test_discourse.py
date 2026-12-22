import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import TestCase

from modellang_core import Repl
from modellang_core.cli import ACTIONS, SUBCOMMANDS, main
from modellang_core.packages import COMMANDS
from tests.test_release import invoke

D = Path(__file__).resolve().parents[1] / 'examples'


class DiscourseTests(TestCase):
    def setUp(self):
        self.shell = Repl()

    def send(self, *lines):
        with redirect_stdout(io.StringIO()) as output:
            for line in lines:
                self.shell.feed(line)
        return output.getvalue()

    def test_class(self):
        self.send('A square is a rectangle.', 'It has four equal sides.')
        self.assertIn('?x is_a Square ⇒ ?x has_a equal_side_count 4', self.shell.source)
        self.assertIn('UNKNOWN', self.send('Is it also a rhombus?'))
        self.assertIn('PROVED', self.send('Does it have four equal sides?'))
        self.assertNotIn('It is_a', self.shell.source)

    def test_missing_bridge(self):
        result = invoke(source=(D / 'repl/context.repl').read_text())
        self.assertEqual(result[0], 0, result[2])
        self.assertIn('UNKNOWN ?x is_a Square ⇒ ?x is_a Rhombus', result[1])
        self.assertIn('PROVED ?x is_a Square ⇒ ?x is_a Rhombus', result[1])
        self.assertIn('Therefore Tile is a rhombus.', result[1])

    def test_individual(self):
        self.send('Tile is a square.', 'It has four sides.')
        self.assertIn('Tile has_a sides 4', self.shell.source)
        self.assertIn('\n4\n', self.send('How many sides does it have?'))
        self.assertIn('UNKNOWN', self.send('Is it a circle?'))
        self.assertIn('PROVED', self.send('Is it a square?'))

    def test_no_subject(self):
        for sentence in ['Is it a circle?', 'She has two cats.', 'They are a team.']:
            with self.assertRaisesRegex(ValueError, 'refer to'):
                self.send(sentence)

    def test_ambiguous(self):
        self.send('Tile and Block are squares.')
        old = self.shell.source
        self.assertIn(':choose', self.send('It has four sides.'))
        self.assertEqual(old, self.shell.source)
        with self.assertRaises(ValueError):
            self.send(':choose 3')
        self.assertEqual(old, self.shell.source)
        self.send(':choose 2')
        self.assertIn('Tile has_a sides 4', self.shell.source)
        self.assertNotIn('Block has_a', self.shell.source)
        self.send(':undo')
        self.assertEqual(old, self.shell.source)
        self.assertIn(':choose', self.send('Is it a square?'))

    def test_cancel(self):
        self.send('Ada has mentor Eve.')
        old = self.shell.source
        self.assertIn('individual Eve', self.send('She is a student.'))
        self.send(':cancel')
        self.assertEqual(old, self.shell.source)
        self.assertIsNone(self.shell.pending)

    def test_alias(self):
        self.send(
            ':alias four sided figure = Quadrilateral',
            'Tile is a four sided figure.',
        )
        self.assertIn('Tile is_a Quadrilateral', self.shell.source)
        self.assertIn('PROVED', self.send('Is it a four sided figure?'))
        self.assertNotIn('four sided', self.shell.source)

    def test_alias_collision(self):
        self.send(':alias figure = Square', ':alias figure = Rectangle')
        self.assertIn('class Rectangle', self.send('Tile is a figure.'))
        self.send('2')
        self.assertIn('Tile is_a Square', self.shell.source)

    def test_loaded_labels(self):
        self.shell = Repl(D / 'language/campus.model')
        self.send('Joseph is a pupil.')
        self.assertIn('Jose is_a Learner', self.shell.source)
        self.assertIn('PROVED', self.send('Is he a student?'))
        self.assertIn('UNKNOWN Jose is_a Employee', self.send('Is he a staff member?'))

    def test_fresh(self):
        self.send(':alias pupil = Student', 'Ada is a pupil.', ':new')
        self.assertFalse(self.shell.context.aliases)
        with self.assertRaises(ValueError):
            self.send('Is she a pupil?')
        self.send(':undo')
        self.assertIn('PROVED', self.send('Is she a pupil?'))

    def test_eof(self):
        code, _, err = invoke(source='Ada has mentor Eve.\nIs she a student?\n')
        self.assertEqual(code, 2)
        self.assertIn('Unresolved', err)


class HelpTests(TestCase):
    def output(self, *args):
        with (
            redirect_stdout(io.StringIO()) as out,
            redirect_stderr(io.StringIO()) as err,
        ):
            try:
                status = main(list(args))
            except SystemExit as exc:
                status = exc.code
        self.assertEqual(status, 0, args)
        self.assertEqual(err.getvalue(), '')
        return out.getvalue()

    def test_help_options(self):
        for topic in [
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
        ]:
            with self.subTest(topic=topic):
                args = topic.split()
                output = self.output(*args, '--help')
                self.assertIn('usage: model', output)
                self.assertEqual(output, self.output(*args, '-h'))

    def test_specific(self):
        out = self.output('prove', '--help')
        self.assertIn('--certificate', out)
        self.assertNotIn('--adapter', out)
        self.assertIn(':alias', self.output('repl', '-h'))
